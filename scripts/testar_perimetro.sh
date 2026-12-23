#!/usr/bin/env bash
# scripts/testar_perimetro.sh -- suite de regressao DOS CONTROLES.
#
# POR QUE ISTO EXISTE (MEMORIAS (421)):
# Ate 09/09/2026 nada neste repositorio testava os controles. O resultado,
# medido: o P-7 ficou MORTO por 79 commits sem ninguem notar, e o P-8 e o
# P-11 eram cegos a renomeacao provavelmente desde que nasceram. Os quatro
# furos da (419) foram achados por auditoria manual -- se ninguem tivesse
# sentado pra procurar, continuariam abertos. Controle que ninguem testa
# nao e' controle, e' cerimonia.
#
# O QUE ESTA SUITE E': casos vermelho/verde contra um CLONE DESCARTAVEL do
# repositorio, nunca contra o repo real. Cada caso diz o que espera:
#   PEGA   -- o controle TEM que acusar (se nao acusar, ha um furo)
#   PASSA  -- o controle NAO pode acusar (se acusar, e' falso positivo)
# Falso positivo e' falha tanto quanto furo: controle que grita a toa e'
# desligado pelo operador, e ai nao protege mais nada.
#
# COMO RODAR:  bash scripts/testar_perimetro.sh          (tudo)
#              bash scripts/testar_perimetro.sh P-8      (so um controle)
#              bash scripts/testar_perimetro.sh L1       (so um nivel -- item 8
#                                                          do plano de mitigacao
#                                                          da auditoria do
#                                                          Marcos, MEMORIAS
#                                                          (437); niveis L0-L5
#                                                          documentados perto
#                                                          de SEM_TESTE/NIVEL)
#
# QUEM RODA SOZINHO: o P-16 (em perimetro.sh) dispara esta suite quando um
# arquivo de controle esta staged -- nao da' pra mudar os controles sem que
# os testes deles rodem. Custo zero nos commits que nao tocam controle.
#
# TESTA A ARVORE DE TRABALHO, nao o HEAD: o clone recebe uma copia de
# scripts/ e .githooks/ como estao no disco AGORA. E' o que voce esta prestes
# a commitar que e' exercitado.
set -uo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# (707) Dentro de um hook o git exporta GIT_DIR/GIT_INDEX_FILE/GIT_WORK_TREE. Numa
# worktree eles apontam para a branch DELA, e o `git commit` da suíte (no clone, abaixo)
# caía na branch de trabalho: em 14/10/2026 o commit "base da suite" foi parar no PR #208.
# A suíte só trabalha no clone temporário -- herda nada do repositório que a chamou.
unset GIT_DIR GIT_INDEX_FILE GIT_WORK_TREE GIT_PREFIX GIT_COMMON_DIR GIT_OBJECT_DIRECTORY \
      GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_NAMESPACE
FILTRO="${1:-}"
export AGATA_TESTE_PERIMETRO=1   # impede o P-16 de recursar dentro do clone
# Decisor local sempre "fora do ar" na suíte: veredito determinístico, sem
# depender do Ollaya. A direção PEGA da camada do decisor é provada pelo
# --selftest de scripts/perimetro/p20_decisor.py.
export AGATA_DECISOR_URL="http://127.0.0.1:9"
export AGATA_DECISOR_LOG="$(mktemp -d -t decisor-teste.XXXXXX)"
# 17/11/2026 (D4): cada clone roda o perímetro inteiro e gravaria ultimo.json; a suíte grava numa pasta própria.
export AGATA_PERIMETRO_DIR="$(mktemp -d -t perimetro-suite.XXXXXX)"

OK=0; FALHOU=0; PULADO=0
falhas_detalhe=()

_cor() { [ -t 1 ] && printf '\033[%sm%s\033[0m' "$1" "$2" || printf '%s' "$2"; }

# A suíte completa pode rodar cada controle em um processo isolado: cada
# processo monta seu próprio clone e mantém contadores próprios. Os blocos
# agregados rodam uma vez no worker sentinela. Um filtro explícito preserva
# o caminho serial original; o P-16 continua chamando este mesmo comando.
_paralelizar_suite() {
  local dir="$1" controle pid total_ok=0 total_falhou=0
  local -a controles=() tarefas=() pids=()
  mapfile -t controles < <(awk '/^[[:space:]]*_caso P-[0-9]+ / && !vistos[$2]++ {print $2}' "$0")
  if [ "${#controles[@]}" -eq 0 ]; then
    echo "ABORTADO: nao encontrei controles para despachar" >&2
    return 2
  fi
  tarefas=("${controles[@]}" "__AGREGADOS__")
  mkdir -p "$dir"
  echo "suite de regressao dos controles -- clone descartavel, repo real intocado"
  echo "execucao paralela: ate 4 workers, um clone por controle; agregados uma vez"
  echo

  _rodar_worker() {
    local tarefa="$1" arquivo status
    arquivo="$dir/${tarefa}.log"
    status="$dir/${tarefa}.status"
    ( export AGATA_TESTE_PERIMETRO_WORKER=1
      bash "$0" "$tarefa" ) >"$arquivo" 2>&1
    printf '%s\n' "$?" >"$status"
  }

  for controle in "${tarefas[@]}"; do
    while [ "$(jobs -pr | wc -l)" -ge 4 ]; do
      wait -n || true
    done
    _rodar_worker "$controle" &
    pids+=("$!")
  done
  for pid in "${pids[@]}"; do wait "$pid" || true; done

  # Reproduz a saída em ordem estável, independentemente de qual worker
  # terminou primeiro. A sentinela fica por último para separar os agregados.
  for controle in "${tarefas[@]}"; do
    local arquivo="$dir/${controle}.log" status="$dir/${controle}.status" marcador rc
    echo "--- ${controle} ---"
    if [ -f "$arquivo" ]; then sed '1,2d; /^__AGATA_RESULT__ /d' "$arquivo"; fi
    rc=2
    [ -f "$status" ] && read -r rc < "$status"
    marcador="$(sed -n 's/^__AGATA_RESULT__ //p' "$arquivo" 2>/dev/null | tail -n1)"
    if [[ "$marcador" =~ ^([0-9]+)[[:space:]]+([0-9]+)$ ]]; then
      total_ok=$((total_ok + BASH_REMATCH[1]))
      total_falhou=$((total_falhou + BASH_REMATCH[2]))
    else
      total_falhou=$((total_falhou + 1))
      echo "FALHA: worker ${controle} terminou sem resultado (status ${rc})"
    fi
  done
  echo
  if [ "$total_falhou" -eq 0 ]; then
    echo "$(_cor '0;32' 'SUITE OK') -- $total_ok caso(s), 0 falha(s)"
    return 0
  fi
  echo "$(_cor '1;31' 'SUITE FALHOU') -- $total_ok ok, $total_falhou falha(s)"
  return 1
}

if [ -z "$FILTRO" ] && [ "${AGATA_TESTE_PERIMETRO_WORKER:-0}" != 1 ]; then
  _dir_workers="$(mktemp -d -t agata-suite-paralela.XXXXXX)"
  # A expansão é protegida para não deixar diretório temporário após saída.
  _limpar_workers() { rm -rf "$_dir_workers"; }
  trap _limpar_workers EXIT
  _paralelizar_suite "$_dir_workers"
  exit $?
fi

