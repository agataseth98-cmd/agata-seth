# Alexandria sobre o Project NOMAD: desenho (recado 2106, 17/12/2026). So desenho: nada instalado nem baixado.

## Fonte conferida hoje (README e API do GitHub, so leitura)
Repo `Crosstalk-Solutions/project-nomad`, licenca Apache-2.0, atualizado em 16/12/2026, nao arquivado. Confirmado no README: orquestra containers via Docker; Kiwix para biblioteca offline (ZIM); assistente com Ollama (ou API compativel OpenAI) e Qdrant para busca por sentido; **sem autenticacao por desenho e "nao deve ir para a internet"**; instalador `sudo bash` para Debian/Ubuntu; nucleo ~5 GB e <1 GB de RAM, com IA ~25 GB, recomendado 250 GB livres e 32 GB de RAM. Nao li o codigo nem rodei nada.
Estado aqui: CachyOS (nao Debian), 230 GB livres em /home, Docker ja instalado e rodando so o `ollaya`; embedding multilingual-e5-small na iGPU (`openvino-embeddings`, hoje desativado); Alexandria propria (`redesign/alexandria/`, acervo/indice lexico, `/api/alexandria` so metadados).

## Recomendacao: NAO instalar o NOMAD inteiro; pegar as pecas
O Command Center (Docker orquestrando tudo, sem login, com catalogo de apps) conflita com o que o sistema ja decidiu: unidades systemd de usuario com jaula, egresso validado, RBAC por pessoa (desenho em AUDITORIA-7-PASSOS.md). As pecas isoladas casam.

| Peca do NOMAD | Decisao | Motivo |
|---|---|---|
| Kiwix/ZIM (biblioteca offline) | APROVEITAR, como unidade propria `kiwix-serve` em 127.0.0.1 | Acervo de referencia que a Alexandria nao tem; so leitura; um arquivo ZIM por colecao |
| Qdrant (busca por sentido) | MEDIR ANTES | O vault tem ~2000 notas; indice plano em memoria basta. Qdrant so ganha com filtro por metadado (util ao RBAC) ou escala. Decide o teste de recall (fila melhoria:auditoria7-rag-recall) |
| Colecoes curadas | JA TEMOS | INDICE_MEMORIAS*.md e glossario; falta so a mesma ideia para ZIM |
| RAG com citacao de fonte | JA TEMOS | `acervo.consultar` devolve pacote de evidencia; exigir a fonte na resposta (gabarito_factual) |
| Explorador de conteudo | DEPOIS | Navegacao 3D futura; sem urgencia |
| Ollama no instalador | NAO | Ja ha Ollama/ollaya; duplicaria 25 GB |
| Supply Depot (apps/containers livres) | NAO | Execucao de container arbitrario = risco de egresso e de segredo |
| Atualizacao automatica | NAO | Contra a regra de aplicar so o que foi revisado |
| Sem autenticacao | NAO | So atras do painel/gateway, que checam papel; nunca porta aberta na tailnet |
| Instalador sudo Debian | NAO | CachyOS; sudo so por pacote assinado |

## Como casa com o que existe
`kiwix-serve` em 127.0.0.1:<porta de teste 20170+, fora do registro> como unidade `~/.config/systemd/user` com a mesma jaula do vigia (ProtectSystem=strict, ReadOnlyPaths, MemoryMax). O painel expoe `GET /api/biblioteca` (so leitura, so titulo e trecho com fonte, filtro de segredo como no `/api/rastro`), no mesmo molde de `/api/alexandria`. Correio e tailnet nao tocam no Kiwix: so o painel o consulta. Sob demanda, como o resto do sistema.

## Plano por etapa (cada uma com teste, lacuna e reversao)
0. Este desenho. Sem custo. Reversao: apagar o arquivo.
1. Teste de recall da busca atual: 20 perguntas com resposta conhecida em `acervo.consultar` e `busca_semantica.py`. Teste: acerto@5. Custo: 0 disco. Decide se Qdrant entra.
2. UM ZIM pequeno em 127.0.0.1 com `kiwix-serve` (sem Docker). Antes de baixar: conferir tamanho e licenca do ZIM na fonte (nao medidos aqui). Teste: pagina conhecida volta; porta nao escuta fora de 127.0.0.1. Reversao: parar a unidade e apagar o ZIM.
3. `/api/biblioteca` no painel, so leitura, com teste de 404 fora de GET e de filtro de segredo. Reversao: git revert.
4. (Condicional ao 1) Qdrant como unidade propria ou indice plano com filtro. So se o recall for baixo.
5. Explorador 3D: fora deste ciclo.

## Custo de disco (so o que esta na fonte; o resto NAO medido)
NOMAD: nucleo ~5 GB, com IA ~25 GB, 250 GB recomendado (README). Aqui, pelas pecas: kiwix-serve e Qdrant sem imagem Docker nao medidos; tamanho do ZIM depende da colecao e nao foi consultado. Folga atual: 230 GB.

## Lacunas
Nao li o codigo do NOMAD (so o README); nao medi o recall atual; nao conferi o tamanho de nenhum ZIM nem a licenca de cada colecao. Decisao do Humano: se aprova a etapa 2 (baixar um ZIM).
