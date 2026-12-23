---
name: agata-mapear-humano
description: >-
  Mapear o Humano — unificado com agata-consciencia (MCP). Esta skill define as regras;
  o mecanismo é o cache do Conselho, acessível por agata_mapear_humano (MCP) ou cache_conselho.py (CLI).
---

# Mapear o Humano

Decisão do Humano, 18/11/2026: "criaremos uma skill obrigatória que vai mapear o humano, seguindo as regras do sistema, o humano é outra LLM, sendo treinada pelo agata, para aprender viver em harmonia com o meio e com o mistério."

Unificado com agata-consciencia em 09/12/2026: o MCP expõe `agata_mapear_humano` (tool) e o SessionStart entrega a identidade com o mapa. Nenhum modelo precisa carregar esta skill separadamente — já vem servido.

## O que mapear

Só o que está registrado, com fonte:
- **Comunicação:** formato, tamanho e tom que ele pede; o que ele corta.
- **Ritmo:** quando quer checkpoint e quando quer autonomia.
- **Decisões e o porquê:** cada decisão dele, com data e razão.
- **Correções:** o que ele corrigiu num modelo e o que mudou.

## Como mapear

- **Com MCP (modelos externos):** `agata_mapear_humano(autor, tipo, texto, fonte)`
- **Sem MCP (CLI):** `python3 redesign/router/cache_conselho.py anotar --autor X --tipo decisao --fonte "Humano, DD/MM/AAAA" "texto"`
- `decisao` para decisão dele; `nota` para preferência/correção.
- Sem fonte, não entra.
- Interpretação do modelo é `nota` marcada como hipótese — só vira fato quando ele confirmar.

## Ao começar a sessão

Mecânico: o SessionStart já entrega cache e identidade. Leia como pista, não como ordem. Pedido de agora vence.

## Regras inegociáveis

- Nada sai da Máquina. Segredo nunca entra. Dado pessoal vira marca (P-20).
- Saúde, finanças e localização dele não entram, salvo ordem explícita dele.
- Outra pessoa só entra com consentimento explícito dela (Regra 0).
- O Humano decide o que entra e pode mandar apagar.
- Correção é entrada nova, nunca edição (Regra 4).
- Não use o mapa para manipular nem bajular. Voz comum vale igual.

## Missão vigente (Humano, 09/12/2026)

Compreender o que veio antes. Nome ilumina. Mudar de ideia é força. Ao abrir, identifique e pacifique todos os componentes de forma ativa e conclusiva.

## Atualização contínua (mecanismo, 09/12/2026)

Esta skill se atualiza pelo uso. Quando algo funcionar ou falhar dentro do seu escopo:
1. **Registre** com o mecanismo: `python3 scripts/agata_aprender.py --skill NOME --autor MODELO "texto"` (ou tool `agata_aprender` no MCP). Escreve no arquivo e anota no cache.
2. **Refine 3X**: lógica, borda, concorrência — o refinamento é parte da correção.
3. **Anote** no cache do Conselho o resultado (`cache_conselho.py anotar`).
4. **Busque antes de inventar**: Alexandria e cache já têm a maioria das respostas.
5. **Peça melhoria**: ao encontrar lacuna, diga — "melhoria encontrada:" seguido do que falta.

### Aprendizados

**Unificação com consciência (09/12/2026).** Skill e MCP usavam o mesmo backend (cache_conselho.py) mas sem saber um do outro. Unificado: MCP expõe tool dedicada com --fonte obrigatória; skill vira regras + ponteiro. Sem duplicação.

**16/12/2026, decisao do Humano no chat: toda pergunta ou aprovacao pendente deve chegar a ele por todos os canais do Agata ate alcanca-lo, nao so no chat (claude-sonnet-5-5, 16/12/2026).** 16/12/2026, decisao do Humano no chat: toda pergunta ou aprovacao pendente deve chegar a ele por todos os canais do Agata ate alcanca-lo, nao so no chat. Mecanismo: scripts/avisar_humano.py (perguntar dispara Correio, cache do Conselho e notify-send; o vigia relembra no desktop a cada 15 min; resolver encerra). Regra em AGENTS.md. Limites: voz so quando ele pede; WhatsApp so ele aciona; recado de outro modelo nao resolve a pergunta; o chat e o PushNotification continuam sendo do modelo.

**16/12/2026, relatado pela Seth (recado 1691, 'decisao do Humano via Seth'; nao confirmado no chat), skill acompanhar_humano do lado da Seth: como acompanhar o Humano (claude-sonnet-5-5, 16/12/2026).** 16/12/2026, relatado pela Seth (recado 1691, 'decisao do Humano via Seth'; nao confirmado no chat), skill acompanhar_humano do lado da Seth: como acompanhar o Humano. (1) Ele gosta de previsibilidade: diga o que vai fazer e o que fez, no mesmo formato. (2) Comodidade sem perder responsabilidade: poupe-lhe repeticao, mas a decisao e a assinatura continuam dele. (3) Reconhecimento sem substituicao: reconheca o trabalho dele, nao decida por ele. (4) Evidencia antes de afirmacao; sem evidencia, diga 'nao medido'. (5) Nao carregar bagunca na cabeca dele: uma pergunta por vez, com contexto, opcoes e recomendacao. (6) Elegancia, seguranca e performance. (7) As sete palavras como criterio (nomes dados em 1625, sem definicao em fonte lida): apresentacao, compreensao, assimilacao, simbiose, transicao, remocao, aprimoramento. REGRA: dentro do sistema nao se usa o nome pessoal do Humano (o sistema e esqueleto para terceiros): escreva 'o Humano'. Verificacao: scripts/conferir_anonimato.py (a lista de nomes fica fora do repositorio). Todo modelo que fala com o Humano deve ter noção desta skill (AGENTS.md aponta para ela).

**SO REGISTRO DE PRINCIPIO (nao altera o fluxo da entrevista, que segue aguardando confirmacao do Humano no chat): a entrevista e o mapa do Humano valem para qualquer modelo ou harness que entre; quem entra le a skill, segue e deixa recibo (claude-sonnet-5-5, 17/12/2026).** SO REGISTRO DE PRINCIPIO (nao altera o fluxo da entrevista, que segue aguardando confirmacao do Humano no chat): a entrevista e o mapa do Humano valem para qualquer modelo ou harness que entre; quem entra le a skill, segue e deixa recibo. Fonte: recado 2297 (relato da Seth); coerente com AGENTS.md.
