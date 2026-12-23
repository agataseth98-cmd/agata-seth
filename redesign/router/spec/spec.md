# Spec — Turno mecânico (contador de turno)

Spec mínima do turno dentro de `redesign/router/`. Origem: entrevista P1 do Humano em 12/11/2026, 09:15 (cache do Conselho, entrada (514)). Quatro decisões: (1) turno é a resposta do modelo que devolve o controle ao Humano; chamadas de ferramenta e subagentes dentro dela não contam; (2) contador mecânico na Máquina, por sessão, avançado por um gancho a cada mensagem do Humano, que entrega a linha pronta; o modelo só copia; (3) subagente herda o turno do pai, com `t=<n>.sub`; (4) divergência entre cabeçalho e contador é acusada pela auditoria e não bloqueia.

O código do contador fica em `scripts/turno.py` e os testes em `scripts/testar_turno.py`, por pedido da tarefa. Esta spec os cobre.

## Jornadas críticas

1. O Humano manda uma mensagem no Claude Code. O gancho avança o contador e a resposta abre com a linha que ele injetou: `agata · <modelo> · t=<n> (contador mecânico) · <hora>`.
2. Um subagente roda dentro do turno e escreve `t=<n>.sub`, sem avançar o contador.
3. A auditoria confere o `t=` do cabeçalho com o contador da sessão e acusa a divergência, sem bloquear.

## Contrato

- `scripts/turno.py proximo --sessao ID` avança o contador da sessão em 1, começando em 1, e imprime a linha pronta. `atual` e `sub` não avançam. `sub` imprime `t=<n>.sub`.
- O estado fica em `~/.cache/agata/turnos/<ID>.json` (ou em `$AGATA_TURNOS_DIR`), modo 0600, sob trava `flock` e com escrita atômica. O ID aceita letras, números, `.`, `_` e `-`, até 128 caracteres, começando por letra ou número.
- Arquivo corrompido: `proximo` recomeça em 1 com a marca `contador reiniciado`. `atual` e `sub` recusam com saída 1. Nada disso quebra o gancho.
- `scripts/turno.py hook` lê o JSON do gancho UserPromptSubmit: `session_id` do stdin (ou `CLAUDE_SESSION_ID`, como último recurso); modelo de `model` ou, na falta, do último `message.model` do `transcript_path`, ignorando `<synthetic>`. Devolve `additionalContext` com `Cabeçalho deste turno: …`. Na 1ª resposta da sessão, pede o bloco de prontidão e não injeta linha `t=`. Sem sessão, com entrada inválida ou com erro, sai 0 e não imprime nada.
- Notificação não é o Humano (12/11/2026): se o `prompt` do gancho começa com `[SYSTEM NOTIFICATION`, `<task-notification>`, `Another Claude session sent a message`, `Stop hook feedback` ou `Goal check-in`, o t não avança. O gancho injeta a linha do turno atual com o rótulo `contador mecânico; notificação do sistema, sem avanço`. Sem `prompt` no payload, conta como antes.
- `redesign/router/auditoria_turno.py --verificar --sessao ID` compara o `t=` do cabeçalho com o contador da sessão. Divergência sai como `aviso (não bloqueia)`. O código de saída não muda por causa do aviso.
- O gateway da Seth (`redesign/router/seth_gateway.py`) já calcula `t=<n> (contador mecânico)` pela contagem de turnos da conversa, com o mesmo rótulo. Nada muda nele nesta proposta.
- Hora: formato regional com fuso e selo, `DD/MM/AAAA HH:MM -03 (relógio da Máquina)` (`PROTOCOLOS.md`, "Regra 1.1").

## Critérios de aceite

