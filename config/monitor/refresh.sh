#!/usr/bin/env bash
# agata-monitor refresh.sh — coletor leve de métricas do sistema
# JSON-first, discreto, roda como systemd user service
# Uso: refresh.sh [--once] [--config PATH]

set -euo pipefail

CONFIG_PATH="${AGATA_MONITOR_CONFIG:-$HOME/.config/agata/monitor/agata.json}"
ONCE_MODE=false

while (( $# > 0 )); do
  case "$1" in
    --once) ONCE_MODE=true ;;
    --config=*) CONFIG_PATH="${1#*=}" ;;
    --config) shift; CONFIG_PATH="${1:-$CONFIG_PATH}" ;;
  esac
  shift
done

# ---------- util ----------
log() { echo "[$(date -Is)] $*" >&2; }
jq_get() { jq -r "$1 // empty" "$CONFIG_PATH" 2>/dev/null; }
expand_path() { eval echo "$1"; }

# ---------- paths ----------
METRICS_FILE="$(expand_path "$(jq_get '.output.path')")"
LOG_FILE="$(expand_path "$(jq_get '.logging.path')")"
mkdir -p "$(dirname "$METRICS_FILE")" "$(dirname "$LOG_FILE")"

# ---------- sensor detection ----------
detect_cpu_sensors() {
  local sources=()
  # thermal zones (some systems)
  if [[ -d /sys/class/thermal ]]; then
    while IFS= read -r zone; do
      [[ -f "$zone/temp" ]] && sources+=("$zone/temp")
    done < <(find /sys/class/thermal -maxdepth 1 -name 'thermal_zone*' -type d 2>/dev/null | sort)
  fi
  # hwmon - find all temp*_input files (follow symlinks)
  if [[ -d /sys/class/hwmon ]]; then
    while IFS= read -r temp_file; do
      sources+=("$temp_file")
    done < <(find -L /sys/class/hwmon -maxdepth 2 -name 'temp*_input' -type f 2>/dev/null | sort)
  fi
  command -v sensors >/dev/null && sources+=("sensors")
  command -v vcgencmd >/dev/null && sources+=("vcgencmd")
  printf '%s\n' "${sources[@]}"
}

detect_gpu_vendors() {
  local vendors=()
  command -v nvidia-smi >/dev/null && vendors+=("nvidia")
  [[ -d /sys/class/drm ]] && grep -l "amdgpu" /sys/class/drm/card*/device/uevent 2>/dev/null | head -1 && vendors+=("amd")
  [[ -d /sys/class/drm ]] && grep -l "i915" /sys/class/drm/card*/device/uevent 2>/dev/null | head -1 && vendors+=("intel")
  printf '%s\n' "${vendors[@]}"
}

# ---------- collectors ----------
collect_cpu() {
  local temps=() max_temp=0
  while IFS= read -r src; do
    case "$src" in
      *thermal_zone*/temp)
        [[ -r "$src" ]] && { t=$(cat "$src" 2>/dev/null); [[ -n "$t" ]] && temps+=("$((t / 1000))"); } ;;
      *hwmon*/temp*_input)
        [[ -r "$src" ]] && { t=$(cat "$src" 2>/dev/null); [[ -n "$t" ]] && temps+=("$((t / 1000))"); } ;;
      sensors)
        while IFS= read -r line; do
          [[ "$line" =~ ^[^:]+:\s+\+?([0-9]+\.?[0-9]*)°C ]] && temps+=("${BASH_REMATCH[1]%.*}")
        done < <(sensors -u 2>/dev/null | grep -E '^  temp[0-9]+_input:') ;;
      vcgencmd)
        t=$(vcgencmd measure_temp 2>/dev/null | grep -oE '[0-9]+\.?[0-9]*')
        [[ -n "$t" ]] && temps+=("${t%.*}") ;;
    esac
  done < <(detect_cpu_sensors)

  for t in "${temps[@]}"; do (( t > max_temp )) && max_temp=$t; done

  # CPU usage from /proc/stat
  local cpu_usage=0
  read -r _ user nice system idle iowait irq softirq steal guest < /proc/stat
  local total=$((user + nice + system + idle + iowait + irq + softirq + steal))
  local idle_total=$((idle + iowait))
  sleep 0.1
  read -r _ user2 nice2 system2 idle2 iowait2 irq2 softirq2 steal2 guest2 < /proc/stat
  local total2=$((user2 + nice2 + system2 + idle2 + iowait2 + irq2 + softirq2 + steal2))
  local idle_total2=$((idle2 + iowait2))
  local diff_total=$((total2 - total))
  local diff_idle=$((idle_total2 - idle_total))
  (( diff_total > 0 )) && cpu_usage=$(( 100 * (diff_total - diff_idle) / diff_total ))

  jq -n --argjson temp "$max_temp" --argjson usage "$cpu_usage" \
    '{temp_c: $temp, usage_percent: $usage, cores: '"$(nproc)"'}'
}

