---
name: agata-bughunter
description: Auditoria defensiva de segurança do código do Agata e dos consoles de hardware. Checklists de vulnerabilidade (XSS, SSRF, command injection, race condition, path traversal, CORS, session, API misconfig) adaptados ao stack Python HTTP + HTML/JS + sysfs + systemd. Use antes de propor código que toque em endpoints, entrada de usuário, escrita em sysfs ou subprocess. Derivado do Claude-BugHunter (MIT/CC BY 4.0, Sachin Sharma / ElementalSoul).
---

# Agata BugHunter — auditoria defensiva

Skill de segurança defensiva para todo modelo que trabalhe no Agata. Derivada do Claude-BugHunter (github.com/elementalsouls/Claude-BugHunter, MIT para código, CC BY 4.0 para conteúdo, Sachin Sharma / ElementalSoul). Adaptada ao stack do Agata: servidor Python HTTP local (`http.server`), frontend HTML/JS vanilla, escrita em sysfs/hwmon, `subprocess.run`, systemd user units.

**Escopo:** auditoria do próprio código do sistema — defensivo, não ofensivo. Não se usa para atacar terceiros.

## Quando usar

- Antes de propor código que toque em endpoints POST, entrada de usuário, escrita em sysfs ou subprocess
- Na revisão de diff (agata-revisor) quando o diff toca em handler HTTP, frontend JS, ou integração de hardware
- Quando o agata-dev implementa componente novo que expõe API ou recebe dados

## 1. Command Injection e subprocess

**Stack do Agata:** `subprocess.run` com comandos para `systemctl`, `nvidia-smi`, `powerprofilesctl`, `tee`, `predator-rgb`, `pkexec`.

### Checklist

- [ ] Todo argumento de subprocess vem de constante ou de set/dict de valores permitidos (allowlist), nunca de entrada do usuário
- [ ] Nenhum `shell=True` com variável interpolada
- [ ] `subprocess.run` sempre com `timeout=` explícito
- [ ] Payload JSON do POST é validado por tipo e por set de valores antes de chegar ao subprocess
- [ ] Nenhum `os.system()` nem `os.popen()`

### Padrão seguro (Agata)

```python
# BOM: allowlist de ações
if action not in {"start", "stop"}:
    return error
subprocess.run(["systemctl", "--user", action, UNIT_NAME], capture_output=True, timeout=15)

# RUIM: interpolação de string
subprocess.run(f"systemctl --user {action} {unit}", shell=True)  # injection via action ou unit
```

### Armadilhas medidas

- `pgrep -f` casa o próprio comando que o invoca — MEMÓRIA (pgrep-f-casa-o-proprio-comando)
- `pkexec` abre prompt interativo; em contexto de serviço, trava o processo

## 2. XSS (Cross-Site Scripting)

**Stack do Agata:** frontend JS vanilla, `innerHTML` proibido pela CSP do painel (`agata-painel`), mas usado no Predator Console.

### Checklist

- [ ] Dados vindos de `/api/status` ou qualquer endpoint são inseridos no DOM via `textContent`, nunca `innerHTML`
- [ ] Se `innerHTML` é necessário (Markdown, por exemplo), o conteúdo é sanitizado antes (DOMPurify ou equivalente)
- [ ] Nomes de arquivo, nomes de processo, e outros dados de sistema mostrados na UI são escapados
- [ ] CSP impede `script-src 'unsafe-inline'`
- [ ] Atributos `href` e `src` nunca recebem dado dinâmico sem validação de protocolo (só `http:`, `https:`)

### Padrão seguro

```javascript
// BOM: textContent
$("cpu-name").textContent = data.cpu.name;

// RUIM: innerHTML com dado de API
$("gpu-info").innerHTML = data.gpu.name; // nome da GPU vindo de nvidia-smi pode conter HTML
```

## 3. SSRF (Server-Side Request Forgery)

**Stack do Agata:** o servidor não faz requisições a URLs fornecidas pelo usuário. Risco aparece em: busca semântica com URL, relay de provedores, LibreChat.

### Checklist

- [ ] Nenhum endpoint aceita URL do usuário para fazer fetch/request no servidor
- [ ] Se URL for necessária, validar contra allowlist de hosts (não regex de blacklist)
- [ ] `urllib.request.urlopen` / `requests.get` nunca recebem URL de payload POST
- [ ] Respostas de API não incluem conteúdo fetch de URL externa no corpo

## 4. Path Traversal / LFI

**Stack do Agata:** leitura de sysfs, leitura de vault Obsidian, arquivos de configuração.

### Checklist