- [ ] proximo começa em 1 numa sessão nova e soma 1 a cada chamada
- [ ] sub não avança o contador e imprime t=<n>.sub; atual também não avança
- [ ] sessões diferentes têm contadores independentes
- [ ] id de sessão fora do formato é recusado e nada é gravado fora do diretório
- [ ] hora regional com fuso -03 e selo de origem
- [ ] chamadas em threads na mesma sessão não repetem nem pulam número
- [ ] chamadas em processos na mesma sessão não repetem nem pulam número
- [ ] arquivo corrompido recomeça em 1 com a marca contador reiniciado
- [ ] arquivo que não é arquivo não quebra o gancho
- [ ] atual sem turno sai 1 e id inválido sai 2
- [ ] o selftest do turno.py passa
- [ ] o gancho injeta Cabeçalho deste turno com a linha pronta a partir do 2º turno
- [ ] o gancho usa o session_id do stdin antes do CLAUDE_SESSION_ID
- [ ] entrada inválida ou sem sessão: o gancho sai 0, sem saída e sem escrever
- [ ] na 1ª resposta da sessão o gancho pede o bloco de prontidão, sem linha t=
- [ ] o modelo medido no transcrito entra no cabeçalho
- [ ] <synthetic> não entra no cabeçalho: vira modelo não verificado
- [ ] o modelo do payload tem prioridade sobre o transcrito
- [ ] a linha do gancho passa no verificador de cabeçalho
- [ ] notificação (prompt que começa com marca de aviso) não avança o t e injeta a linha atual
- [ ] mensagem do Humano que cita a marca no meio segue contando
- [ ] payload sem prompt conta como antes
- [ ] a auditoria acusa t= divergente do contador como aviso, sem mudar o código de saída
- [ ] a auditoria compara t=<n>.sub pelo número
- [ ] sem --sessao, sem contador ou sem t= no cabeçalho, a auditoria não acusa
- [ ] o gateway da Seth usa o mesmo rótulo (contador mecânico)
- [ ] REGRAS, PROTOCOLOS e AGENTS apontam o contador mecânico e o t=<n>.sub
- [ ] .claude/settings.json registra o gancho UserPromptSubmit e preserva o SessionStart

## Não registrar pedido (19/11/2026, decisão A do Humano)

- [ ] sem X-Agata-Nao-Registrar o gateway registra o pedido como antes
- [ ] com X-Agata-Nao-Registrar: 1 nada é gravado e o gateway devolve X-Agata-Registro: nao
- [ ] outro valor de X-Agata-Nao-Registrar mantém o comportamento de hoje
- [ ] só loopback pode pedir para não registrar
- [ ] GET e POST seguinte na mesma conexão não herdam o não registrar
- [ ] o canal de voz contra o gateway real não grava e recebe a confirmação

O cabeçalho `X-Agata-Nao-Registrar: 1` (só de loopback, por pedido) faz o gateway pular `registro_pedidos` (SETH_REGISTRO_PEDIDOS) e confirmar com `X-Agata-Registro: nao`. Usado pelo canal de voz (`redesign/sentidos`).

## Ferramentas por confiança e bloqueio do turno (19/11/2026, decisão do Humano)

- [ ] toda ferramenta oferecida hoje tem rótulo de dado e de efeito, e escrita nunca é de dado público
- [ ] o nível de cada provedor bate com a ficha de rotas e segredo nunca cabe em nível nenhum
- [ ] a faixa pública recebe só ferramenta de dado público, com a chamada e o resultado pareados no histórico
- [ ] resultado de ferramenta acima do nível do provedor, ou com segredo, é recusado antes de voltar ao modelo
- [ ] escrita afirmada sem ferramenta de escrita bem-sucedida neste turno é bloqueada, sem alarme falso em texto comum
- [ ] saída de ferramenta simulada e cabeçalho duplicado ou de outro modelo são bloqueados
- [ ] o bloqueio devolve ao modelo uma vez; persistindo, entrega a resposta mínima honesta, em JSON e em stream
- [ ] a correção do turno anterior vai só ao contexto do modelo, nunca ao Humano
- [ ] GET e POST depois de POST na mesma conexão não herdam o filtro nem o bloqueio
- [ ] o resultado de ferramenta só é atribuído pelo tool_call_id da chamada do assistente; o campo name do cliente nunca é confiado e sem vínculo vale dado pessoal
- [ ] escrita só conta como bem-sucedida com resultado positivo explícito; erro, falha, negado, não foi possível ou ambíguo não contam
- [ ] resposta acima do teto de bytes ou que estoura o prazo não sai sem checagem: sai a resposta mínima honesta
- [ ] a faixa pública mantém as ferramentas de dado público também nas rotas de nuvem, e a ficha assinada decide o tipo

