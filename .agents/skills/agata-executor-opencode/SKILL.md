---
name: agata-executor-opencode
description: Harness do executor OpenCode no Agata: laco pacote -> editar -> testar -> relatar, escolha de modelo por capacidade e limites do isolamento. Use ao rodar como OpenCode (agata-dev, agata-code) ou ao delegar a ele.
---

# Executor OpenCode no Agata

Mesmo fluxo do Claude Code, para qualquer modelo que rode no OpenCode. Diretrizes gerais: `AGENTS.md` (carrega sozinho).

## O laco
1. Leia o pacote da tarefa (`scripts/pacote_tarefa.py` o monta: objetivo, arquivos de ESCRITA, de so LEITURA, teste).
2. Edite SO os arquivos de escrita. Precisa de outro: pare e diga qual.
3. Rode o teste do pacote e cole a saida real (ultimas linhas).
4. Relate: resultado, arquivos alterados, saida do teste, o que nao mediu.

## Regras
- Nunca edite teste para passar; corrija o codigo. So se o teste estiver errado, e diga por que.
- Menor mudanca que resolve; sem recurso que ninguem pediu.
- Nao afirme o que nao mediu: escreva "nao medido".
- Cabecalho da Regra 1 em toda resposta: `python3 scripts/turno.py proximo --sessao <id> --modelo opencode` e copie a linha.
- Ao comecar: `python3 redesign/router/cache_conselho.py ler --n 20`. Ao fechar: `... anotar --autor opencode --tipo nota "<licao>"` (sem segredo).
- Nao commite, nao aplique, nao rode `scripts/aprovar.sh`, nao chame provedor real nos testes.

## Escolha do modelo por capacidade
- Leia `config/opencode/capacidade-modelos.json`: `codigo`, `revisao`, `exploracao`, `ci`. Use o `modelo` da capacidade da tarefa.
- Enquanto `medido` for false, e palpite; `python3 scripts/bench_opencode.py --modelo <m>` mede (gravar so a pedido do Humano).
- NUNCA use `seth-*` para programar: o gateway o troca pelo qwen3-30b local e injeta ~8 mil tokens de hidratacao. Serve para conversa.
- Provedor `agata-nuvem` (gateway, rota publica) NAO executa ferramentas, so texto: medido em 16/12/2026, o gemini disse que nao tinha ferramentas e o laguna respondeu "feito" sem criar o arquivo. Quem edita arquivo usa `agata-local/...`. Confira sempre que o arquivo existe: resposta "feito" nao prova.
- Modelo de nuvem explicito so passa pelo gateway com `X-Agata-Data-Classification: public` (ja no `.opencode/opencode.jsonc`).
- Os agentes `.opencode/agent/agata-*.md` vem de `.claude/agents/` por `python3 scripts/gerar_opencode_agentes.py` (nao edite a mao; `--conferir` acusa desvio).

## Revisao
Mudanca de codigo, segurança ou mais de um arquivo: peca revisao ao agente `agata-revisor` (modelo de `revisao`), outro modelo que nao escreveu o diff. Voce nao revisa o proprio trabalho.

## Limite do isolamento (`scripts/opencode_agata.sh <worktree> <pacote> [segundos]`)
- So escreve na worktree dada (em `.claude/worktrees/`), no estado do proprio OpenCode, no contador de turno e no cache do Conselho.
- `~/.config/agata` (.env), `~/.ssh`, `~/.gnupg` inacessiveis; resto do HOME so leitura; sem sudo; /tmp privado; tempo e memoria limitados.
- `OPENCODE_AGENTE` e `OPENCODE_MODELO` escolhem agente e modelo. O isolamento nao filtra a rede: o limite de dados e a classificacao `public` do gateway.

### Aprendizados