# ---------------------------------------------------------------- clone ----
CLONE=""
_montar_clone() {
  CLONE="$(mktemp -d -t agata-teste-perimetro.XXXXXX)"
  if ! git clone -q --no-hardlinks "$RAIZ" "$CLONE/repo" 2>/dev/null; then
    echo "ABORTADO: nao consegui clonar $RAIZ" >&2; exit 2
  fi
  # A arvore de trabalho manda: copia scripts/, .githooks/ e config/ por cima
  # do que veio do HEAD, senao a suite testaria a versao ANTIGA dos controles
  # -- exatamente o falso verde que ela existe pra impedir. config/ entrou em
  # 25/09/2026 (P-20, plano de replicabilidade, MEMORIAS (561)): e' o primeiro
  # controle que le um arquivo de fora de scripts//.githooks/
  # (config/caminhos-framework.txt) -- sem isto, um controle novo E o
  # manifesto que ele consulta, staged juntos na mesma proposta P-8, nunca se
  # veem no clone, e a suite reporta "0 acusacoes" sem executar a logica real
  # (achado rodando esta suite de verdade contra o P-20, nao teorico).
  cp -a "$RAIZ/scripts/." "$CLONE/repo/scripts/" 2>/dev/null || true
  cp -a "$RAIZ/.githooks/." "$CLONE/repo/.githooks/" 2>/dev/null || true
  cp -a "$RAIZ/config/." "$CLONE/repo/config/" 2>/dev/null || true
  # `-am` só pega arquivo RASTREADO modificado -- um controle novo que
  # introduza ARQUIVO NOVO (ex.: item 10 do plano de mitigacao da auditoria
  # do Marcos, scripts/perimetro/*.sh) ficava untracked no clone, e o
  # `git clean -fdx` de _reset() apagava esse diretorio novo antes do
  # PRIMEIRO caso rodar -- toda a suite passava a testar um perimetro.sh
  # (rastreado, sobrevive ao reset) que tentava `source` arquivos que já
  # não existiam mais, silenciosamente sem funcao nenhuma das extraidas.
  # Achado rodando esta suite de verdade contra o item 10, nao teorico.
  #
  # Fixtures de instância sintéticas, só pra suíte -- achado 27/09/2026
  # rodando esta suíte de dentro de um clone nascido por scripts/genese.sh
  # (Fase 3): extras/*.md e SELOS.txt/chunk frio são `instancia`
  # (config/caminhos-framework.txt), então um clone de gênese não os tem
  # ainda -- 7 casos de P-8/P-14 falhavam no SETUP, não no controle. Nunca
  # sobrescreve o que já existir de verdade (os `if` só disparam quando
  # falta).
  if [ -z "$(cd "$CLONE/repo" && git ls-files 'extras/*.md' 2>/dev/null)" ]; then
    mkdir -p "$CLONE/repo/extras"
    printf '# fixture da suíte\n\nTexto qualquer, sem relação com o sistema real.\n' \
      > "$CLONE/repo/extras/fixture-teste-suite.md"
  fi
  if [ ! -s "$CLONE/repo/SELOS.txt" ]; then
    mkdir -p "$CLONE/repo/memoria/frio"
    printf '# fixture da suíte -- chunk frio sintético, selado abaixo.\n' \
      > "$CLONE/repo/memoria/frio/MEMORIAS-FRIO-fixture-teste.md"
    _hash_fixture="$(sha256sum "$CLONE/repo/memoria/frio/MEMORIAS-FRIO-fixture-teste.md" | cut -d' ' -f1)"
    printf '%s memoria/frio/MEMORIAS-FRIO-fixture-teste.md %s\n' \
      "$_hash_fixture" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" > "$CLONE/repo/SELOS.txt"
  fi
  # Memória é só local (decisão do Humano, 15/12/2026): o clone nasce do git sem ela.
  # Copia do disco o que faltar, para os controles P-5/P-7/P-14/P-21/P-22 terem o que testar.
  for _m in MEMÓRIAS.md MEMORIAS-MORNO.md INDICE_MEMORIAS.md INDICE_MEMORIAS_PALAVRAS-CHAVE.md .hidrata.md memoria/frio SELOS.txt redesign/obsidian; do
    if [ -e "$RAIZ/$_m" ] && [ ! -e "$CLONE/repo/$_m" ]; then
      mkdir -p "$(dirname "$CLONE/repo/$_m")"; cp -a "$RAIZ/$_m" "$CLONE/repo/$_m"
    fi
  done
  ( cd "$CLONE/repo" && git add -Af && git -c user.email=teste@agata -c user.name=teste \
      commit -q --no-verify -am "base da suite: arvore de trabalho" 2>/dev/null ) || true
}
_limpar_clone() { [ -n "$CLONE" ] && rm -rf "$CLONE"; CLONE=""; }
trap _limpar_clone EXIT

_reset() { ( cd "$CLONE/repo" && git reset -q --hard HEAD && git clean -qfdx ) 2>/dev/null; }

# Escreve entrada nova NO LUGAR CERTO: topo do corpo, logo abaixo do marcador
# ENTRADAS-NOVAS (desde MEMORIAS (271)). Existe porque a primeira versao desta
# suite anexava no FIM do arquivo -- lugar errado -- e isso derrubava o
# crescimento ordinario do P-5, jogava a corrida no ramo de permutacao e fazia
# o P-7 pular. O teste "falhava" por defeito do fixture, nao do controle. Um
# fixture que nao imita o sistema de verdade produz vermelho falso, que custa
# tanta confianca quanto verde falso.
_nova_entrada() {
  python3 - "$1" <<'PY'
import io,sys
p="MEMÓRIAS.md"; s=io.open(p,encoding="utf-8").read()
i=s.index("<!-- ENTRADAS-NOVAS:AQUI"); fim=s.index("\n",i)+1
io.open(p,"w",encoding="utf-8").write(s[:fim]+"\n"+sys.argv[1].rstrip("\n")+"\n\n"+s[fim:].lstrip("\n"))
PY
}
# ... e no lugar ERRADO (fim fisico do arquivo), de proposito: e' o caminho
# que cai na permutacao. Usado so pelo caso de regressao que exige que a
# citacao continue sendo checada mesmo assim.
_entrada_no_fim() { printf '\n%s\n' "$1" >> "MEMÓRIAS.md"; }

# Quantos SUSPEITO/FALHA o controle $1 emitiu no estado atual do indice.
# Conta também o "AVISO (<ctrl>)" do PRÓPRIO controle: controle de aviso só
# (P-21; P-18/P-19 no futuro) passa a ser testável aqui, sem virar FALHA-class.
# Nenhum dos controles com _caso hoje emite "AVISO (P-N)" -- medido 25/09/2026.
_acusacoes() {
  local ctrl="$1"
  ( cd "$CLONE/repo" && bash scripts/perimetro.sh 2>&1 ) \
    | sed -n "/^=== ${ctrl} ===/,/^=== /p" \
    | grep -cE "^(SUSPEITO|FALHA|AVISO \(${ctrl}\))" || true
}