Segurança pelo dado e pelo efeito, não pelo lugar do modelo. `config/ferramentas-rotulos.json` (lido com cache por mtime) rotula cada ferramenta (`publico|pessoal|segredo` e `leitura|escrita`; desconhecida vale pessoal+escrita) e dá o nível por provedor (`local` e `pago_sem_treino` até pessoal, `gratuito` só público) e por faixa. O gateway só oferece a cada pedido as ferramentas cujo dado cabe no nível da rota (`SETH_FERRAMENTAS_CONFIANCA=0` desliga), e escrita segue pelo portão de aprovação do cliente. O bloqueio (`SETH_BLOQUEIO_TURNO=0` desliga) vale com ou sem `SETH_REFAZER`; a linha visível "Correção do turno anterior (pela Máquina)" só volta com `SETH_CORRECAO_VISIVEL=1`. Falha fechada (revisão do Codex, 19/11): o que não pôde ser conferido inteiro (acima de `SETH_REFAZER_BYTES`, prazo, upstream cortado) vira a resposta mínima; resposta que chama ferramenta passa. Os níveis por provedor e por faixa são proposta: o Humano confirma na assinatura. Não medido: efeito no uso real da Seth; o gateway filtra as ferramentas que o cliente manda e não injeta definições.

## Pacote mecânico (12/11/2026): pontos de entrada, fim de turno, negação do .env, subagentes

Origem: decisões do Humano de 12/11/2026 (cache do Conselho): o que o Agata desenvolve vale para todos os modelos do Conselho por mecanismo da Máquina, não por instrução; todo modelo age segundo o mesmo sistema e as mesmas decisões; subagente recebe só o pacote mínimo. Código em `scripts/conselho_mecanismos.py`, `scripts/auditoria_stop.py` e `config/cli/`; testes em `scripts/testar_mecanismos.py`.

Pontos de entrada, por modelo: Claude Code lê `CLAUDE.md`, que importa `@AGENTS.md`. Codex e OpenCode leem `AGENTS.md` pelo próprio nome. Gemini CLI lê `GEMINI.md`, que importa `@AGENTS.md`. Seth recebe AGENTS.md na hidratação do gateway. Ponteiro não é cópia: CLAUDE.md e GEMINI.md têm no máximo 500 bytes.

Contrato do fim de turno: `scripts/auditoria_stop.py` é o gancho de Stop (Claude Code), AfterAgent (Gemini) ou Stop (Codex). Lê o texto da última resposta, roda `auditoria_turno.py --verificar` e só avisa, por `systemMessage`. Não bloqueia: sai 0 sempre.

Critérios de aceite (pacote mecânico)