collect_gpu() {
  local vendors; mapfile -t vendors < <(detect_gpu_vendors)
  local result='{}'

  for v in "${vendors[@]}"; do
    case "$v" in
      nvidia)
        local gpu_data
        gpu_data=$(nvidia-smi --query-gpu=temperature.gpu,utilization.gpu,memory.used,memory.total,power.draw --format=csv,noheader,nounits 2>/dev/null | head -1)
        if [[ -n "$gpu_data" ]]; then
          IFS=',' read -r temp util mem_used mem_total power <<< "$gpu_data"
          temp=${temp// /}; util=${util// /}; mem_used=${mem_used// /}; mem_total=${mem_total// /}; power=${power// /}
          result=$(jq -n --argjson r "$result" --argjson temp "$temp" --argjson util "$util" \
            --argjson mem_used "$mem_used" --argjson mem_total "$mem_total" --argjson power "$power" \
            '$r + {nvidia: {temp_c: $temp, usage_percent: $util, memory_used_mb: $mem_used, memory_total_mb: $mem_total, power_w: $power}}')
        fi ;;
      amd)
        local temp=0 util=0
        for hwmon in /sys/class/drm/card*/device/hwmon/hwmon*; do
          [[ -f "$hwmon/temp1_input" ]] && { t=$(cat "$hwmon/temp1_input" 2>/dev/null); (( t > 0 )) && temp=$((t / 1000)); }
          [[ -f "$hwmon/gpu_busy_percent" ]] && { u=$(cat "$hwmon/gpu_busy_percent" 2>/dev/null); (( u > 0 )) && util=$u; }
        done
        result=$(jq -n --argjson r "$result" --argjson temp "$temp" --argjson util "$util" \
          '$r + {amd: {temp_c: $temp, usage_percent: $util}}') ;;
      intel)
        local temp=0 util=0
        for hwmon in /sys/class/drm/card*/device/hwmon/hwmon*; do
          [[ -f "$hwmon/temp1_input" ]] && { t=$(cat "$hwmon/temp1_input" 2>/dev/null); (( t > 0 )) && temp=$((t / 1000)); }
        done
        if command -v intel_gpu_top >/dev/null; then
          util=$(timeout 1 intel_gpu_top -J -o - 2>/dev/null | jq -r '.engines.Render.busy // 0' | head -1)
          [[ -z "$util" ]] && util=0
        fi
        result=$(jq -n --argjson r "$result" --argjson temp "$temp" --argjson util "$util" \
          '$r + {intel: {temp_c: $temp, usage_percent: $util}}') ;;
    esac
  done

  echo "$result"
}

collect_memory() {
  local meminfo
  meminfo=$(cat /proc/meminfo)
  local total=$(awk '/MemTotal:/ {print $2}' <<< "$meminfo")
  local available=$(awk '/MemAvailable:/ {print $2}' <<< "$meminfo")
  local used=$((total - available))
  local percent=$(( used * 100 / total ))
  local swap_total=$(awk '/SwapTotal:/ {print $2}' <<< "$meminfo")
  local swap_free=$(awk '/SwapFree:/ {print $2}' <<< "$meminfo")
  local swap_used=$((swap_total - swap_free))

  jq -n --argjson total "$total" --argjson used "$used" --argjson avail "$available" \
    --argjson percent "$percent" --argjson swap_total "$swap_total" --argjson swap_used "$swap_used" \
    '{total_kb: $total, used_kb: $used, available_kb: $avail, percent: $percent, swap_total_kb: $swap_total, swap_used_kb: $swap_used}'
}

collect_disk() {
  local mountpoints=("/" "/home")
  local results='[]'
  for mp in "${mountpoints[@]}"; do
    [[ -d "$mp" ]] || continue
    local df_out
    df_out=$(df -k "$mp" 2>/dev/null | tail -1)
    [[ -z "$df_out" ]] && continue
    local total used avail percent
    read -r _ total used avail percent _ <<< "$df_out"
    percent=${percent%\%}
    results=$(jq -n --argjson r "$results" --arg mp "$mp" --argjson total "$total" \
      --argjson used "$used" --argjson avail "$avail" --argjson percent "$percent" \
      '$r + [{"mountpoint": $mp, "total_kb": $total, "used_kb": $used, "avail_kb": $avail, "percent": $percent}]')
  done
  echo "$results"
}