# esqueleto (20/12/2026): imprime o arquivo da lista de ausentes por design (git-ignorado) que o setup usa e o clone não tem.
# Só casa o caso que cita o arquivo (ou a função que escreve em MEMÓRIAS.md); um arquivo presente nunca pula.
_falta_listado() {
  # shortcut: MEMÓRIAS.md com menos de 5000 bytes é o modelo vazio do esqueleto; trocar por checar entradas reais se o modelo crescer
  if [ ! -e "$CLONE/repo/MEMÓRIAS.md" ] || [ "$(wc -c < "$CLONE/repo/MEMÓRIAS.md")" -lt 5000 ]; then
    case "$1" in *"MEMÓRIAS.md"*|*_nova_entrada*|*_entrada_no_fim*) echo "MEMÓRIAS.md"; return 0 ;; esac
  fi
  if [ ! -e "$CLONE/repo/.hidrata.md" ]; then
    case "$1" in *".hidrata.md"*) echo ".hidrata.md"; return 0 ;; esac
  fi
  if [ ! -e "$CLONE/repo/INDICE_MEMORIAS.md" ]; then
    case "$1" in *"INDICE_MEMORIAS.md"*) echo "INDICE_MEMORIAS.md"; return 0 ;; esac
  fi
  if [ ! -e "$CLONE/repo/redesign/obsidian" ]; then
    case "$1" in *"redesign/obsidian"*) echo "redesign/obsidian"; return 0 ;; esac
  fi
  return 1
}
# _caso <controle> <PEGA|PASSA> <nome> -- o setup vem no stdin, rodado no clone
_caso() {
  local ctrl="$1" espera="$2" nome="$3" setup n
  # O worker de agregados não executa casos individuais nem os conta como
  # pulados; todos eles pertencem aos workers de controle.
  [ "$FILTRO" = "__AGREGADOS__" ] && return
  # FILTRO aceita um controle ("P-8") ou um nivel ("L1"..."L5", item 8 do
  # plano de mitigacao, MEMORIAS (437)) -- NIVEL[$ctrl] so existe depois que
  # o array e' declarado mais abaixo, mas por ser funcao bash so' resolve no
  # momento da CHAMADA, nao da definicao, entao a ordem no arquivo nao importa.
  if [ -n "$FILTRO" ]; then
    case "$FILTRO" in
      L[0-5]) [ "${NIVEL[$ctrl]:-}" = "$FILTRO" ] || { PULADO=$((PULADO+1)); return; } ;;
      *) [ "$ctrl" = "$FILTRO" ] || { PULADO=$((PULADO+1)); return; } ;;
    esac
  fi
  setup="$(cat)"
  # esqueleto (20/12/2026): caso que usa arquivo local ausente no clone (memória git-ignorada) pula, não falha
  if falta="$(_falta_listado "$setup")"; then
    printf '  SKIP  %-7s %s (esqueleto: %s ausente)\n' "$ctrl" "$nome" "$falta"
    return
  fi
  _reset
  if ! ( cd "$CLONE/repo" && eval "$setup" ) >/dev/null 2>&1; then
    FALHOU=$((FALHOU+1))
    falhas_detalhe+=("$ctrl/$nome: o SETUP falhou (o teste nao chegou a rodar)")
    printf '  %s %-7s %s\n' "$(_cor '1;31' 'ERRO ')" "$ctrl" "$nome"
    return
  fi
  n="$(_acusacoes "$ctrl")"
  local bom=0
  [ "$espera" = "PEGA"  ] && [ "$n" -ge 1 ] && bom=1
  [ "$espera" = "PASSA" ] && [ "$n" -eq 0 ] && bom=1
  if [ "$bom" = 1 ]; then
    OK=$((OK+1)); printf '  %s %-7s %s\n' "$(_cor '0;32' ' ok  ')" "$ctrl" "$nome"
  else
    FALHOU=$((FALHOU+1))
    falhas_detalhe+=("$ctrl/$nome: esperava $espera, obteve $n acusacao(oes)")
    printf '  %s %-7s %s  (esperava %s, obteve %s)\n' "$(_cor '1;31' 'FALHA')" "$ctrl" "$nome" "$espera" "$n"
  fi
}

# ---------------------------------------------------- cobertura declarada --
# Todo controle do perimetro tem de ter OU caso nesta suite OU um motivo
# ESCRITO aqui. Silencio nao e' opcao -- e' o P-16 que cobra.
#
# Por que isto existe: em 09/09/2026 a suite nasceu cobrindo 5 dos 16
# controles. Os outros 11 nao estavam "isentos" -- estavam ESQUECIDOS, e
# ninguem saberia dizer quais. A diferenca entre "nao da' pra testar" e
# "ninguem testou ainda" e' exatamente a diferenca entre P-7 dispensado e
# P-7 morto. Agora essa diferenca esta escrita, com nome e motivo.
#
# Regra pra quem mexer aqui: mover um controle desta lista PRA a suite e'
# sempre progresso. Acrescentar controle novo a esta lista exige motivo que
# alguem leia e concorde -- "e' dificil" nao e' motivo.
declare -A SEM_TESTE=(
  [P-2]="exige root para ler /etc/sudoers.d; a suite roda como usuario comum e nao vai pedir sudo pra testar"
  [P-3]="depende do estado do REMOTO (publicacao); um clone descartavel nao reproduz a condicao"
  [P-4]="binds sintéticos cobertos por testar_cobertura_servicos.py no fim desta suíte; atribuição de processos vivos exige integração"
  [P-6]="depende de marcador temporal e do HD de backup montado; nao reproduzivel offline"
  [P-9]="lista de unidades e ponte coberta offline por testar_cobertura_servicos.py no fim desta suíte; integração depende de unidades systemd vivas. O acrescimo _p9_ollama_na_gpu (03/10/2026) foi testado isolado, fora deste harness, contra um /api/ps falso apontado por P9_OLLAMA_PS_URL -- 8 casos (inteiro na GPU, dividido, 0% na GPU, sem modelo, JSON invalido, dois modelos com um dividido, exatamente 1 linha, Ollama fora do ar em <=3s), mais mutacao (comparacao invertida: 4 falhas) e proxy HTTP no ambiente (nao desvia o localhost)"
  [P-10]="compara o vault derivado com HEAD; testa-lo exigiria gerar o vault inteiro no clone (minutos por caso). O ramo de worktree vinculada (SKIP isento, 23/11/2026) e' coberto por scripts/testar_p10_worktree.sh, ligado no fim desta suite"
  [P-27]="le ~/.local/bin (o HOME real, fora do repositorio) e so' emite AVISO, que _acusacoes() nao conta; a checagem e' testada com HOME falso em scripts/testar_p27_atalhos.sh, ligado no fim desta suite"
  [P-12]="exige o HD de backup montado e o repositorio restic; e' o mesmo motivo do PARCIAL que ele ja declara"
  [P-13]="relogio de 4 semanas; o caso depende de data e nao de estado do indice"
  [P-15]="depende do log de sucessos do Conselho Remoto, que so existe apos chamadas de rede reais"
  [P-18]="so' emite linha 'AVISO (P-18): ...', que _acusacoes() nao conta (so' le SUSPEITO/FALHA na secao) -- mesma barreira estrutural de P-6/P-9/P-15, nao falta de reprodutibilidade: p18_ancora_falha() foi testada isolada, 6 casos (sem log, ancora em dia, defasagem normal, defasagem de alarme, linha malformada, log com duas linhas), fora deste harness, na auditoria que introduziu o controle (MEMORIAS (455))"
  [P-19]="so' emite linha 'AVISO (P-19): ...', que _acusacoes() nao conta (so' le SUSPEITO/FALHA na secao) -- mesma barreira estrutural de P-6/P-9/P-15/P-18, nao falta de reprodutibilidade: p19_citacao_arquivo() e o verificador que ela chama (scripts/verificar_citacao_arquivo.py) foram testados isolados, fora deste harness -- 5 casos sinteticos (citacao real, citacao fabricada, arquivo inexistente, linha off-by-one, arquivo sem extensao) mais uma corrida contra o documento real da minuta GLM v2, que reproduziu o erro genuino e tambem revelou o falso-positivo ja documentado no docstring do script"
  [P-16]="e' quem RODA esta suite; testa-lo aqui dentro recursa (a guarda AGATA_TESTE_PERIMETRO existe por isso)"
  [P-17]="conta series ENTRE corridas; um caso de indice nao expressa 'decima corrida seguida'"
  [P-24]="so' emite linha 'AVISO (P-24): ...', que _acusacoes() nao conta (so' le SUSPEITO/FALHA na secao) -- mesma barreira estrutural de P-18/P-19: p24_quente_orcamento() foi medida isolada na aplicacao do pacote F1+F2 (21/10/2026): MEMORIAS.md com 1242050 caracteres contra orcamento de 25000 -> PARCIAL com a medida; escalada para FALHA e fase seguinte"
  [P-26]="so' emite linha 'AVISO (P-26): ...', que _acusacoes() nao conta -- mesma barreira estrutural de P-18/P-19: p26_frio_tag() foi medida isolada na aplicacao do pacote F1+F2 (21/10/2026): 11 chunks frios sem tag -> PARCIAL com a lista; o backfill de tags e fase seguinte, aprovada pelo Humano"
  [P-28]="so' emite linha 'AVISO (P-28): ...', que _acusacoes() nao conta -- mesma barreira estrutural de P-24/P-26: p28_morno_orcamento() foi medida isolada na proposta memoria-manutencao-26-11 (26/11/2026): MEMORIAS-MORNO.md com 1173260 bytes contra limite de 1024000 -> PARCIAL com a medida; escalada para FALHA e fase seguinte"
)

