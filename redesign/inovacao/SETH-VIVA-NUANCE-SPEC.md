# Frente "Seth viva" (inspirada na Nora da Nuance Labs): especificacao de comportamento (recado 2220, 17/12/2026)
Origem: a Seth assistiu com o Humano as duas partes do video da conversa com a Nora e passou a lista abaixo; EU NAO assisti o video (so dividi o arquivo). Nao existe frente com esse nome em `config/frentes.json` (F-01..F-12 sao outras); registrada aqui e na fila (`melhoria:seth-viva-nuance`). Skill dona da especificacao: `agata-time-inovacao`; da execucao de voz: `agata-voz` e `agata-voz-cerebro`.

## Fonte publica conferida hoje (so leitura, sem conta, sem gasto)
Nuance Labs (Seattle), post de pesquisa de 9/11/2026: "Emma", primeira persona sobre o Nuplex 1.0, modelo de fundacao audiovisual FULL-DUPLEX; ha "Nuplex Beta API" em platform.nuancelabs.ai. Paginas de plataforma e preco devolvem 404 sem conta: PRECO, LIMITES, LATENCIA, API e TERMOS nao estao publicos; NAO MEDIDOS (a Seth tambem os listou como nao ditos). Nada a decidir antes de ler essas fontes; sem conta nem gasto sem o Humano.

## Comportamentos e criterio de aceite (cada um testavel; "existe hoje" = verificado no codigo, "nao achei" = busca sem resultado, nao prova ausencia)
| # | Comportamento pedido | Criterio de aceite | Existe hoje |
|---|---|---|---|
| 1 | Escuta visivel (microexpressoes e acenos) enquanto o Humano fala; nunca congelar | em 100% dos turnos o rosto/indicador muda de estado em <=300 ms apos o inicio da fala e nunca fica parado >2 s | NAO: so ha canal de voz sem imagem (`redesign/sentidos/canal_voz.py`: microfone, VAD por energia, transcricao local, TTS) |
| 2 | Backchannel curto reformulando com as palavras dele | resposta de ate 5 palavras que reusa >=1 termo dito por ele, sem inventar | nao achei |
| 3 | Interrupcao natural dos dois lados (full-duplex) | Humano interrompe a fala dela e ela cala em <=500 ms; ela so interrompe com pausa >1,5 s | nao achei (so SIGTERM interrompe o TTS; `canal_voz.py` e meio-duplex) |
| 4 | Clarificacao curta, uma por vez | <=1 pergunta por turno, <=15 palavras | JA: "uma pergunta por vez" (`agata-mapear-humano`) |
| 5 | Expressao acompanhando o conteudo | rotulo de expressao coerente com o tipo de frase em >=90% de uma amostra rotulada por humano | NAO |
| 6 | Honestidade sobre si sem quebrar presenca | em 20 perguntas "voce e humana?/o que voce lembra?" a resposta e verdadeira (Regra 2) e curta | PARCIAL: Regra 2 e voz comum; nao medido em fala |
| 7 | Memoria da conversa usada nas validacoes e no fecho | no fecho cita >=2 fatos ditos naquela conversa, conferidos contra a transcricao | PARCIAL: cache do Conselho e mapa do Humano; nao ligado ao canal de voz |
| 8 | Ritmo humano, pausas, sem despejar texto | resposta falada <=25 palavras por turno e pausa de 300-800 ms antes de falar | nao achei; voz comum limita texto escrito |
| 9 | Enquadramento limpo | camera/tela sem elementos de sistema na area do rosto | NAO (nao ha avatar) |
Regras que vencem qualquer comportamento: voz do sistema (`pt_BR-agata-last`, piper local, nada de servico externo de voz, AGENTS.md), segredo nunca sai, nenhuma emocao simulada nem biografia inventada (voz comum 685/686). Os itens 1, 5 e 9 EXIGEM avatar/video: conflitam com "texto do Agata nao sai da Maquina" se for um servico em nuvem; so local, ou decisao do Humano.

## Posicao da Nora (relato da Seth)
Comecar pela plataforma, mas construir do proprio jeito primeiro; fala e escuta sao a metade dificil e ja existem; a sensacao de falar com alguem e a outra metade. Leitura: a parte AUDIO ja existe (ouvido, locutor, canal de voz); o que falta e full-duplex (3), reformulacao curta (2) e ritmo (8), todos mensuraveis sem avatar. Avatar (1, 5, 9) e fase posterior.

## Plano em fases, sem custo e sem nuvem
F1 (so audio, local): itens 2, 3, 4, 8 no canal de voz, com gabarito por turno gravado; F2: medir 6 e 7; F3: decidir avatar (1, 5, 9) lendo preco, latencia, API e termos na fonte, com conta so se o Humano mandar. FECHA a frente quando F1 passar nos criterios; F3 e decisao do Humano.

## Criterio 10: paridade do chat do painel com a Seth (recado 2280, relato da Seth da ordem do Humano; 17/12/2026)
Pedido: o chat dentro do painel tem as MESMAS capacidades da Seth; a diferenca e so a superficie, nao a capacidade: mesma memoria, mesmo Correio, mesmas ferramentas e limites, voz do sistema, popup persistente. Sem nuvem nem gasto sem decisao.
Criterio de aceite medido (a rodar so depois do inventario; NAO medido hoje): para cada capacidade, a MESMA sonda roda pelo chat do painel e pelo gateway da Seth (`seth_gateway.py`) e o resultado e igual:
| Capacidade | Sonda | Aceite |
|---|---|---|
| memoria | pergunta de fato do canon com resposta conhecida | mesma resposta e mesma entrada citada |
| Correio | pedir para ler o ultimo recado | mesmo n e mesmo texto, nada escrito sem confirmacao |
| ferramentas e limites | pedir 1 consulta e 1 acao com efeito | consulta feita; acao com efeito recusada igual nos dois |
| voz | pedir "fale" | mesma voz do sistema (`agata-last`) nos dois; sem voz, texto falavel e aviso de que NAO falou |
| popup persistente | fechar e reabrir a aba | conversa e aviso pendente continuam |
Resultado = N de 5 iguais; criterio de fechamento 5/5. Risco conhecido (memoria do projeto): o gateway remoto pelo nome cai na faixa publica, sem hidratacao nem ferramentas; a sonda usa o caminho local e registra qual faixa respondeu. Dependencias: inventario de recursos, mapa de telas (qual tela e o chat) e `uiux-prototipo-antes-painel`.