- [ ] Caminhos de arquivo nunca são construídos por concatenação com entrada do usuário
- [ ] Se caminho é parametrizado (ex: `/api/vault/item?caminho=`), validar com `Path.resolve()` e confirmar que está dentro do diretório permitido
- [ ] Sem `..` no caminho aceito; `Path.resolve()` antes de comparar
- [ ] Nenhum `open()` com caminho vindo de POST/GET sem validação de prefixo

### Padrão seguro

```python
# BOM: resolve e confere prefixo
requested = (BASE_DIR / user_path).resolve()
if not requested.is_relative_to(BASE_DIR):
    return error("caminho fora do escopo")

# RUIM: concatenação direta
path = f"/memoria/obsidian/{user_input}"  # ../../../etc/passwd
```

## 5. Race Condition

**Stack do Agata:** trocas de perfil, escrita em sysfs, fan-curve.py, app-sync.

### Checklist

- [ ] Escritas em sysfs protegidas por lock (`threading.Lock`) — `PROFILE_WRITE_LOCK`, `FAN_WRITE_LOCK`
- [ ] Readback depois de escrita confirma o valor esperado
- [ ] Operações de snapshot (salvar + ler + comparar) são atômicas dentro do lock
- [ ] Nenhuma operação TOCTOU: não verificar permissão/estado e depois agir sem re-verificar

### Armadilhas medidas

- Firmware EC demora a estabilizar após troca de perfil — readback com retry (5×0.5s)
- `powerprofilesctl` retorna exit 0 sem aplicar quando sysfs está em perfil que ele não conhece

## 6. API Misconfiguration

**Stack do Agata:** servidor HTTP com allowlist de endpoints POST, verificação de Origin/Host, verificação de peer UID.

### Checklist

- [ ] Todo endpoint POST está na allowlist explícita (linha ~3061 do app.py)
- [ ] Origin e Host verificados contra `http://127.0.0.1:<porta>`
- [ ] `peer_uid()` confirma que o cliente é o mesmo usuário do servidor
- [ ] Payload size limitado (256 bytes padrão)
- [ ] Content-Type verificado como `application/json`
- [ ] Nenhum endpoint aceita payload sem validação de schema (tipo + valores permitidos)
- [ ] Respostas de erro não vazam stack traces nem caminhos internos

### Padrão seguro

```python
# Validação de payload completa
profile = payload.get("profile")
if not isinstance(profile, str) or profile not in PROFILE_MAP:
    return error("unsupported profile")
```

## 7. CORS

**Stack do Agata:** bind em `127.0.0.1`, sem headers CORS explícitos.

### Checklist

- [ ] Nenhum `Access-Control-Allow-Origin: *` em endpoints com dados sensíveis
- [ ] Se CORS necessário, origin-allowlist com igualdade exata (não regex)
- [ ] Nenhum `Access-Control-Allow-Credentials: true` com origin refletido

## 8. Session e autenticação

**Stack do Agata:** sem sessão HTTP tradicional; autenticação por peer UID do socket Unix.

### Checklist

- [ ] `peer_uid()` via `SO_PEERCRED` é a única autenticação — sem cookies, sem tokens
- [ ] Se futuro: tokens devem ter expiração, ser gerados com `secrets.token_urlsafe`, e invalidados no logout
- [ ] Nenhum dado sensível em query string da URL

## 9. Escrita em sysfs / hardware

**Stack do Agata:** `_write_sysfs()`, `tee`, escrita direta em `/sys/`.

### Checklist

- [ ] Valor escrito vem de constante ou de set de valores permitidos
- [ ] Readback obrigatório após escrita
- [ ] Fallback para `writes_blocked` quando readback falha
- [ ] Transição por auto intermediário (pwm_enable=2) entre manual e max
- [ ] Permissões de arquivo conferidas (`os.access(path, os.W_OK)`) antes de tentar escrever
- [ ] Nenhuma escrita em sysfs com valor vindo de payload sem validação

## 10. Checklist rápido para revisão de diff

Antes de aprovar qualquer diff que toque em handler HTTP ou integração de hardware:

1. **Entrada validada?** Tipo, tamanho, e valores permitidos
2. **Subprocess seguro?** Lista de args, sem shell=True, com timeout
3. **DOM seguro?** textContent, não innerHTML
4. **Caminho seguro?** resolve() + is_relative_to()
5. **Escrita protegida?** Lock + readback
6. **Endpoint na allowlist?** Novo endpoint adicionado ao set da linha ~3061
7. **Sem dados sensíveis expostos?** Sem stack trace, sem caminho absoluto em erro

## Integração com agata-dev

O agente `agata-dev` lê esta skill automaticamente quando implementa componente que toque em:
- Endpoints HTTP (POST handlers)
- Entrada de usuário (payload JSON, query string)
- Subprocess (`subprocess.run`, `os.system`, `command()`)
- Escrita em sysfs/hwmon
- Inserção de dados no DOM