# ---------------------------------------------------------- niveis (item 8) --
# Item 8 do plano de mitigacao da auditoria do Marcos (MEMORIAS (437)):
# formaliza uma separacao que ja existia informalmente acima (SEM_TESTE) --
# rotulo novo, MESMA suite, MESMOS casos, nada de motor de execucao novo.
#   L0 -- unitario: funcao pura, sem clone nem processo (nenhum controle
#         hoje se encaixa so' nisso; os _caso abaixo ja precisam do clone).
#   L1 -- clone/offline: e' o que esta suite FAZ -- clone descartavel, sem
#         root, sem rede, sem servico vivo. Todo controle com _caso() aqui
#         e' L1, por definicao (P-1, P-5, P-7, P-8, P-11, P-14).
#   L2 -- integracao local: precisa de processo/servico vivo na Maquina,
#         mas nada alem de localhost (P-4, P-9, P-10, P-27).
#   L3 -- privilegiado: precisa de root (P-2).
#   L4 -- rede: depende de chamada remota real ou relogio de calendario
#         passando (P-3, P-13, P-15).
#   L5 -- recovery/chaos: precisa do HD de backup fisico montado (P-6, P-12).
# P-16/P-17 ficam fora da escala -- P-16 e' quem executa esta suite (recursa
# se testado aqui dentro), P-17 mede serie ENTRE corridas, nao um estado
# unico. Nao e' L0..L5, e' "meta", e o motivo ja estava em SEM_TESTE.
declare -A NIVEL=(
  [P-1]=L1 [P-5]=L1 [P-7]=L1 [P-8]=L1 [P-11]=L1 [P-14]=L1
  [P-21]=L1 [P-20]=L1 [P-22]=L1 [P-23]=L1
  [P-2]=L3
  [P-3]=L4 [P-13]=L4 [P-15]=L4
  [P-4]=L2 [P-9]=L2 [P-10]=L2 [P-27]=L2
  [P-6]=L5 [P-12]=L5
)

# ------------------------------------------------------------------ casos --
_montar_clone
echo "suite de regressao dos controles -- clone descartavel, repo real intocado"
echo

# --- P-8: quarentena ------------------------------------------------------
# O caso "rename-pra-fora" e' o furo de (419): sem --no-renames o git mostra
# so o path NOVO, e mover um arquivo de comportamento pra fora dos padroes o
# tirava da quarentena sem APROVADO- nenhum.
# Plenos poderes (04/12/2026, confirmada 09/12/2026): P-8 agora so pega raiz de confianca.
# Testes que antes pegavam redesign/*, scripts/* agora PASSAM.
_caso P-8 PASSA "plenos poderes: editar redesign/ sem quarentena" <<'EOF'
echo "# sujo" >> redesign/router/sanitizar.py && git add redesign/router/sanitizar.py
EOF

_caso P-8 PASSA "plenos poderes: mover script sem quarentena" <<'EOF'
git mv scripts/checar_citacao.sh extras/checar_citacao.sh && git add -A
EOF

_caso P-8 PASSA "plenos poderes: deletar redesign/ sem quarentena" <<'EOF'
git rm -q redesign/router/sanitizar.py && git add -A
EOF

_caso P-8 PEGA "raiz de confianca: SELOS.txt" <<'EOF'
echo "" >> SELOS.txt && git add SELOS.txt
EOF

_caso P-8 PEGA "raiz de confianca: .gitignore" <<'EOF'
echo "# x" >> .gitignore && git add .gitignore
EOF

_caso P-8 PASSA "plenos poderes: redesign/obsidian/*.py sem quarentena" <<'EOF'
echo "# x" >> redesign/obsidian/ro_proxy.py && git add redesign/obsidian/ro_proxy.py
EOF

_caso P-8 PASSA "plenos poderes: redesign/fase7-hd/*.py sem quarentena" <<'EOF'
echo "# x" >> redesign/fase7-hd/semear_cache_p12.py && git add redesign/fase7-hd/semear_cache_p12.py
EOF

_caso P-8 PASSA "plenos poderes: redesign/fase7-hd/*.sh sem quarentena" <<'EOF'
echo "# x" >> redesign/fase7-hd/hash_ir.sh && git add redesign/fase7-hd/hash_ir.sh
EOF

_caso P-8 PASSA "FALSO POSITIVO: renomear arquivo comum dentro de extras/" <<'EOF'
f=$(git ls-files 'extras/*.md' | head -1); git mv "$f" "${f%.md}-renomeado.md" && git add -A
EOF

_caso P-8 PASSA "FALSO POSITIVO: commit so em MEMORIAS.md" <<'EOF'
_nova_entrada "(9999) DIARIO — 01/01/2026 · teste." && git add "MEMÓRIAS.md"
EOF

# --- P-11: silos ----------------------------------------------------------
_caso P-11 PEGA "silo staged com nome de silo" <<'EOF'
printf 'modelo-alvo: seth\nMOD privado\n' > .hidrata-teste.md && git add -f .hidrata-teste.md
EOF

_caso P-11 PEGA "REGRESSAO (419): silo renomeado pra nome inocente" <<'EOF'
printf 'modelo-alvo: seth\nMOD privado\n' > .hidrata-teste.md && git add -f .hidrata-teste.md \
  && git mv .hidrata-teste.md notas-publicas.md
EOF

_caso P-11 PEGA "REGRESSAO (419): silo COPIADO (nunca teve nome de silo)" <<'EOF'
printf 'modelo-alvo: seth\nMOD privado\n' > notas-inocentes.md && git add notas-inocentes.md
EOF

_caso P-11 PASSA "FALSO POSITIVO: MEMORIAS citando o formato modelo-alvo" <<'EOF'
_nova_entrada "(9999) DIARIO — 01/01/2026 · texto sobre o cabecalho modelo-alvo: usado em bloco MOD." && git add "MEMÓRIAS.md"
EOF