**16/12/2026, medido: opencode run --agent X so aceita agente primary; agente com mode subagent cai no agente padrao 'build' com aviso (o benchmark e o meu teste de ferramenta usaram o padrao sem eu notar) (claude-sonnet-5-5, 16/12/2026).** 16/12/2026, medido: opencode run --agent X so aceita agente primary; agente com mode subagent cai no agente padrao 'build' com aviso (o benchmark e o meu teste de ferramenta usaram o padrao sem eu notar). Os agentes gerados de .claude/agents agora saem com mode: all (serve a run e a subagente). Primeiro benchmark: qwen3-30b local na mutacao mais simples (conflito_tarefas) falhou em 141,8 s, ainda no agente padrao; repetir com agata-dev antes de concluir.

**16/12/2026, medido: OpenCode + qwen3-30b local (agente agata-dev primary) em tarefa fechada minima (uma mutacao in -> not in): 15 min de leitura repetida, nenhuma edicao; parado (claude-sonnet-5-5, 16/12/2026).** 16/12/2026, medido: OpenCode + qwen3-30b local (agente agata-dev primary) em tarefa fechada minima (uma mutacao in -> not in): 15 min de leitura repetida, nenhuma edicao; parado. Nao programa como o Claude com esse modelo. Opcoes registradas em C14 (qwen3.5-9b; modelo de nuvem com ferramentas por chave direta, so com decisao do Humano; dar o diff do teste que falha ao modelo). Nao use o OpenCode local como executor de codigo ate passar no bench.

**16/12/2026, medido (4 alvos, 1 mutacao de uma linha cada, 1 rodada): OpenCode + qwen3 (claude-sonnet-5-5, 16/12/2026).** 16/12/2026, medido (4 alvos, 1 mutacao de uma linha cada, 1 rodada): OpenCode + qwen3.5-9b local + agente agata-dev consertou as 4 (84, 76, 114 e 592 s) sem editar teste; o qwen3-30b falhou na mais simples (laco). O modelo MENOR foi melhor executor: nao presuma que maior e melhor para ferramentas. Limite: bugs de uma linha, amostra pequena; nao prova equivalencia com o Claude. C14b.

**16/12/2026, medido (12 execucoes: 4 alvos x 3 rodadas, mutacao diferente por rodada): OpenCode + qwen3 (claude-sonnet-5-5, 16/12/2026).** 16/12/2026, medido (12 execucoes: 4 alvos x 3 rodadas, mutacao diferente por rodada): OpenCode + qwen3.5-9b local + agente agata-dev = 10 de 12 corretos (83%), tempos de 70 a 206 s, sem editar teste (hash). Falhou em conflito_tarefas e carteiro na rodada 3. Escopo medido: bug de uma linha em UM arquivo; NAO cobre 2 a 3 arquivos. Uso recomendado: tarefa fechada de 1 arquivo, com teste de aceite e revisao do coordenador; nao e substituto do Claude. C14c.

**16/12/2026, por ordem escrita do Humano no chat ('grave o executor com escopo'): config/opencode/capacidade-modelos (claude-sonnet-5-5, 16/12/2026).** 16/12/2026, por ordem escrita do Humano no chat ('grave o executor com escopo'): config/opencode/capacidade-modelos.json, capacidade 'codigo' agora = agata-local/qwen3.5-9b-64k:latest, medido, 10 de 12 (C14c). ESCOPO: bug de uma linha em UM arquivo, com teste de aceite pronto e revisao do coordenador; NAO vale para 2 ou mais arquivos nem tarefa aberta. revisao, exploracao e ci seguem no qwen3-30b, sem medida. Reverter: git revert do commit. Parecer do Conselho (A=2, B=1) coincidiu.

**16/12/2026, medido com bench_opencode (claude-sonnet-5-5, 16/12/2026).** 16/12/2026, medido com bench_opencode.py --par (defeito de uma linha em DOIS arquivos que compartilham o teste): qwen3.5-9b local + agata-dev = 3 de 3 (85 a 145 s). LIMITE: um par, defeitos independentes, 3 rodadas. O escopo gravado no mapa continua 1 arquivo; ampliar para 2 e decisao do Humano. C14d.
