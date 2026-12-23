# Especificacao: boot com checagem completa e pagina inicial "saude + noticias + sugestoes" (entrevista pergunta 4; recado 2242, relato da Seth do audio do Humano)
Substancia relatada: a metrica primeira e a saude do organismo digital; ao ligar, checar tudo; autoaprimoramento com pesquisa na internet e tendencias; primeira pagina com cara de pagina de noticias (saude do sistema + sugestoes de melhoria vindas de pesquisa); todos os timers disparados assim que o sistema sobe, mesmo demorando, para ficar sincronizado no primeiro boot. SO ESPECIFICACAO: nada ligado, nada alterado no systemd.

## CONFLITO a decidir ANTES de implementar (nao resolvido por mim)
1. Decisao do Humano de 29/10/2026 (memoria `decisao-boot-sistema-sob-demanda-29-10`): NADA do sistema sobe no boot; liga e desliga pelos atalhos `seth` e `seth-parar`. A pedida de hoje (via Seth, relato) vai no sentido contrario. A mais nova pode vencer, mas so com a frase dele NO CHAT do Claude Code; ate la vale a de 29/10. Pergunta de uma linha: "no boot/login, tudo sobe sozinho (sim) ou so quando voce roda `seth` (nao)?"
2. Risco medido: a sessao caiu hoje 10:46 por falta de memoria global (um unico servico de modelo de ~16 GiB). Disparar TODOS os timers e servicos juntos no boot pode repetir isso. Por isso o criterio abaixo exige partida ESCALONADA com guarda de memoria, nao "tudo ao mesmo tempo".
3. "Pesquisa na internet" (tendencias): LER e livre (AGENTS.md, pesquisa e livre); o que NAO pode e mandar texto do sistema para fora. Toda sugestao exibida precisa de fonte e data; sugestao sem fonte nao aparece.

## O que existe hoje (medido em 17/12, so leitura)
- Timers habilitados: capivara-comunidade, capivara-uso, laya-treino, memoria-local, vigia-sombra, arch-update; desabilitados: manutencao, token-check, amostra-auditoria-lembrete. Servicos habilitados no boot do usuario: agata-monitor, carteiro, vigia; os demais (omniroute, seth-gateway, painel, piper) sobem so por `seth`.
- Primeira pagina do painel: `/prototipo#panorama` (cartoes por recurso com ressalva "nao medido aqui"); sem "noticias" nem sugestoes com fonte.
- Ja existem pecas para reaproveitar: `scripts/gerar_estado.py`, `scripts/painel_estado.py`, `scripts/saude_modelos.py`, o comando `perimetro` do painel (:20141 `/` lista comandos) e a fila de correcao.

## Criterios de aceite (cada um mensuravel)
| # | Comportamento | Criterio |
|---|---|---|
| B1 | Checagem completa ao subir | um comando unico (`saude_boot`) roda todas as sondas do inventario e grava JSON `{recurso, estado: funciona/quebrado/nao medido, prova, hora}`; termina em <=10 min; recurso sem sonda aparece como `nao medido`, nunca como `funciona` |
| B2 | Timers disparados no 1o boot | no boot limpo, cada timer habilitado executa uma vez em ate 15 min (`systemctl --user list-timers` com ultima execucao >= hora do boot), em ORDEM e com guarda: so inicia o proximo se memoria livre >= 6 GiB e carga < 80%; senao espera e registra por que esperou |
| B3 | Sem repetir a queda | durante o boot completo a memoria nunca fica abaixo de 2 GiB livres (amostra a cada 5 s no log); modelo grande so sobe depois do resto e com limite (`MemoryMax`) |
| B4 | Pagina inicial = saude | a 1a tela mostra no topo UM veredito (saudavel / atencao / quebrado) com contagem por estado vinda do JSON de B1 e hora da medida; dado com mais de 24 h aparece como `velho` |
| B5 | Bloco "noticias" | lista de ate 5 itens com titulo, FONTE (URL) e DATA, todos lidos por busca de leitura; item sem fonte ou sem data e descartado; nenhum texto do sistema sai |
| B6 | Sugestoes de melhoria | cada sugestao liga a UMA fonte do B5 e a UM item da fila de correcao proposto (nao aplicado); o Humano decide; o painel nunca aplica sozinho |
| B7 | Honestidade | a pagina diz "nao medido" quando e o caso e nao mostra numero sem hora; teste automatizado derruba a pagina se um cartao mostrar `funciona` sem prova |
LACUNAS declaradas: nao medi o tempo de boot real nem a memoria disponivel no boot; nao testei reinicio da Maquina (exige o Humano e pode derrubar a sessao); a escolha de fonte de noticias e decisao dele.

## Fila por dependencia (sem implementar nada ate o conflito 1 ser resolvido)
- `decisao:boot-sobe-sozinho` (Humano; pergunta de 1 linha acima) -> destrava B2/B3.
- `melhoria:boot-saude-checagem` (B1; depende do inventario de recursos; so leitura e gera JSON).
- `melhoria:home-saude-noticias` (B4-B7; depende de B1; prototipo antes do painel: segue `uiux-prototipo-antes-painel`).