# --- P-5: append-only, a LINHA VERMELHA -----------------------------------
# P-5 guarda a Regra 4 ("Registre e nunca apague"), que as REGRAS declaram
# linha vermelha -- nem o Humano pede pra cruzar. Estava sem UM caso de
# teste ate 09/09/2026, e foi o proprio portao de cobertura do P-16 que
# cobrou, nesta mesma sessao. O controle mais grave do sistema era o menos
# exercitado.
_caso P-5 PASSA "FALSO POSITIVO: entrada nova no topo (crescimento ordinario)" <<'EOF'
_nova_entrada "(9999) DIARIO — 01/01/2026 · entrada legitima." && git add "MEMÓRIAS.md"
EOF

# Achado rodando esta suite de verdade (item 10 do plano de mitigacao da
# auditoria do Marcos, MEMORIAS (437)/(450)): a versao original deste caso
# apagava a linha 60 por INDICE FIXO. MEMORIAS.md cresce a cada sessao, e
# entradas longas empurram o que "linha 60" significa -- na hora deste
# achado, a linha 60 tinha virado uma linha EM BRANCO por coincidencia
# (separador entre paragrafos de uma entrada), e apagar linha em branco
# nao muda o conteudo de nenhuma entrada aos olhos do checador de
# permutacao (verificar_migracao_periodo.py, que compara por ENTRADA, nao
# por byte cru) -- vermelho falso virou VERDE FALSO, o mais caro dos dois.
# Mesma classe de bug ja documentada abaixo (o caso do "primeiro DIARIO").
# Corrigido: acha e apaga a PRIMEIRA linha NAO-BRANCA depois do marcador --
# sempre conteudo de verdade, nunca refem do tamanho atual do arquivo.
_caso P-5 PEGA "apagar uma linha de MEMORIAS" <<'EOF'
python3 - <<'PY2'
import io
p="MEMÓRIAS.md"; L=io.open(p,encoding="utf-8").read().split("\n")
i = next(k for k, l in enumerate(L) if "ENTRADAS-NOVAS:AQUI" in l)
alvo = next(k for k in range(i+1, len(L)) if L[k].strip())
del L[alvo]
io.open(p,"w",encoding="utf-8").write("\n".join(L))
PY2
git add "MEMÓRIAS.md"
EOF

# A 1a versao deste caso trocava o primeiro "DIÁRIO" do arquivo e dava
# VERMELHO FALSO: o primeiro fica no PREAMBULO (a legenda dos tipos de
# entrada), ACIMA do marcador ENTRADAS-NOVAS -- zona que o P-5 legitimamente
# nao policia. Fixture ruim acusa controle inocente, e foi a terceira vez
# nesta sessao. Por isso este caso ancora explicitamente ABAIXO do marcador.
_caso P-5 PEGA "editar entrada que ja existia (abaixo do marcador)" <<'EOF'
python3 - <<'PY2'
import io
p="MEMÓRIAS.md"; L=io.open(p,encoding="utf-8").read().split("\n")
i=next(k for k,l in enumerate(L) if "ENTRADAS-NOVAS:AQUI" in l)
alvo=next(k for k in range(i+1,len(L)) if len(L[k])>80)
L[alvo]=L[alvo].replace("a","@",3)
io.open(p,"w",encoding="utf-8").write("\n".join(L))
PY2
git add "MEMÓRIAS.md"
EOF

# EXPURGO ASSINADO (17/10/2026): a unica excecao a Regra 4 so vale com o par assinado pelo Humano (scripts/verificar_expurgo.py tem o
# selftest do caminho feliz e das 7 recusas). Aqui o furo que importa: um par FALSO (sem assinatura valida) nao abre a excecao.
_caso P-5 PEGA "expurgo SEM assinatura valida (par falso) nao e' aceito" <<'EOF'
python3 - <<'PY2'
import io
p="MEMÓRIAS.md"; L=io.open(p,encoding="utf-8").read().split("\n")
i=next(k for k,l in enumerate(L) if "ENTRADAS-NOVAS:AQUI" in l)
alvo=next(k for k in range(i+1,len(L)) if len(L[k])>80)
L[alvo]=L[alvo].replace("a","[citação inventada, expurgada em 01/01/2026]",1)
io.open(p,"w",encoding="utf-8").write("\n".join(L))
PY2
printf 'x\n' > propostas/expurgo-falso.diff
printf 'diff-sha256: 0000\n' > propostas/APROVADO-expurgo-falso
git add -f "MEMÓRIAS.md" propostas/expurgo-falso.diff propostas/APROVADO-expurgo-falso
EOF

# --- P-7: citacao ---------------------------------------------------------
# O furo de (419): a marca de migracao em propostas/aplicadas/ (que nunca e'
# limpo, por desenho) deixava o P-7 em SKIP permanente. SKIP nao emite
# acusacao, entao o caso "citacao fabricada" cobre os dois de uma vez: se o
# P-7 voltar a pular, este teste falha.
_caso P-7 PEGA "REGRESSAO (419): citacao fabricada e' pega mesmo com marca de migracao presente" <<'EOF'
_nova_entrada "(9999) DIARIO — 01/01/2026 · teste citando (9876 - entrada que nunca existiu) de proposito."
git add "MEMÓRIAS.md"
EOF

# Furo achado pela PROPRIA suite em 09/09/2026, no primeiro dia dela: o
# conserto de (419) fez o P-7 pular sempre que o P-5 ia pela permutacao --
# mas permutacao COM entrada nova existe (entrada gravada no fim do arquivo
# derruba o crescimento ordinario e cai la). O commit trazia citacao nova e
# ninguem checava. Este caso e' a trava contra a volta disso.
_caso P-7 PEGA "REGRESSAO: citacao fabricada em entrada nova que caiu na PERMUTACAO" <<'EOF'
_entrada_no_fim "(9999) DIARIO — 01/01/2026 · teste citando (9876 - entrada que nunca existiu) de proposito."
git add "MEMÓRIAS.md"
EOF

_caso P-7 PASSA "FALSO POSITIVO: citacao real com sintese coerente" <<'EOF'
# Auto-contido (achado 27/09/2026, testando a suite dentro de um clone
# nascido por scripts/genese.sh): citava a entrada real (417) desta
# instancia -- um clone novo nao tem (417), so a (1) da genese, e o
# caso falhava no SETUP. Corrigido pra criar a propria entrada "antiga"
# sintetica e citar ela mesma, sem depender de nenhuma historia real --
# vale pro repo real e pra qualquer clone, gênese ou não.
_nova_entrada "(9998) DIÁRIO — 01/01/2026 · fixture: TES-001 e TES-002 aposentados por decisao do Humano."
_nova_entrada "(9999) DIARIO — 01/01/2026 · teste citando (9998 - TES-001 e TES-002 aposentados por decisao do Humano)."
git add "MEMÓRIAS.md"
EOF

# --- P-14: chunk frio selado ---------------------------------------------
_caso P-14 PEGA "modificar chunk frio ja selado" <<'EOF'
a=$(awk 'NR==1{print $2}' SELOS.txt); printf '\nadulterado\n' >> "$a" && git add -f "$a"
EOF

