---
name: agata-hardware
description: Criar e evoluir consoles de hardware para máquinas que rodam o Agata. Padrão arquitetural: servidor Python HTTP local + frontend HTML/CSS/JS + wrapper GTK4/WebKitGTK. Use antes de criar, modificar ou diagnosticar qualquer programa de controle de hardware (ventoinhas, térmico, GPU, perfis, RGB, sensores).
---

# Console de hardware do Agata

Skill para criar e manter programas de controle de hardware nas máquinas do Agata. Arquitetura testada no Predator Console (Acer notebook de desenvolvimento); generalizar para qualquer máquina.

## Arquitetura de referência

```
programa-hardware/
  app.py                    # servidor HTTP (ThreadingHTTPServer, 127.0.0.1)
  static/
    index.html              # frontend: overview tiles + modais de detalhe
    app.js                  # polling, gauges, renderização, event handlers
    override.css            # tema visual (design system Predator)
    style.css               # base
  *-gtk.py                  # wrapper nativo GTK4 + WebKitGTK 6.0
  open.sh                   # atalho para abrir o wrapper
  *.desktop                 # entrada no menu do sistema
  fan-curve.py              # exemplo de serviço auxiliar (systemd user unit)
  install.sh / uninstall.sh # instalação e remoção
```

### Camadas

1. **Servidor local** (`app.py`): Python puro, `http.server`, bind em `127.0.0.1:<porta>`. Lê sensores, expoe `/api/status` (GET) e endpoints de escrita (POST). Nenhuma dependencia externa obrigatoria alem da stdlib + `nvidia-smi` (se GPU NVIDIA).
2. **Frontend** (`static/`): HTML unico, CSS customizado, JS vanilla. Overview com tiles clicaveis que abrem modais (`<dialog>`) com os paineis de detalhe.
3. **Wrapper nativo** (`*-gtk.py`): GTK4 + WebKitGTK 6.0 carrega o frontend. Substitui `chromium --app=` — sem processo de browser inteiro. `ensure_server()` levanta o servidor se nao estiver rodando.
4. **Servicos auxiliares** (systemd user units): curvas de ventilacao, monitoramento, etc. Comunicam com o servidor via API local.

## Principios de design

### Polling e performance
- **Visibility API**: parar polling completamente quando a janela nao esta visivel. Zero carga quando minimizado ou em segundo plano.
- **Consolidar subprocessos**: uma chamada a `nvidia-smi` com todos os campos em CSV, nao varias chamadas separadas.
- **Cache por TTL**: dados que mudam devagar (switcheroo, codecs, controles NVIDIA) ficam em cache com TTL adequado (15s a permanente). Invalidar o cache antes de escritas.
- **Meta**: `status()` em <200ms com <=4 subprocessos.

### Seguranca de hardware
- **Readback obrigatorio**: toda escrita em sysfs/hwmon e seguida de leitura de confirmacao. Se o readback nao confere, reverter ao estado anterior.
- **Snapshot e restore**: antes de mudar modo de ventoinha ou perfil, salvar o estado anterior. Oferecer botao "Restaurar anterior".
- **writes_blocked**: se a reversao falha, bloquear escritas e aplicar perfil seguro (balanced). Desbloquear so com inspecao explicita do usuario.
- **Transicao por auto intermediario**: ao trocar de manual para max (ou vice-versa), passar por pwm_enable=2 (auto) para nao queimar o controlador.
- **Nunca sudo por conta propria**: o servidor roda como usuario. Acesso a hwmon/sysfs via permissoes de grupo ou udev rules, nunca sudo no codigo.

### Interface
- **Overview tiles**: visao principal mostra cards compactos com gauge SVG (arco 270 graus) + metricas. Clique abre `<dialog>` modal com controles completos.
- **Responsividade**: 3 breakpoints minimos (420px, 700px, 900px). Sem barra de rolagem na visao principal.
- **Escala termica com floor**: `thermalColor(val, max, floor=40)` — temperaturas abaixo do floor sao verde; a rampa de cores vai do floor ate o teto (tjmax). Idle deve ser verde, nao amarelo.
- **Indicadores no overview**: estado ativo (curva de ventoinha, turbo, etc.) visivel no tile sem abrir o modal. Usar borda colorida + badge no `<span>` do tile.
- **Controles visiveis**: nao esconder controles importantes atras de acordeoes fechados. `<details open>` para controles que o usuario vai procurar.

