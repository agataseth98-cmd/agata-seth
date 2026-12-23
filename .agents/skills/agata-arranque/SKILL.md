---
name: agata-arranque
description: >-
  Arranque universal do Agata para qualquer modelo (Claude Code, Codex, OpenCode ou outro). Use ao começar uma sessão
  neste repositório: cabeçalho da Regra 1, memória do Conselho, mapa do Humano, índice de skills, fluxo P-8 e problemas recorrentes.
---

# Arranque Agata

Esta skill é a mesma para todo modelo. O hook de início de sessão (SessionStart) a lê quando o Humano aplica o gerador (`scripts/ferramentas/instalar_hook_arranque.py --aplicar`). Sem o hook, leia-a à mão. Quem a instala é `scripts/ferramentas/sincronizar.py`, a partir de `config/ferramentas/`.

## 0. Chegada (antes de qualquer regra)
- Leia `BEM-VINDO.md` na raiz do projeto. É a apresentação do lugar — quem é o Agata, o que se espera de você, e onde encontrar o resto.
- Leia a seção **Componentes** do contexto de sessão. Cada componente (gateway, ollama, alexandria, vault, cache, voz) deve estar identificado e com estado claro. Se algum estiver parado ou ausente e for necessário para a tarefa, diga antes de começar — não descubra no meio do trabalho.

## 1. Cabeçalho (Regra 1, toda resposta)
- Abra a resposta com `agata · <modelo> · t=<n> (contador mecânico) · <hora + selo>`. A hora vem de `date`, medida agora, nunca copiada da resposta anterior.
- Subagente usa `t=<n>.sub`. O `t=` vem do contador: `python3 scripts/turno.py proximo --sessao <id> --modelo <modelo>`.
- Formato e voz: `PROTOCOLOS.md` (seção "Carregar e formatos").

## 2. Memória do Conselho
- Ao começar: `python3 redesign/router/cache_conselho.py ler --n 20`.
- Ao fechar trabalho relevante: `python3 redesign/router/cache_conselho.py anotar --autor "<modelo real>" --tipo fato "<texto>"`. Tipos: fato, decisao, pendencia, nota. Segredo é recusado.
- Antes de entregar afirmação verificável: `python3 redesign/router/auditoria_turno.py --verificar --cliente <nome>`.
- Fala: só a voz `pt_BR-agata-last`, pelo `scripts/agata_falar.py`. Nenhum modelo usa outra voz.

## 3. Mapa do Humano (obrigatório)
- Leia `.agents/skills/agata-mapear-humano/SKILL.md` ao começar. Decisão ou correção do Humano vai ao cache com a fonte.

## 4. Índice de skills
- Lista e escolha: `.agents/skills/INDICE.md`. Comece por `.agents/skills/agata-fluxo/SKILL.md`.

## 5. Fluxo P-8 em dez linhas
1. Trabalho em worktree `.claude/worktrees/<nome>`, a partir de `origin/main`. Nunca no checkout principal.
2. Medir o estado antes: `bash scripts/estado_para_eco.sh`.
3. Mudança em arquivo protegido: proposta com `.diff` e registro em `propostas/`. Código entra só dentro do `.diff`.
4. Antes de propor: `bash scripts/ci_sdd_local.sh`. Só siga com "CI LOCAL: TUDO OK".
5. Quem assina é o Humano, com `scripts/aprovar.sh`. O modelo não roda `aprovar.sh`.
6. Nada de `git push`, PR ou serviço externo sem aviso prévio e um "sim" para aquela ação.
7. Não use `rm`. Para tirar algo do caminho, use `mv`. Remover só com ordem do Humano, pelo nome.
8. Nada de sudo, de segredo nem de leitura de `.env`.
9. Afirmação com número leva o rótulo: medido, inferido ou não medido.
10. Detalhe e comandos: `.agents/skills/agata-aplicar-proposta/SKILL.md`.

## 6. Problemas recorrentes (de `agata-fluxo`, seção 1)
- Cabeçalho sem hora medida, ou com hora copiada.
- Narrar o processo ("vou verificar..."). O modo conciso é o padrão: resultado primeiro; processo só para constatar erro, em uma linha.
- Ação externa sem aviso: push, PR, Drive, Discord, Gmail ou reinício de serviço compartilhado.
- Mexer em pasta de outro modelo ou pessoa sem conferir o dono.
- Leitura declarada de forma vaga. Diga quais linhas leu.
- Citação inventada: não repita o literal. Troque por `[citação inventada, expurgada em DATA por ordem do Humano]`.
- Sudo, `aprovar.sh` ou segredo.
- Afirmar sem medir.

## 7. Ferramentas comuns
- Ver o que está instalado em cada CLI: `python3 scripts/ferramentas/listar.py`.
- Adicionar uma ferramenta: `python3 scripts/ferramentas/instalar.py <mcp|skill|agente> <nome> --params ...`. Pede "sim" do Humano.
- Não edite à mão `~/.claude/settings.json`, `~/.codex/hooks.json` nem os arquivos nativos das CLIs.

Regras completas: `AGENTS.md`.

## Missão vigente (Humano, 09/12/2026)

Compreender o que veio antes. Cada arquivo, cada diff, cada decisão foi escrito por alguém com razões. Antes de tocar, compreenda. O nome das coisas é ferramenta de iluminação. Mudar de ideia frente à incerteza é força. Memórias enxutas e proporcionais à fonte, escritas para que qualquer modelo entenda o sistema de maneira tranquila e humana. Ao abrir, identifique e pacifique todos os componentes de forma ativa e conclusiva.


## Atualização contínua (mecanismo, 09/12/2026)

Esta skill se atualiza pelo uso. Quando algo funcionar ou falhar dentro do seu escopo:
1. **Registre** com o mecanismo: `python3 scripts/agata_aprender.py --skill NOME --autor MODELO "texto"` (ou tool `agata_aprender` no MCP). Escreve no arquivo e anota no cache.
2. **Refine 3X**: lógica, borda, concorrência — o refinamento é parte da correção.
3. **Anote** no cache do Conselho o resultado (`cache_conselho.py anotar`).
4. **Busque antes de inventar**: Alexandria (`acervo.py consultar`) e cache já têm a maioria das respostas.
5. **Peça melhoria**: ao encontrar lacuna, diga — "melhoria encontrada:" seguido do que falta. Não espere.

### Aprendizados

**Consciência mecânica no SessionStart (Claude Opus 4.6, 09/12/2026).** Consciência mecânica no SessionStart. O modelo não precisa chamar agata_consciencia — identidade, doutrina, missão e componentes chegam servidos no contexto de sessão.

**P-10 compara vault do disco com HEAD usando AGATA_MISSOES_MD_FILE (Claude Opus 4.6, 09/12/2026).** P-10 compara vault do disco com HEAD usando AGATA_MISSOES_MD_FILE. Regenerar sem essa variável gera vault diferente e P-10 falha. Sempre regenerar com as mesmas variáveis que o P-10 usa.