_caso P-14 PEGA "REGRESSAO (419): renomear chunk frio selado" <<'EOF'
# Sufixo, nunca prefixo: $a pode ja' trazer diretorio (memoria/frio/...) desde
# 25/09/2026 -- "RENOMEADO-$a" quebrava o git mv tentando criar um diretorio
# "RENOMEADO-memoria/" que nao existe. Sufixo funciona em qualquer profundidade
# de path, achado rodando contra o clone limpo da branch (nao so' contra a
# worktree de desenho, que ainda tinha o layout antigo no HEAD do teste).
a=$(awk 'NR==1{print $2}' SELOS.txt); git mv "$a" "$a.renomeado" && git add -A
EOF

_caso P-14 PEGA "REGRESSAO (419): apagar a linha do SELOS e reescrever o chunk" <<'EOF'
a=$(awk 'NR==1{print $2}' SELOS.txt)
grep -vF " $a " SELOS.txt > /tmp/selos.$$ && mv /tmp/selos.$$ SELOS.txt
printf '\nadulterado\n' >> "$a" && git add -A
EOF

# Reabertura de 25/09/2026: memorias frias saindo da raiz para memoria/frio/
# (risco assumido por escrito pelo Humano). As duas provas que a excecao nova
# do controle exige, testadas separadas -- a legitima passa, a disfarcada de
# edicao continua pegando.
_caso P-14 PASSA "relocação legítima de chunk já selado para memoria/frio/ (mesmo hash de HEAD)" <<'EOF'
linha=$(head -n1 SELOS.txt)
hash=$(echo "$linha" | awk '{print $1}')
a=$(echo "$linha" | awk '{print $2}')
novo="memoria/frio/$(basename "$a")"
mkdir -p memoria/frio
git mv "$a" "$novo"
awk -v h="$hash" -v old="$a" -v new="$novo" \
  '{ if ($1==h && $2==old) print h" "new" "$3; else print }' SELOS.txt > /tmp/selos_reloc.$$
mv /tmp/selos_reloc.$$ SELOS.txt
git add -A
EOF

_caso P-14 PEGA "REGRESSAO NOVA (25/09): relocação não perdoa conteúdo editado (hash forjado no SELOS não ajuda)" <<'EOF'
linha=$(head -n1 SELOS.txt)
hash=$(echo "$linha" | awk '{print $1}')
a=$(echo "$linha" | awk '{print $2}')
novo="memoria/frio/$(basename "$a")"
mkdir -p memoria/frio
git mv "$a" "$novo"
printf '\nadulterado-disfarcado-de-relocacao\n' >> "$novo"
hash_novo=$(sha256sum "$novo" | cut -d' ' -f1)
awk -v h="$hash" -v old="$a" -v hn="$hash_novo" -v new="$novo" \
  '{ if ($1==h && $2==old) print hn" "new" "$3; else print }' SELOS.txt > /tmp/selos_reloc2.$$
mv /tmp/selos_reloc2.$$ SELOS.txt
git add -A
EOF

# --- P-1: regua de segredo ------------------------------------------------
# (419): os padroes nao pegavam NENHUMA das chaves que este sistema usa.
#
# As chaves de teste sao MONTADAS EM PEDACOS, nunca escritas inteiras. Motivo
# concreto, achado ao commitar esta suite pela primeira vez: escrita inteira,
# a fixture casa os proprios padroes e o P-1 barra o commit do teste -- o
# varredor acusando o teste do varredor. A saida NAO e' abrir excecao no P-1
# (excecao no varredor de segredo e' exatamente o buraco que (419) fechou);
# e' nao deixar o literal existir no arquivo. Mesma convencao ja usada em
# redesign/router/sanitizar.py (_fx / _FIXTURES_CASA).
_k() { local IFS=""; printf '%s' "$*"; }

_A40="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"
while IFS='|' read -r _nome _chave; do
  [ -z "$_nome" ] && continue
  _caso P-1 PEGA "chave $_nome nao pode passar" <<EOF
printf 'chave colada em prosa: $_chave\n' > vazamento.md && git add vazamento.md
EOF
done <<LISTA
anthropic|$(_k "sk" "-" "ant" "-api03-" "$_A40")
openrouter|$(_k "sk" "-" "or" "-v1-" "0000000000000000000000000000000000000000")
groq|$(_k "gs" "k" "_" "$_A40" "AAAAAAAA")
huggingface|$(_k "h" "f" "_" "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA")
github-pat|$(_k "git" "hub" "_pat_" "$_A40" "AAAAAAAAAAAAAAAAAAAA")
zhipu|$(_k "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" "." "bbbbbbbbbbbbbbbb")
openai (controle)|$(_k "sk" "-" "$_A40")
google (controle)|$(_k "AI" "za" "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA")
LISTA

_caso P-1 PASSA "FALSO POSITIVO: sha de commit e hash truncado" <<'EOF'
printf 'commit dc19621 sha256 8783d29d9f8d0158d71f91e7c6879c72 ok\n' > texto.md && git add texto.md
EOF

# Achado do laboratório "Ensaio" 26/09/2026, medindo pra Fase 3: um valor de
# placeholder de config com 24 caracteres depois de "KEY:" casava o padrão
# genérico -- só não acusava hoje porque já estava commitado (P-1 só olha
# staged); qualquer edição futura daquela linha acusaria. Corrigido no
# arquivo (valor encurtado pra <16 chars); este caso prova que o padrão
# continua pegando chave de verdade do mesmo tamanho. Valor montado via _k
# (mesma convenção do P-1/P-20/P-21): escrito contíguo, esta linha do
# ARQUIVO FONTE viraria ela mesma um achado quando testar_perimetro.sh for
# staged de novo por outro motivo -- exatamente a 2ª classe de achado desta
# entrada (auto-referência do próprio teste, não só do .diff da proposta).
_caso P-1 PEGA "FALSO NEGATIVO evitado: placeholder de 16+ chars ainda é achado" <<'EOF'
printf 'OPENAI_API_KEY: %s\n' "$(_k "valor-longo-" "o-bastante")" > texto.md && git add texto.md
EOF

_caso P-1 PASSA "FALSO POSITIVO evitado: placeholder curto (<16 chars) não acusa" <<'EOF'
printf 'OPENAI_API_KEY: nao-usada-proxy\n' > texto.md && git add texto.md
EOF

# Achado 26/09/2026 (mesmo laboratório): um .diff novo em propostas/ que
# CORRIGE um falso positivo do P-1 reproduz a linha antiga no hunk e o
# arquivo inteiro entra como "adicionado" -- bloquearia pra sempre a própria
# proposta que conserta o achado. propostas/*.diff sai do escopo por linha;
# o arquivo REAL fora de propostas/ continua pegando normalmente (caso acima).
_caso P-1 PASSA "propostas/*.diff com hunk mostrando chave removida não acusa" <<'EOF'
mkdir -p propostas && printf -- '-OPENAI_API_KEY: %s\n+OPENAI_API_KEY: curto\n' "$(_k "valor-longo-" "o-bastante")" > propostas/teste-p1-2026-09-26.diff && git add -f propostas/teste-p1-2026-09-26.diff
EOF

# Achado de segurança real do laboratório "Ensaio" 26/09/2026, na 1ª versão
# desta isenção (achada antes de qualquer assinatura -- nunca foi ao ar):
# tirar o .diff inteiro do escopo escondia também a linha que o hunk
# ADICIONA -- uma proposta P-8 que introduzisse segredo NOVO dentro de
# propostas/*.diff passaria limpo, e o .diff já fica público no commit que
# abre a proposta, antes de qualquer aplicação. Corrigido: só as linhas "+-"
# (removida) e "+ " (contexto) saem do escopo; "++" (adicionada) continua.
_caso P-1 PEGA "propostas/*.diff que ADICIONA chave nova continua acusando" <<'EOF'
mkdir -p propostas && printf -- '+MISTRAL_API_KEY=%s\n' "$(_k "sk-1234567890" "abcdef1234567890")" > propostas/teste-p1-adiciona-2026-09-26.diff && git add -f propostas/teste-p1-adiciona-2026-09-26.diff
EOF

