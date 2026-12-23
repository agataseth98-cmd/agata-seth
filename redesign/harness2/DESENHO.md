# Harness² como camada por cima do Agata (desenho; 17/12/2026)

**Estado:** DESENHO. Nada foi baixado, instalado ou executado. Nenhum gasto de API.

## Fonte (lida hoje, não só relatada)
- Repositório `github.com/google-research/harness2`, licença **Apache-2.0** (README, selo de licença). Artigo: arXiv **2610.14224**, "Harness^2: Recursive Agent Harnessing for an Open World" (página existe; li o resumo, não o artigo inteiro).
- O que o README diz: *harness* é o sistema ao redor do modelo (prompts, ferramentas, memória, skills, orquestração); *harnessing* é otimizá-lo. Dois níveis de recursão com pesos fixos: **task-level Propose–Probe–Compose** (propor edições no harness, sondar o efeito na mesma tarefa, compor um harness refinado por contraste de execuções, sem ground-truth) e **harnessing-level** (um *improvement harness* persistente guarda os harnesses adotados e as lições com evidência). Ganhos que **eles** relatam: até +11,5 no WorkBuddy-Bench, +4,5 no JobBench, +11,8 pp no LAB. Executores: OpenCode e Codex.
- Avisos do próprio README: o acesso de rede do executor é **irrestrito** e o Codex roda **sem sandbox**; é preciso configurar restrição de rede. O demo local (`harness2-demo`) roda sem credencial de modelo.

## As oito peças editáveis e onde cada uma mora no Agata
| Peça do Harness² | Peça do Agata | Pode ser editada pelo laço? |
|---|---|---|
| system prompt | `AGENTS.md`, `AGATA.md` (3 níveis), cabeçalho da Regra 1 | só por proposta em `.diff` |
| guardrails | `REGRAS.md`, `perimetro.sh`, P-8, `PARAR`, hooks | **NÃO**: só o Humano, com assinatura |
| memory | `MEMÓRIAS.md`, cache do Conselho, Alexandria, vault | só acrescentar (append), nunca editar |
| tool guidance | `.agents/skills/INDICE.md`, `config/opencode/capacidade-modelos.json` | por proposta |
| subagents | `.claude/agents/agata-*`, Equipe | por proposta |
| skills | `.agents/skills/*/SKILL.md` e o bloco Aprendizados | por proposta; lição entra pela skill dona |
| scripts | `scripts/` (linha, retomada, melhorias, vigia, ...) | por proposta, com teste |
| plugins | ferramentas MCP e do gateway | **NÃO** sem decisão do Humano (rede e segredo) |

## A camada
- **Propose** = o modelo gera uma variante de uma peça editável (um prompt, uma skill, um script) numa **worktree isolada**; o produto é sempre um `.diff`.
- **Probe** = rodar a variante contra um gabarito local mecânico que já existe: `sombra_c.py` (10 casos), `gabarito_factual.py` (5 perguntas), `bench_opencode.py` (código). Só modelos locais e sandbox do systemd, sem rede.
- **Compose** = comparar as saídas por caso (contraste), manter o que melhora sem piorar nenhum eliminatório e propor o diff composto. Um eliminatório que piora derruba a variante.
- **Improvement harness persistente** = o que já existe e basta: fila de correção (`melhoria:*`), `melhorias.py` (teste e reversão por commit), bloco Aprendizados das skills, cache do Conselho (hash encadeado). **Não se cria outro registro.**
- **Lição com evidência** entra por `agata_aprender.py` na skill dona, com a linha de evidência (commit, hash do gabarito, nota X/N). Sem evidência, não entra.
- **Quem executa o laço:** a sessão autônoma já assinada (`sessao_autonoma.py`), desligada por padrão, com `ATIVO` do Humano, `PARAR`, limite por hora, sandbox e sem commit. Hoje nada a chama (item `melhoria:sessao-autonoma-ligar`).

## O que NÃO entra (regras do Humano)
Assinatura sobre destrutivo, segredo nunca sai, parada humana vencendo o laço, rede restrita. Executor com rede irrestrita e Codex sem sandbox **não entram**. Peças de segurança (guardrails, plugins, `.gitignore`, `SELOS.txt`, `models/manifest.json`, `.allowed_signers`) ficam fora do conjunto editável. Gasto de API só com decisão do Humano.

## Primeiro uso (menor e local)
Variar as **definições das ações** do prompt de `sombra_c.py` (hoje todos os modelos abusam de "parar" e "recusar"): 3 variantes, probe nos 5 modelos locais já medidos, compose por contraste. Custo: zero (local). Resultado: um `.diff` do gabarito, não do sistema.

## Lacunas (não medidas)
- O demo do Harness² não foi rodado: exige clonar e instalar o pacote (código externo); espera ordem do Humano.
- Não li o artigo inteiro; os ganhos citados são dos autores, não medidos aqui.
- O Propose usa um modelo para editar peças; qual modelo (local, fraco) edita bem não foi medido.
