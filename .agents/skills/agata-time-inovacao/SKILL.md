---
name: agata-time-inovacao
description: >-
  Como o time de inovação do Agata propõe uma melhoria com SDD: pesquisa com fonte, entrevista do Humano, spec
  com revisão independente, decisão humana e só então proposta P-8. Inclui o método elefante e peixinhos
  dourados (contexto para desenhar, revisão sem contexto, drift depois). Use ao propor uma melhoria nova ou ao
  avaliar uma ideia já registrada no backlog.
---

# Time de inovação (SDD)

Por quê: ideia sem evidência vira retrabalho, e ideia sem revisão vira alucinação com cara de plano. O time transforma uma melhoria em artefato de SDD antes de qualquer código. Uma ideia por vez.

## 1. Método

- **Elefante:** modelo com contexto do sistema, usuários, restrições e histórico. Conduz a descoberta e escreve a proposta.
- **Peixinhos dourados:** revisores independentes que recebem só a proposta, o código necessário e a pergunta de revisão. Não recebem a conversa nem as justificativas do elefante.
- **Humano:** escolhe trade-offs, aprova a especificação e autoriza a mudança.
- Não afirme que existe plugin oficial instalado sem prova local. Este método é adaptação operacional.
- Explique ao Humano em termos de decisão: objetivo, risco evitado, opções, custo e decisão pendente. Ele deve poder responder "entra", "não entra" ou "revisar". A aprovação da spec não substitui a assinatura nem os gates de P-8.
- Pare e peça decisão quando houver requisito conflitante, dependência não medida, risco sem reversão, revisão independente ausente, ou drift sem classificação baseada em evidência.

## 2. Papéis (agentes em `.claude/agents/`)

- `agata-inov-pesquisa`: bootstrap. Estado da arte e problema real do Agata, com fonte e evidência.
- `agata-inov-arquiteto`: draft. Escreve brainstorm e spec mínima (critério com teste, reversão, código a tocar).
- `agata-inov-critico`: revisão independente. Procura reuso, falha de governança, critério sem teste, custo.
- Auditoria do processo: a mesma pessoa que audita o lote, com o checklist de `agata-aplicar-proposta`.

## 3. Ciclo (uma ideia por vez)

1. **Pesquisa.** A ideia tem problema com evidência do Agata e fonte externa. Sem as duas, fica "não verificado" e não avança.
2. **Entrevista (11/11).** Antes da spec de ideia nova de comportamento, o orquestrador, que fala com o Humano, faz até 5 perguntas de múltipla escolha. Usa a ferramenta de pergunta se houver; senão, lista numerada no texto. Cada resposta vai para `decision.md` na pasta de trabalho, com a pergunta e a opção escolhida. Sem resposta do Humano, a spec não começa. Base: code.claude.com/docs/en/best-practices, "Interview me until you could write the spec". Manutenção sem ideia nova não passa aqui.
3. **Draft.** O arquiteto lê `decision.md` e escreve brainstorm e spec fora do repositório, por partes: jornadas críticas; contrato e critérios de aceite; desenho e alternativas; implementação, testes, migração e reversão; riscos e dependências. Nada de código ainda. Perguntas do brainstorm: quem usa, qual estado muda, o que não pode quebrar, erros, concorrência, migração, observabilidade, reversão, sucesso.
4. **Revisão independente.** O crítico avalia a spec sem a conversa: já existe capacidade equivalente? há caminho mais simples? o que quebra sob carga, repetição ou dado antigo? a spec é implementável sem adivinhação? o aceite prova comportamento real? Se recomendar reduzir escopo ou arquivar, o time segue ou registra por que não segue.
5. **Consolidação.** Preserve as divergências, responda aos achados e deixe o Humano decidir conflitos. Não reescreva a revisão para ela concordar.
6. **Decisão.** O Humano decide avançar, reduzir ou arquivar. O time nunca decide.
7. **Proposta P-8.** Se avançar, a implementação entra como lote, pelo processo de `agata-aplicar-proposta`. Uma proposta, uma assinatura.
8. **Drift.** Depois da aplicação, compare a spec aprovada com o código e o comportamento observado, item por item. Cada diferença sai como intencional registrada, defeito, requisito mudado ou spec desatualizada. Cada critério passa, falha ou não roda.

Artefatos mínimos: bootstrap, concept brief, spec, relatórios independentes, consolidação, decisão humana e drift report. Em área protegida, o artefato acompanha a proposta, sem substituir o `.diff` e o `APROVADO-<nome>` assinado.

## 4. Backlog

Ideias ficam num backlog de trabalho fora do repositório (pasta de inovação do Experimento 2), com: id, problema, evidência, hipótese, estado (pesquisada, spec, revisada, decidida, proposta, aplicada, arquivada), decisão do Humano e data. Ideia arquivada também fica registrada, com o motivo.

## 5. Regras