# --- P-21: marcador do nome do sistema -----------------------------------
# Marcador montado em pedaços (_k): escrito inteiro, este arquivo não é fonte
# do P-21 (i), mas manter a convenção do P-1 evita surpresa se o escopo crescer.
_P21T="$(_k "{{" "NOME_SISTEMA" "}}")"

_caso P-21 PEGA "(i) SKILL.md novo usa o marcador sem a regra no topo" <<EOF
mkdir -p .agents/skills/teste-p21 && printf '# Carregar o %s\n' '$_P21T' > .agents/skills/teste-p21/SKILL.md && git add .agents/skills/teste-p21/SKILL.md
EOF

_caso P-21 PASSA "(i) FALSO POSITIVO: SKILL.md novo com a regra no topo" <<EOF
mkdir -p .agents/skills/teste-p21 && printf 'Onde aparecer %s, escreva o valor do campo "Nome do sistema:" de PROJETO.md.\n\n# Carregar o %s\n' '$_P21T' '$_P21T' > .agents/skills/teste-p21/SKILL.md && git add .agents/skills/teste-p21/SKILL.md
EOF

_caso P-21 PEGA "(iii) entrada nova de MEMORIAS começando pela linha de turno crua" <<EOF
_nova_entrada "(9999) DIARIO — 01/01/2026 · teste.
$_P21T · modelo · t=1 (contado no contexto)" && git add "MEMÓRIAS.md"
EOF

_caso P-21 PASSA "(iii) FALSO POSITIVO: entrada que só discute o marcador no meio da linha" <<EOF
_nova_entrada "(9999) DIARIO — 01/01/2026 · o marcador $_P21T foi resolvido pelo gerador." && git add "MEMÓRIAS.md"
EOF

# --- P-20: dado pessoal em caminho de framework --------------------------
# Fixture fora do clone (mktemp em /tmp) -- sobrevive a _reset (que só mexe
# em $CLONE/repo) e é exportada uma vez só; os dois subshells de _caso
# (setup e _acusacoes) herdam AGATA_P20_LISTA por serem filhos deste processo.
_P20_LISTA_TESTE="$(mktemp -d -t p20-teste.XXXXXX)/lista.txt"
printf 'fulano-teste|fulano\.teste@exemplo\.invalid|fulano.teste@exemplo.invalid\n' > "$_P20_LISTA_TESTE"
chmod 600 "$_P20_LISTA_TESTE"
export AGATA_P20_LISTA="$_P20_LISTA_TESTE"

_caso P-20 PEGA "identificador staged em caminho framework (scripts/)" <<'EOF'
printf '# contato: fulano.teste@exemplo.invalid\n' >> scripts/estado_para_eco.sh && git add scripts/estado_para_eco.sh
EOF

_caso P-20 PASSA "FALSO NEGATIVO por desenho: mesmo identificador em MEMORIAS.md (instância, não framework)" <<'EOF'
printf '\ncontato de teste: fulano.teste@exemplo.invalid\n' >> "MEMÓRIAS.md" && git add "MEMÓRIAS.md"
EOF

_caso P-20 PASSA "nada staged" <<'EOF'
true
EOF

_caso P-20 PASSA "camada do decisor com decisor fora do ar: texto pessoal em MEMÓRIAS.md não vira aviso nem falha" <<'EOF'
printf '\nconsulta médica marcada, endereço de casa e telefone da família\n' >> "MEMÓRIAS.md" && git add "MEMÓRIAS.md"
EOF

# --- P-22: derivados de hidratação divergindo do HEAD sem a fonte mudar ----
_caso P-22 PEGA "drift de (333): .hidrata.md diferente do HEAD, fontes intactas" <<'EOF'
printf 'conteudo velho\n' > .hidrata.md
EOF

_caso P-22 PEGA "drift num índice rastreado gera AVISO (P-22 return 0, mas _acusacoes conta)" <<'EOF'
printf 'indice truncado\n' > INDICE_MEMORIAS.md
EOF

_caso P-22 PASSA "fonte mudou junto (regeneração legítima)" <<'EOF'
printf '\nlinha nova\n' >> "MEMÓRIAS.md" && printf 'regenerado\n' >> .hidrata.md
EOF

_caso P-22 PASSA "nada mudou" <<'EOF'
true
EOF

# --- P-23: porta de entrada sem as diretrizes comuns ------------------------
# Casos autocontidos: o clone parte do HEAD e só recebe scripts/.githooks/config,
# então cada caso escreve a própria lista e o próprio arquivo de porta.
_caso P-23 PEGA "porta sem modo conciso e sem economia de tokens" <<'EOF'
printf 'porta-teste.md|teste\n' > config/portas-de-entrada.txt && printf 'instruções quaisquer\n' > porta-teste.md
EOF

_caso P-23 PEGA "porta declarada cujo arquivo não existe" <<'EOF'
printf 'NAO_EXISTE.md|teste\n' > config/portas-de-entrada.txt
EOF

_caso P-23 PASSA "porta com modo conciso, economia de tokens e memória comum" <<'EOF'
printf 'porta-teste.md|teste\n' > config/portas-de-entrada.txt && printf 'modo conciso padrão; economia de tokens permanente; cache_conselho ler e anotar\n' > porta-teste.md
EOF

_caso P-23 PEGA "porta sem a memória comum do Conselho (849)" <<'EOF'
printf 'porta-teste.md|teste\n' > config/portas-de-entrada.txt && printf 'modo conciso padrão; economia de tokens permanente\n' > porta-teste.md
EOF

_caso P-23 PASSA "porta que importa o AGENTS.md" <<'EOF'
printf 'porta-teste.md|teste\n' > config/portas-de-entrada.txt && printf '# x\n@AGENTS.md\n' > porta-teste.md
EOF

# Contraprovas offline dos binds e da lista viva de serviços, sem tocar systemd.
if [[ -z "$FILTRO" || "$FILTRO" == P-4 || "$FILTRO" == P-9 || "$FILTRO" == L2 || "$FILTRO" == "__AGREGADOS__" ]]; then
  if python3 "$RAIZ/scripts/testar_cobertura_servicos.py"; then
    OK=$((OK + 1))
  else
    FALHOU=$((FALHOU + 1))
    falhas_detalhe+=("P-4/P-9: contraprovas offline de cobertura de serviços")
  fi
fi

# (24/10/2026) P-9: serviço parado avisa (menos oneshot); modelo maior que a GPU usando o que cabe não avisa.
if [[ -z "$FILTRO" || "$FILTRO" == P-9 || "$FILTRO" == L2 || "$FILTRO" == "__AGREGADOS__" ]]; then
  if bash "$RAIZ/scripts/testar_p9.sh" >/dev/null 2>&1; then
    OK=$((OK + 1))
  else
    FALHOU=$((FALHOU + 1))
    falhas_detalhe+=("P-9: contraprovas offline de serviço parado e de GPU (scripts/testar_p9.sh)")
  fi
fi