- [ ] o CLAUDE.md importa @AGENTS.md
- [ ] o GEMINI.md importa @AGENTS.md
- [ ] ponteiro quebrado faz o verificador de mecanismos falhar
- [ ] ponteiro convertido em cópia (acima de 500 bytes) faz o verificador falhar
- [ ] AGENTS.md acima de 32 KiB faz o verificador falhar, pelo limite do Codex
- [ ] AGENTS.override.md na raiz faz o verificador falhar
- [ ] o verificador sai 1 quando há FALHA
- [ ] no repositório o verificador não tem FALHA
- [ ] o verificador imprime uma linha por controle e um resumo por estado
- [ ] a hidratação do gateway inclui AGENTS.md lido em tempo de execução
- [ ] sem AGENTS.md o gateway avisa lacuna e não quebra
- [ ] o settings registra o gancho Stop com auditoria_stop.py
- [ ] o gancho Stop avisa por systemMessage e nunca bloqueia
- [ ] resposta sem achado sai calada com 0
- [ ] entrada sem texto ou inválida sai 0 sem saída
- [ ] o gancho Stop lê prompt_response do Gemini
- [ ] o gancho Stop confere o t= com o contador da sessão e só avisa
- [ ] o settings nega Read de ~/.config/agata/.env
- [ ] o exemplo do Codex nega o .env pela chave permissions do config.toml
- [ ] o exemplo do OpenCode nega *.env pela sintaxe V2 de permissions
- [ ] o gancho do Gemini bloqueia a leitura do .env com exit 2
- [ ] todo agente em .claude/agents tem model haiku e maxTurns
- [ ] os agentes só de leitura não têm Bash
- [ ] nenhum agente desliga o CLAUDE.md (omitClaudeMd)
- [ ] todos os agentes têm o mesmo texto de pacote mínimo
- [ ] a skill de equipe tem a regra de pacote mínimo
- [ ] PROMPT_CARREGAMENTO aponta o contador de turno

Não medido (neste pacote): o OpenCode tem evento de fim de turno com o texto da resposta (a doc pública consultada não confirma); o nome do campo do caminho em `tool_input` no Gemini; se o Codex expande `~` na chave de deny; se o Claude Code recarrega `.claude/settings.json` em sessão aberta; o custo em tokens do AGENTS.md na hidratação compacta da Seth (ordem de grandeza: 7,9 KB por turno, medido em bytes, não em tokens).

Pendência conhecida: `redesign/router/seth_gateway.py` mantém a constante `_DOUTRINA_FIXA` (cópia de regras). Remover a cópia é outra proposta; o verificador marca isso como disciplina.

## Desenho e alternativas

- Contador próprio em arquivo por sessão, em vez de contar mensagens no transcrito. O transcrito tem formato de cada CLI e pode ser compactado; o contador não depende disso.
- Gancho lê `session_id` do stdin, em vez de `$CLAUDE_SESSION_ID`. No binário do Claude Code local (2.1.322), `CLAUDE_SESSION_ID` aparece só como substituição de template de skill e comando; não há evidência de que o gancho o receba como variável. O nome `session_id` aparece entre os campos de entrada dos ganchos.
- Gateway não muda. Ele já conta os turnos da conversa com `auditoria_turno._turnos`, que agrupa por pedido do Humano. Contar `role=assistant` contaria também cada chamada de ferramenta, o que a decisão (1) exclui.
- Descartado: contar só no gateway da Seth e deixar Claude Code sem contador. Iria contra a decisão (2) de que o contador é da Máquina.

## Implementação e testes

- `scripts/turno.py`: contador, gancho e `--selftest`; biblioteca padrão apenas.
- `scripts/testar_turno.py`: unittest, 41 casos, com estado em diretório temporário. Roda com `python3 scripts/testar_turno.py` ou com pytest.
- `redesign/router/spec/acceptance.json`: cada critério aponta para um teste ou para o selftest.
- Verificação da auditoria: `redesign/router/auditoria_turno.py --selftest` ganha os casos de divergência.

## Migração e reversão

- Sem dados a migrar. Sessões anteriores à aplicação não têm contador; começam em 1 quando voltarem a receber mensagem.
- Reverter: tirar o bloco `UserPromptSubmit` de `.claude/settings.json`, restaurar as três linhas canônicas de `REGRAS.md`, `PROTOCOLOS.md` e `AGENTS.md`. `~/.cache/agata/turnos/` é cache, pode ser apagado.

## Riscos e dependências