O agata-revisor confere os itens do checklist rápido (seção 10) em toda revisão de diff.

## 11. Caça a defeitos — exceptional conditions

Enviar ao endpoint o que o código não espera, **uma variável de cada vez**:

| Técnica | Exemplo | O que revela |
|---|---|---|
| Tipo errado | `{"profile": 123}` em vez de string | Stack trace, caminho interno, versão de lib |
| JSON malformado | `{"profile":` (truncado) | Handler de erro genérico ou framework exposto |
| Tamanho extremo | String de 10 000 chars em campo que espera 20 | Timeout, OOM, erro de banco |
| Null byte | `"profile": "balanced\x00admin"` | Truncamento que burla validação |
| Campo extra | `{"profile":"balanced","admin":true}` | Mass assignment se o backend faz `**payload` |

### Checklist para o Predator Console

- [ ] Todo campo de payload é verificado por `isinstance()` + set de valores
- [ ] `Content-Length` validado antes de ler (já feito: linha ~3064)
- [ ] Payload > 256 bytes rejeitado (já feito: linha ~3071)
- [ ] Nenhum stack trace retornado ao cliente — só `{"error": "mensagem limpa"}`
- [ ] `json.loads` dentro de try/except que retorna 400, não 500

## 12. Caça a defeitos — race conditions no hardware

O Predator Console é especialmente suscetível a races porque fala com hardware via sysfs (não transacional):

### Cenários medidos

| Race | Causa | Correção aplicada |
|---|---|---|
| Troca rápida de perfil (quiet→balanced <0.5s) | EC não estabiliza; readback retorna perfil anterior | Retry 5×0.5s no readback |
| powerprofilesctl retorna 0 sem aplicar | PPD não conhece perfis do facer (quiet, balanced-performance) | Escrita direta no sysfs |
| Curva + troca manual de ventoinha | Curva e painel escrevem PWM ao mesmo tempo | `FAN_WRITE_LOCK` |
| Dois clientes POST simultâneos | `ThreadingHTTPServer` processa em paralelo | Locks por recurso |

### Checklist de race para novo endpoint

- [ ] Escrita em sysfs dentro de lock nomeado (`*_WRITE_LOCK`)
- [ ] Readback com retry após escrita (firmware demora)
- [ ] Snapshot salvo e relido dentro do mesmo lock
- [ ] Se falhar, `writes_blocked` ativado antes de retornar
- [ ] Teste: dois requests simultâneos com `curl` em paralelo (`&` + `wait`)

## 13. Caça a defeitos — regressão após atualização

Quando o sistema atualiza (kernel, driver, pacote):

### Checklist pós-update

- [ ] Módulo kernel (`facer.ko`) compatível com kernel rodando (`modinfo vermagic` == `uname -r`)
- [ ] Permissões de sysfs reaplicadas (facer recria os arquivos como root:root)
- [ ] Serviço de fan-curve ativo e com marker file presente
- [ ] Todos os perfis respondem (testar cada um pelo endpoint)
- [ ] `writes_blocked` não ativado (checar `safety-state.json`)
- [ ] PWM writable (`os.access(pwm1, os.W_OK)`)

### Comando de smoke test

```bash
for p in quiet balanced performance turbo balanced; do
  curl -s -X POST -H "Content-Type: application/json" \
    -H "Origin: http://127.0.0.1:20616" -H "Host: 127.0.0.1:20616" \
    -d "{\"profile\":\"$p\"}" http://127.0.0.1:20616/api/profile/apply \
    | python3 -c "import sys,json; d=json.load(sys.stdin); print('$p:', d.get('ok') or d.get('error'))"
  sleep 1
done
```

## 14. Validação de achados (triage)

Antes de reportar um defeito, passe pelo portão de 3 perguntas:

1. **Reproduzível?** O defeito acontece de novo com os mesmos passos? Se não → não reportar.
2. **Impacto real?** O que acontece ao usuário? (ventoinhas param, perfil não troca, dados errados na tela, travamento)
3. **Correção verificável?** Depois do fix, o teste que falhava passa?

Se as 3 forem sim, o defeito é válido. Registrar com: **passos**, **esperado vs. obtido**, **causa raiz**, **correção**.

## Origem e licença

Derivado do Claude-BugHunter v1.0 (github.com/elementalsouls/Claude-BugHunter).
Código original: MIT License, Copyright (c) 2026 Sachin Sharma.
Conteúdo original: Creative Commons Attribution 4.0 International (CC BY 4.0).
Adaptação para o Agata: mesma licença do repositório Agata.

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