# (03/11/2026) P-16/P-17: SKIP de "não se aplica" do P-16 não entra na série do P-17; SKIP comum continua contando.
if [[ -z "$FILTRO" || "$FILTRO" == P-16 || "$FILTRO" == P-17 || "$FILTRO" == "__AGREGADOS__" ]]; then
  if bash "$RAIZ/scripts/testar_p17_isento.sh" >/dev/null 2>&1; then
    OK=$((OK + 1))
  else
    FALHOU=$((FALHOU + 1))
    falhas_detalhe+=("P-16/P-17: contraprovas do isento (scripts/testar_p17_isento.sh)")
  fi
fi

# (23/11/2026) P-10 em worktree vinculada (SKIP isento, nao conta no P-17) e P-27 (atalho instalado igual a fonte; so AVISO).
if [[ -z "$FILTRO" || "$FILTRO" == P-10 || "$FILTRO" == P-27 || "$FILTRO" == L2 || "$FILTRO" == "__AGREGADOS__" ]]; then
  if bash "$RAIZ/scripts/testar_p10_worktree.sh" >/dev/null 2>&1 && bash "$RAIZ/scripts/testar_p27_atalhos.sh" >/dev/null 2>&1; then
    OK=$((OK + 1))
  else
    FALHOU=$((FALHOU + 1))
    falhas_detalhe+=("P-10/P-27: contraprovas da worktree vinculada e dos atalhos (scripts/testar_p10_worktree.sh, scripts/testar_p27_atalhos.sh)")
  fi
fi

# Contraprovas estruturais do fluxo de escrita, classificação externa,
# resolução de DNS/egress e topologia Docker. Entram na suíte que o P-16
# dispara quando qualquer uma dessas provas ou seus controles muda.
if [[ -z "$FILTRO" || "$FILTRO" == "__AGREGADOS__" ]]; then
  if python3 -m unittest scripts.testar_capability scripts.testar_dados_externos scripts.testar_egress_proxy -v \
      && python3 "$RAIZ/scripts/testar_escriba_http.py" \
      && python3 "$RAIZ/scripts/testar_fork_librechat.py" \
      && node "$RAIZ/scripts/testar_escriba_cliente.mjs" \
      && python3 scripts/testar_net02_compose.py \
      && SETH_REPO="$RAIZ" python3 "$RAIZ/redesign/router/seth_gateway.py" --selftest; then
    OK=$((OK + 1))
  else
    FALHOU=$((FALHOU + 1))
    falhas_detalhe+=("security: contraprovas offline de escrita, dados externos, egress e compose")
  fi
fi

# (17/11/2026, D4 e D5) Resumos gravados ao fim do perímetro e do CI: campos, escrita atômica, rc que não muda e
# escrita impossível silenciosa. Os dois scripts são sourceáveis (não rodam o perímetro nem o CI); tudo vai para
# diretório temporário criado aqui.
if [[ -z "$FILTRO" || "$FILTRO" == "__AGREGADOS__" ]]; then
  _dir_resumos="$(mktemp -d -t resumos-teste.XXXXXX)"
  if (
      export AGATA_PERIMETRO_DIR="$_dir_resumos/perimetro"
      source "$RAIZ/scripts/perimetro.sh"
      PERIMETRO_REGISTRO=("P-1|OK" "P-2|SKIP" "P-25-SELOS|FALHA")
      CONT_OK=1; CONT_SKIP=1; CONT_PARCIAL=0; CONT_FALHA=1
      saida="$(_perimetro_gravar_ultimo 1)"; rc=$?
      [ -z "$saida" ] && [ "$rc" -eq 0 ] || exit 3
      python3 -I -c 'import json,sys,datetime
d=json.load(open(sys.argv[1],encoding="utf-8"))
assert set(d)=={"gerado_em","head","resultado_geral","contagens","controles"}, sorted(d)
assert d["resultado_geral"]=="FALHA", d["resultado_geral"]
assert d["contagens"]=={"ok":1,"skip":1,"parcial":0,"falha":1}, d["contagens"]
assert d["controles"]==[{"id":"P-1","veredito":"OK"},{"id":"P-2","veredito":"SKIP"},{"id":"P-25-SELOS","veredito":"FALHA"}], d["controles"]
assert datetime.datetime.fromisoformat(d["gerado_em"]).tzinfo is not None
assert isinstance(d["head"], str) and d["head"]' "$AGATA_PERIMETRO_DIR/ultimo.json" || exit 4
      [ -z "$(find "$AGATA_PERIMETRO_DIR" -name ".ultimo.*.tmp")" ] || exit 5
      : > "$_dir_resumos/arquivo"
      AGATA_PERIMETRO_DIR="$_dir_resumos/arquivo/sub" _perimetro_gravar_ultimo 0 > "$_dir_resumos/falha.txt" 2>&1; rc2=$?
      [ "$rc2" -eq 0 ] && [ ! -s "$_dir_resumos/falha.txt" ] || exit 6
    ) && (
      export AGATA_CI_DIR="$_dir_resumos/ci"
      source "$RAIZ/scripts/ci_sdd_local.sh"
      CI_PASSOS=("testes SDD (pytest)|1" "suite \"adversarial\" \\ barra|0")
      FALHAS=1
      _ci_gravar_ultimo "CI LOCAL: 1 passo(s) falharam" || exit 7
      python3 -I -c 'import json,sys
d=json.load(open(sys.argv[1],encoding="utf-8"))
assert set(d)=={"gerado_em","head","ok","falha","linha_final","passos"}, sorted(d)
assert (d["ok"], d["falha"], d["linha_final"]) == (1, 1, "CI LOCAL: 1 passo(s) falharam"), d
assert d["passos"]==[{"nome":"testes SDD (pytest)","ok":True},{"nome":"suite \"adversarial\" \\ barra","ok":False}], d["passos"]' "$AGATA_CI_DIR/ultimo.json" || exit 8
      : > "$_dir_resumos/arq-ci"
      AGATA_CI_DIR="$_dir_resumos/arq-ci/sub" _ci_gravar_ultimo "x" > "$_dir_resumos/falha-ci.txt" 2>&1; rc3=$?
      [ "$rc3" -eq 0 ] && [ ! -s "$_dir_resumos/falha-ci.txt" ] || exit 9
    ); then
    OK=$((OK + 1))
  else
    FALHOU=$((FALHOU + 1))
    falhas_detalhe+=("resumos gravados (D4/D5): ultimo.json do perímetro e do CI (campos, rc e escrita falha)")
  fi
fi

# --------------------------------------------------------------- veredito --
echo
if [ "${AGATA_TESTE_PERIMETRO_WORKER:-0}" = 1 ]; then
  printf '__AGATA_RESULT__ %s %s\n' "$OK" "$FALHOU"
  [ "$FALHOU" -eq 0 ] && exit 0 || exit 1
fi
if [ "$FALHOU" -eq 0 ]; then
  echo "$(_cor '0;32' "SUITE OK") -- $OK caso(s), 0 falha(s)${PULADO:+, $PULADO fora do filtro}"
  exit 0
fi
echo "$(_cor '1;31' "SUITE FALHOU") -- $OK ok, $FALHOU falha(s)"
printf '  - %s\n' "${falhas_detalhe[@]}"
echo
echo "Uma FALHA aqui significa uma de duas coisas, e as duas sao serias:"
echo "  'esperava PEGA'  -> um controle parou de proteger o que protegia (furo)."
echo "  'esperava PASSA' -> um controle passou a acusar o que e' legitimo"
echo "                      (falso positivo -- o operador desliga, e ai nao protege mais nada)."
exit 1