## Interfaces de hardware (Linux)

### Temperatura e ventoinhas
- **hwmon/sysfs**: `/sys/class/hwmon/hwmon*/` — `temp*_input`, `pwm*`, `pwm*_enable`, `fan*_input`.
- **pwm_enable**: `0` = max, `1` = manual, `2` = auto (firmware EC).
- **Firmware auto (pwm_enable=2)**: entrega controle ao EC. Em notebooks Acer, o EC e conservador e demora a reagir — nao confiar em auto para temperaturas ja altas.
- **Curva por formula**: servico separado que le temperaturas e calcula PWM proporcional. Segmentos `[(temp_min, temp_max, pwm_min, pwm_max)]`. Posta no servidor via API com flag `curve: True` para nao ser desligado pelo proprio servidor.
- **Marker file**: `$XDG_RUNTIME_DIR/nome-curve-active` — presenca indica curva ativa. O status endpoint le esse marker.
- **Restricoes de ativacao**: a curva deve ativar em qualquer perfil, nao apenas turbo+AC. So bloquear por `writes_blocked` ou `predator_turbo.enabled`.
- **systemd notify**: servico de curva deve usar `Type=notify` com `READY=1` via `NOTIFY_SOCKET` e heartbeats `WATCHDOG=1` a cada `WatchdogSec/2`.

### Perfis de firmware
- **platform_profile**: `/sys/firmware/acpi/platform_profile` — controla CPU + GPU + ventoinhas como pacote. Nao da para separar CPU de GPU.
- **Escrita direta no sysfs**: nao confiar em `powerprofilesctl` (PPD) — retorna exit 0 sem aplicar quando sysfs esta em perfil que PPD nao conhece (quiet, balanced-performance). Escrever direto em `/sys/firmware/acpi/platform_profile`.
- **Readback retry**: firmware EC demora ate 2.5s para estabilizar apos troca de perfil. Padrao: 5 tentativas com 0.5s de intervalo. Se readback nunca confere, ativar `writes_blocked`.
- **Mapeamento**: manter um `PROFILE_MAP` que traduz nomes amigaveis para valores de sysfs. Todos os perfis devem usar escrita direta (firmware), nao PPD.

### GPU NVIDIA
- **nvidia-smi**: query CSV com `--query-gpu=field1,field2 --format=csv,noheader,nounits`. Uma chamada com todos os campos.
- **nvidia-settings**: offsets de clock, PowerMizer. Precisa de display (`:0` ou `:1`).
- **Controles independentes**: power limit, clock offset e PowerMizer funcionam independente do `platform_profile`. Sao os unicos controles "so GPU".
- **Cache de detalhe**: `nvidia-smi -q -d POWER,PERFORMANCE,TEMPERATURE` e pesado; cache de 30s.

### Modulos kernel customizados (DKMS)
- **DKMS**: quando o console depende de modulo kernel compilado (ex: `facer` para substituir `acer_wmi`), instalar via DKMS para recompilar automaticamente a cada update de kernel.
- **dkms.conf**: declarar `AUTOINSTALL="yes"` e `MAKE[0]` com `KERNELDIR=/lib/modules/${kernelver}/build`.
- **Boot service**: criar unit `Type=oneshot` com `After=multi-user.target` que carrega o modulo e reaplica permissoes sysfs (o driver recria os arquivos como `root:root 644`).
- **Permissoes pos-carga**: `chgrp video` + `chmod g+w` em `platform_profile`, `turbo_state` e `pwm*` apos `modprobe`/`insmod`. Sem isso, o servidor (que roda como usuario) nao consegue escrever.
- **install.sh deve integrar**: chamar `install-dkms.sh`, compilar, carregar o modulo e criar o boot service. Out-of-the-box para novos usuarios.

### Python: armadilhas
- **Escopo de variavel em for**: `for command in commands:` dentro de uma funcao cria variavel local que sombra a funcao de modulo `command()` em todo o escopo da funcao. Usar nomes diferentes (`cmd`, `item`).
- **Subprocess timeout**: sempre passar `timeout=` em `subprocess.run`. Hardware travado pode bloquear o processo inteiro.

## Como criar um console para maquina nova

### 1. Inventario
```bash
# Listar todos os hwmon
for d in /sys/class/hwmon/hwmon*/; do echo "$d: $(cat $d/name 2>/dev/null)"; done
# Listar PWM
find /sys/class/hwmon -name 'pwm*_enable' 2>/dev/null
# NVIDIA
nvidia-smi --query-gpu=name,driver_version --format=csv,noheader
# Perfil
cat /sys/firmware/acpi/platform_profile_choices 2>/dev/null
# Backlight
ls /sys/class/backlight/
```