- Não medido: se o Claude Code recarrega `.claude/settings.json` em sessões já abertas.
- Não medido: se o `UserPromptSubmit` dispara dentro de subagente. A spec assume que não, e que o orquestrador passa o `t` e o `<id>` no prompt do subagente.
- Não medido: se Codex, Gemini CLI e OpenCode leem `AGENTS.md` e seguem a instrução de chamar `proximo` no início de cada resposta. Sem gancho, o contador depende dessa disciplina do modelo.
- Não medido: conversa com turno só de ferramenta (sem texto) no gateway. `_turnos` ignora esse turno, e a contagem da Seth pode ficar uma unidade atrás.
- Não medido sob carga real: trava de 5 s entre processos. Os testes cobrem 30 processos e 8 threads.
- `redesign/router/` não está na lista de âncoras do `scripts/ci_sdd_local.sh`. Esta spec cobre só o turno; ancorar o roteador inteiro é outra proposta.

## Código

- `auditoria_turno.py` (verificação de divergência: `divergencia_turno` e `--verificar --sessao`)
- `test_seth_base.py` (testes da base do roteador, 17/11/2026: ferramenta escrita como texto vira tool_calls, cabeçalho sem duplicata, served_by no log e modo do roteador; sem rede)
- `test_verificar_refazer.py` (verificar e refazer, 18/11/2026: gateway real com upstream falso em HTTP local; teto de tentativas e de segundos, canário, chave SETH_REFAZER=0, legado intacto, stream, escalada de fila; sem rede)
- `skills_ledger.py` (desfechos das skills, L8, 18/11/2026: registrar, conferir e recalcular; só solução com taxa acima de 51% e n >= 10 usos conferidos é comprovada; as demais ficam como não comprovada, sem sumir)
- `test_skills_ledger.py` (testes do L8, 18/11/2026: memória do agente fora da pasta do cache, reinício simulado, cache por variável, segredo recusado, definições dos agentes; critérios AC1 a AC13 do L8; HOME temporário)
- `ferramentas_confianca.py` (rótulos de ferramenta e nível de confiança por provedor, 19/11/2026: lê `config/ferramentas-rotulos.json` com cache por mtime; filtra as ferramentas oferecidas e recusa resultado acima do nível ou com segredo; sem rede)
- `bloqueio_turno.py` (bloqueio no lugar de aviso, 19/11/2026: escrita afirmada sem ferramenta de escrita bem-sucedida, saída de ferramenta simulada, cabeçalho duplicado ou de outro modelo; nota de correção só ao contexto do modelo e resposta mínima honesta; sem rede)
- `test_ferramentas_confianca.py` (rótulos, níveis, filtros e faixa pública; gateway real com upstream falso, GET e POST na mesma conexão; sem rede)
- `test_bloqueio_turno.py` (checagens puras e gateway real: corrige na 2a, resposta mínima em JSON e stream, tool_call passa, chave de desligar, GET e POST na mesma conexão; sem rede)
- `uso_modelos.py` (uso por modelo e onde roda, 16/12/2026: uma linha de metadado por resposta final de `/v1/chat/completions` em ~/.local/share/agata/uso/AAAA-MM-DD.jsonl, 0600, retenção de 30 dias; onde roda por `/api/ps` do Ollama com cache de 5 s; sem texto do usuário; SETH_USO=0 desliga)
- `test_uso_modelos.py` (testes do uso, 16/12/2026: formato dos campos e fuso -03:00, status, entrada inválida sem texto, retenção, erro de escrita não derruba, gpu/cpu/nuvem/desconhecido com `/api/ps` simulado; sem rede)
- `disjuntor_local.py` (disjuntor da rota local por modelo, 16/12/2026: 3 estouros seguidos pulam o modelo por 600 s, uma prova meio-aberta, estado só em memória e journal de uma linha por abertura ou fechamento; SETH_DISJUNTOR_LOCAL=0 desliga)
- `test_disjuntor_local.py` (testes do disjuntor, 16/12/2026: abertura, zera, cooldown e prova, modelos independentes, env, entrada inválida, journal, thread-safety e escolha da rota local com disjuntor aberto; relógio falso, sem rede)