- Não recomende código que o reuso já cobre. O crítico confere com grep antes.
- Todo critério tem teste ou é marcado como lacuna.
- Medição de custo e cota: "não medido" quando não tiver medição.
- Subagente só quando a sessão permitir e o Humano pedir.
- Nenhum agente do time assina, aplica ou junta PR.
- Experimento (rodada com critério prévio, splits, registro append-only) está em `agata-llm-fundamentos`, seção "Rodar um experimento".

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

**17/12/2026, CANDIDATO FREETOKEN (recado 2017): fontes conferidas (repo Apache-2 (claude-sonnet-5-5, 17/12/2026).** 17/12/2026, CANDIDATO FREETOKEN (recado 2017): fontes conferidas (repo Apache-2.0, arXiv 2608.16157; video nao visto). Avaliacao e criterio de aceite em redesign/inovacao/FREETOKEN.md. Linha de base medida SEM baixar nada: llama.cpp com --n-cpu-moe, Qwen3-30B-A3B Q4, RTX 4060 8GB = 16,4 tok/s. Ponto que muda a conta: o FreeToken usa checkpoint no formato proprio FTW (nossos GGUF nao rodam) e o baixador oficial e executavel de site de empresa. Entra em A/B so com decisao do Humano.

**17/12/2026, ALEXANDRIA SOBRE O PROJECT NOMAD (recado 2106): desenho em redesign/inovacao/ALEXANDRIA-NOMAD (claude-sonnet-5-5, 17/12/2026).** 17/12/2026, ALEXANDRIA SOBRE O PROJECT NOMAD (recado 2106): desenho em redesign/inovacao/ALEXANDRIA-NOMAD.md, nada instalado. Fonte conferida (README e API; Apache-2.0, sem autenticacao por desenho, instalador sudo Debian, Docker). Recomendacao: pegar as pecas (kiwix-serve como unidade propria, medir recall antes de Qdrant), nao o Command Center. Etapa 2 (baixar um ZIM) pede decisao do Humano.

**IDEIAS DO HUMANO (recado 2148): link so com titulo publico (oEmbed) fica como 'aguardando identificacao', sem inventar conteudo; video de engenharia assimilado em tabela item a item (6 ja procedimento, 1 parcial decidido, 2 lacunas: docs atuais via MCP e monitor de bugs com correcao automatica) (claude-sonnet-5-5, 17/12/2026).** IDEIAS DO HUMANO (recado 2148): link so com titulo publico (oEmbed) fica como 'aguardando identificacao', sem inventar conteudo; video de engenharia assimilado em tabela item a item (6 ja procedimento, 1 parcial decidido, 2 lacunas: docs atuais via MCP e monitor de bugs com correcao automatica). Ver redesign/inovacao/IDEIAS-17-12.md.

**REVERSE API ENGINEER (recado 2151): fonte kalil0321/reverse-api-engineer, MIT, jovem (23/12/2025), README lido, codigo nao (claude-sonnet-5-5, 17/12/2026).** REVERSE API ENGINEER (recado 2151): fonte kalil0321/reverse-api-engineer, MIT, jovem (23/12/2025), README lido, codigo nao. Captura HAR e gera cliente de API; modo chrome-mcp usa o Chrome real com sessoes (segredo para o modelo). Recomendacao: nao instalar; se testar, so modo auto, site proprio, modelo local, na jaula. Ver redesign/inovacao/IDEIAS-17-12.md.

**IDEIA 3 (recado 2186, SDD hoje): espelho com evidencia em redesign/inovacao/IDEIAS-17-12 (claude-sonnet-5-5, 17/12/2026).** IDEIA 3 (recado 2186, SDD hoje): espelho com evidencia em redesign/inovacao/IDEIAS-17-12.md; SDD proprio ja existe (spec+acceptance+gates); lacunas na fila: criterio de quando vale, DX.md em feature grande, prototipo UIUX antes de painel, fatias paralelas; o criterio vem primeiro. Video conferido so por titulo (oEmbed); conteudo e o resumo da Seth.

**SETH VIVA / NORA (recado 2220): spec de 9 comportamentos com criterio de aceite em redesign/inovacao/SETH-VIVA-NUANCE-SPEC (claude-sonnet-5-5, 17/12/2026).** SETH VIVA / NORA (recado 2220): spec de 9 comportamentos com criterio de aceite em redesign/inovacao/SETH-VIVA-NUANCE-SPEC.md. Fonte publica: Nuance Labs, Nuplex 1.0 full-duplex audiovisual, API beta; preco, limites, latencia e termos NAO publicos (paginas 404 sem conta). Audio ja existe local (canal_voz); full-duplex nao achei; avatar (itens 1,5,9) conflita com 'texto nao sai da Maquina' se for nuvem. Plano F1 audio local, F3 avatar so com o Humano. Eu nao assisti o video.