### 2. Estrutura minima
1. `app.py` com endpoints `/api/status` (GET) e `/api/*/apply` (POST).
2. `static/index.html` com overview tiles para cada subsistema encontrado.
3. `static/app.js` com polling (5s), Visibility API, gauges SVG.
4. `static/override.css` com tema.
5. `*-gtk.py` wrapper.

### 3. Checklist de entrega
- [ ] Servidor inicia e responde em `http://127.0.0.1:<porta>/api/status`
- [ ] Wrapper GTK abre e mostra o frontend
- [ ] Overview tiles mostram dados ao vivo
- [ ] Escala termica: idle = verde
- [ ] Polling para quando janela oculta
- [ ] Readback em toda escrita
- [ ] Snapshot/restore funciona
- [ ] Responsivo em 320px ate 2560px
- [ ] `.desktop` entry funciona
- [ ] `install.sh` e `uninstall.sh` testados
- [ ] Nenhum `sudo` no codigo
- [ ] Git inicializado, README com screenshots

## Gauges SVG

Arco de 270 graus, viewBox `0 0 120 105`:
```svg
<svg viewBox="0 0 120 105">
  <path d="M25 88A42 42 0 1 1 95 88" fill="none" stroke="#1e3a48" stroke-width="8"
        stroke-linecap="round"/>
  <path id="g-arc" d="M25 88A42 42 0 1 1 95 88" fill="none" stroke="#39e6a0"
        stroke-width="8" stroke-linecap="round"
        stroke-dasharray="197.92" stroke-dashoffset="197.92"/>
</svg>
```
Comprimento do arco: `0.75 * 2 * PI * 42 ≈ 197.92`. Preencher: `dashoffset = arcLength * (1 - fraction)`.

## Escala termica de 7 cores

```javascript
const THERMAL_SCALE = [
  "#39e6a0", "#2bc890", "#7dd900", "#ffd166", "#ffad24", "#ff7843", "#ff4444"
];
function thermalColor(val, max, floor = 40) {
  if (val <= 0 || max <= 0) return null;
  const ratio = val <= floor ? 0 : Math.min(1, (val - floor) / (max - floor));
  return THERMAL_SCALE[Math.min(6, Math.floor(ratio * 7))];
}
```

## Referencia viva

- Predator Console: `/home/USUARIO/predator-console/` — implementacao completa e testada.
- GitHub: `SEU-USUARIO/predator-console` — codigo aberto (GPL-3.0).
- Porta: 20616. Wrapper: `predator-console-gtk.py`.

## Fluxo de proposta

Mesmo fluxo P-8 do Agata. O programa de hardware pode morar fora do repo `~/agata` (como o Predator Console), mas a skill, as specs e as propostas de evolucao moram no repo. Mudancas esteticas (CSS, rotulos) seguem a regra de assinatura por tipo: sem assinatura, aplicadas direto, com aviso ao Humano.

## Missão vigente (Humano, 09/12/2026)

Compreender o que veio antes. O nome das coisas é ferramenta de iluminação. Mudar de ideia frente à incerteza é força. Memórias enxutas e proporcionais à fonte, escritas para que qualquer modelo entenda o sistema de maneira tranquila e humana. Ao abrir, identifique e pacifique todos os componentes de forma ativa e conclusiva.


## Atualização contínua (mecanismo, 09/12/2026)

Esta skill se atualiza pelo uso. Quando algo funcionar ou falhar dentro do seu escopo:
1. **Registre** com o mecanismo: `python3 scripts/agata_aprender.py --skill NOME --autor MODELO "texto"` (ou tool `agata_aprender` no MCP). Escreve no arquivo e anota no cache.
2. **Refine 3X**: lógica, borda, concorrência — o refinamento é parte da correção.
3. **Anote** no cache do Conselho o resultado (`cache_conselho.py anotar`).
4. **Busque antes de inventar**: Alexandria (`acervo.py consultar`) e cache já têm a maioria das respostas.
5. **Peça melhoria**: ao encontrar lacuna, diga — "melhoria encontrada:" seguido do que falta. Não espere.

### Aprendizados
(vazio — o primeiro modelo que usar esta skill e aprender algo, registra aqui)