collect_network() {
  local targets=("8.8.8.8" "1.1.1.1" "google.com")
  local results='[]'
  for target in "${targets[@]}"; do
    local ping_out
    ping_out=$(ping -c 3 -W 1 -q "$target" 2>/dev/null || true)
    local loss=100 avg=0
    if [[ "$ping_out" =~ ([0-9]+)%\ packet\ loss ]]; then loss=${BASH_REMATCH[1]}; fi
    if [[ "$ping_out" =~ rtt\ min/avg/max/mdev\ =\ [^/]+/([^/]+)/ ]]; then avg=${BASH_REMATCH[1]%.*}; fi
    results=$(jq -n --argjson r "$results" --arg target "$target" --argjson loss "$loss" --argjson avg "$avg" \
      '$r + [{"target": $target, "packet_loss_percent": $loss, "avg_latency_ms": $avg}]')
  done
  echo "$results"
}

collect_fps() {
  # Try gamemode, gamescope, mangohud
  local fps=0 method="none"
  if command -v gamemoded >/dev/null && systemctl --user is-active gamemoded >/dev/null 2>&1; then
    method="gamemode"
    # No direct FPS API, would need overlay
  elif pgrep -x gamescope >/dev/null; then
    method="gamescope"
  elif pgrep -x mangohud >/dev/null; then
    method="mangohud"
  fi
  jq -n --arg method "$method" --argjson fps "$fps" '{method: $method, fps: $fps}'
}

collect_processes() {
  local watch=("steam" "lutris" "heroic" "bottles" "wine" "gamescope" "mangohud")
  local results='[]'
  for proc in "${watch[@]}"; do
    pgrep -x "$proc" >/dev/null && results=$(jq -n --argjson r "$results" --arg name "$proc" '$r + [{"name": $name, "running": true}]')
  done
  # Top CPU/Memory using awk for robust JSON (handles spaces in comm)
  local top_cpu top_mem
  top_cpu=$(ps -eo pid,comm,%cpu --sort=-%cpu --no-headers | head -5 | awk '{pid=$1; cpu=$NF; $1=""; $NF=""; sub(/^[ \t]+/, ""); sub(/[ \t]+$/, ""); comm=$0; gsub(/"/,"\\\"",comm); printf "{\"pid\":%d,\"comm\":\"%s\",\"cpu\":%s},", pid, comm, cpu}' | sed 's/,$//' | awk '{print "["$0"]"}')
  top_mem=$(ps -eo pid,comm,%mem --sort=-%mem --no-headers | head -5 | awk '{pid=$1; mem=$NF; $1=""; $NF=""; sub(/^[ \t]+/, ""); sub(/[ \t]+$/, ""); comm=$0; gsub(/"/,"\\\"",comm); printf "{\"pid\":%d,\"comm\":\"%s\",\"mem\":%s},", pid, comm, mem}' | sed 's/,$//' | awk '{print "["$0"]"}')
  jq -n --argjson watch "$results" --argjson top_cpu "$top_cpu" --argjson top_mem "$top_mem" \
    '{watch: $watch, top_cpu: $top_cpu, top_mem: $top_mem}'
}

# ---------- main loop ----------
main() {
  local interval
  interval=$(jq_get '.service.interval_seconds')
  [[ -z "$interval" ]] && interval=5

  log "agata-monitor iniciado (interval=${interval}s, PID=$$)"

  while true; do
    local timestamp
    timestamp=$(date -Is)

    local cpu gpu mem disk net fps proc
    cpu=$(collect_cpu)
    gpu=$(collect_gpu)
    mem=$(collect_memory)
    disk=$(collect_disk)
    net=$(collect_network)
    fps=$(collect_fps)
    proc=$(collect_processes)

    local record
    record=$(jq -nc --arg ts "$timestamp" \
      --argjson cpu "$cpu" \
      --argjson gpu "$gpu" \
      --argjson mem "$mem" \
      --argjson disk "$disk" \
      --argjson net "$net" \
      --argjson fps "$fps" \
      --argjson proc "$proc" \
      '{timestamp: $ts, cpu: $cpu, gpu: $gpu, memory: $mem, disk: $disk, network: $net, fps: $fps, processes: $proc}')

    echo "$record" >> "$METRICS_FILE"

    # Rotate if needed
    local max_mb keep
    max_mb=$(jq_get '.output.rotate_max_mb'); [[ -z "$max_mb" ]] && max_mb=10
    keep=$(jq_get '.output.rotate_keep'); [[ -z "$keep" ]] && keep=3
    local size_mb
    size_mb=$(du -m "$METRICS_FILE" 2>/dev/null | cut -f1)
    if (( size_mb > max_mb )); then
      mv "$METRICS_FILE" "$METRICS_FILE.$(date +%s)"
      find "$(dirname "$METRICS_FILE")" -name 'metrics.jsonl.*' -type f | sort -r | tail -n +$((keep + 1)) | xargs -r rm
    fi

    $ONCE_MODE && break
    sleep "$interval"
  done
}

main "$@"