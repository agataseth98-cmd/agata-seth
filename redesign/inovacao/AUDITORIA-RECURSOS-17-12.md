# Frente: auditoria de recursos, painel e estrutura (entrevista do Humano, pergunta 2; recado 2236, relato da Seth do audio dele)
Queixa do Humano (substancia, via Seth): muitos recursos sem usabilidade clara nem certeza de funcionamento; painel "bem quebrado" (barra lateral esquerda, responsividade); estrutura de arquivos nao clara (nao sabe se desperdica ou ganha espaco); incerteza se recursos do painel e do sistema estao sincronizados e funcionando juntos; sensacao de "montar aviao com aviao andando". Pedido: SO LEITURA primeiro, criterio declarado, conserto na fila.

## Criterio de estado, declarado ANTES de medir
- **funciona** = uma sonda real (nao so "servico ativo") devolveu o resultado esperado nesta sessao, com a prova anotada;
- **quebrado** = falha reproduzida (comando, saida, hora);
- **nao medido** = o resto. Servico `active` NAO prova "funciona" (o proprio painel avisa isso nos cartoes). Timer `active (waiting)` mostra agendamento, nao resultado.
Nada foi consertado, apagado ou reiniciado nesta passada.

## Frente 1: estrutura de arquivos e espaco, COM NUMEROS (medido hoje, so leitura)
Disco: 950 GB, 720 GB usados (76%), 228 GB livres. Repositorio ~/agata: 2,5 GB no total; .git 112 MB (pack 61 MB, saudavel); `redesign/` 2,3 GB dos quais 1,6 GB e `redesign/igpu/.venv` (ambiente virtual, nao e codigo); `.claude/worktrees` 1,2 GB em 17 worktrees (a limpeza segura achou 0 removiveis, por haver trabalho nao integrado); `memoria/` 30 MB; `extras/` 12 MB; `scripts/` 4,2 MB; `ferramentas/` 736 KB.
Fora do repositorio: `~/.cache/agata` 83 GB: `models` 73 GB, `ollaya` 7,5 GB, `relay-profile` 1,2 GB, `openvino` 849 MB, `navegador-perfil` 219 MB; `~/.local/share/agata/nova-versao/alexandria` 15 GB; `~/.local/share/agata/inovacao` 7,6 GB (FreeToken, do teste que derrubou a sessao; apagavel por decisao do Humano).
LEITURA: o espaco do CODIGO e pequeno (~110 MB sem venv e worktrees); quase tudo e MODELO (73 GB) e dado derivado (Alexandria 15 GB, FreeToken 7,6 GB). Ganho ou desperdicio de cada pasta NAO foi classificado: exige saber quais modelos se usam (cada um com a funcao dele no catalogo) e se a Alexandria de 15 GB e reconstruivel. Nada sera apagado sem o Humano.

## Frente 2: inventario recurso a recurso, estado MEDIDO (parte feita: servicos de usuario)
`systemctl --user` hoje: ativos (rodando): vigia, carteiro, agata-vigia@claude, agata-monitor, painel-operacional, seth-gateway, seth-escriba, seth-verificador, omniroute, omniroute-sanitizer, piper-tts. Parados/sob demanda por desenho: laya-roteador (+proxy), openvino-embeddings, agata-memoria-local, capivara-comunidade/uso, laya-treino, vigia-sombra (a ultima tem timer horario). Timers em espera: memoria-local, vigia-sombra; capivara e laya-treino "elapsed". Estado de TODOS: **nao medido como "funciona"** (so existencia e atividade). Sondas ja provadas nesta sessao: Correio (:20146) respondeu e recebeu recados; vigia acordou a sessao; painel :20141 respondeu 200; embedding subiu sob demanda e a busca por sentido devolveu resultados; Ollama respondeu aos modelos locais. Falta: sonda por recurso listado no catalogo do painel (Panorama), um a um.

## Frente 3: painel x sistema sincronizados (NAO medido ainda)
O painel (`/prototipo#panorama`) ja traz cartoes com a ressalva "nao medido aqui" por recurso; a sincronia exige comparar cada cartao com a sonda real. Plano: extrair os cartoes, parear com unidade ou comando, rodar a sonda, registrar divergencia.

## Frente 4: barra lateral esquerda e responsividade (NAO medido ainda)
Exige navegador: captura em larguras 360, 768, 1280 e checagem de sobreposicao, rolagem horizontal e menu recolhido. Leitura apenas. Fora do que o painel documenta hoje: nao ha teste automatizado de navegador para todas as paginas (o agente `agata-pesq-painel` existe para medir isso).

## Fila por dependencia (dono Claude, so leitura; consertos entram depois como itens proprios)
1. `melhoria:auditoria-estrutura-espaco` (parte numerica FEITA acima; falta classificar ganho/desperdicio com o Humano: decisao).
2. `melhoria:auditoria-inventario-recursos` (sondas recurso a recurso; livre).
3. `melhoria:auditoria-painel-sincronia` (depende do 2).
4. `melhoria:auditoria-painel-responsivo` (livre; usa o navegador local; screenshots 360/768/1280).

## Acrescimo (entrevista, pergunta 3; recado 2239, relato da Seth do audio do Humano)
Substancia: o sistema deve fazer, EM PRIMEIRO LUGAR e muito bem, o que ele descreveu no video da Nora (frente `SETH-VIVA-NUANCE-SPEC.md`), e ENSINAR o usuario a usa-lo: o Humano deveria aprender a usar as medicoes do sistema; tudo junto e autoexplicativo (texto ou tutorial); ver quais metricas existem e perceber se da para ajudar outras empresas ou criar projetos com a Agata.
Vira CRITERIO da auditoria (alem de funciona/quebrado/nao medido): cada recurso tem uma FICHA com 4 campos, num lugar so e autoexplicativo: (1) o que e, (2) como se usa (comando ou tela), (3) metrica disponivel (qual numero, onde le), (4) estado medido com a prova. Depois da ficha: tutorial do proprio sistema, primeiro para o Humano, depois para terceiros (o sistema e esqueleto para terceiros: o nome pessoal nunca entra, `conferir_anonimato.py`). Ficha sem os 4 campos = recurso NAO documentado.
ORDEM: o Humano pediu a frente Seth viva primeiro; a fila passa `melhoria:seth-viva-nuance` para p1 (a Seth organiza a fila por delegacao dele); a auditoria segue p2; a ficha/tutorial depende do inventario.
Item de fila: `melhoria:auditoria-ficha-recurso-tutorial` (dono Claude, so leitura; depende do inventario; FECHA QUANDO: ficha dos recursos do catalogo do painel com os 4 campos e um tutorial de 1 pagina que o Humano consiga seguir sem ajuda, testado por ele).

## Acrescimo (entrevista, pergunta 5; recado 2247, relato da Seth do audio do Humano)
Substancia: o sistema faz sozinho tudo o que puder, so avisando e pedindo autorizacao quando precisar; problemas achados pelo automonitoramento viram LISTA DE DEFEITOS para investigar e corrigir; primeira tela = panorama; tudo de conversa dentro de conversas; todas as configuracoes numa tela de configuracoes; checar todas as subtelas (finalidade e se funciona), porque muitas LLM mexeram; deixar "redondinho, sincronizado e coerente".
Vira, na mesma auditoria: (a) MAPA DE TELAS com finalidade, estado medido e dono; (b) defeitos do automonitoramento na fila de correcao, cada um com criterio.

### (a) Mapa de telas: o que o painel tem hoje (medido lendo `/prototipo`, so leitura, 17/12)
Pagina de 125.796 bytes, 24 secoes com id: `atalhos-painel, panorama, conversa, conselho, turno, provedores, fila, rodadas, ferramentas, historico, decisao, consciencia, monitor, sistema, conhecimento, historia, custos, qualidade, oc-overview, oc-capabilities, oc-reviews, oc-drift, modelos, seth-pastas-bloco`; 6 subtelas ancoradas (`sub-documentacao, sub-grafo, sub-memoria, sub-nv-acervo, sub-nv-alexandria, sub-sessao-anterior`); 4 grupos de menu (equipe/metacognicao; modelos/catalogo/conexoes; operacao/corpo/manutencao; seguranca/backup/saida-rede). A 1a tela ja e `panorama` (confere com o pedido).
LEITURA: nao ha secao chamada "configuracoes" (nao achei por id; "configura" aparece 5 vezes no texto, nao como tela): as configuracoes estao espalhadas. Conversa esta em `conversa`, `conselho`, `turno`, mas nao dentro de uma so; isso a auditoria deve confirmar abrindo cada uma.
NAO medido ainda: finalidade, funcionamento e dono por secao (as 24 + 6). O criterio e o do inicio: funciona so com sonda real; a ficha de 4 campos entra para cada tela. Dono = quem a mantem (modelo ou Humano) lido do `git log` do arquivo, nao suposto.

### (b) Defeitos do automonitoramento -> fila de correcao
Hoje: `agata-monitor.service` roda e `config/monitor/` so serve metricas (`serve_metrics`); NAO achei (busca sem resultado, nao prova de ausencia) codigo que transforme um achado do monitor em item da fila de correcao. Existe o item `melhoria:bug-monitor-auto-correcao`, que exige reativar a sessao autonoma (fechada por decisao do Humano; nao reativo).
Criterio de aceite proposto: (1) cada achado do monitor gera UM item na fila com origem `defeito:<recurso>`, evidencia (comando, saida, hora) e criterio de fechamento; (2) sem duplicar item aberto igual; (3) o item aparece na primeira tela, na lista de defeitos; (4) o sistema nao corrige sozinho nada que mexa em segurança, segredo ou canon: so avisa e pede (a regra de autorizacao vale primeiro). "Fazer sozinho tudo que puder" so cobre o que as regras do Agata ja permitem sem o Humano; o resto continua pedindo.
Itens de fila: `melhoria:auditoria-mapa-telas` (24+6 telas: finalidade, estado medido, dono; livre; precisa do navegador, so leitura) e `melhoria:defeitos-do-monitor-na-fila` (b; depende do mapa e do inventario).

## Defeito registrado (Humano, 17/12, imagem da area de transferencia): barra lateral MINIMIZADA quebrada
Imagem lida por mim (89x1130 px, so a barra). Visivel: botao "Novo" cortado ("Nov"), campo "Busc" cortado, rotulos "Arquiva (0)" e "Lixeira (1)" truncados, botao "...izar con" cortado, "SERVIC" e dois botoes "O O" cortados no rodape, barra de rolagem interna dentro de uma coluna de 64 px. Causa provavel (hipotese, NAO testada): `prototipo.css` linhas 159-166 recolhem a grade para 64 px e escondem marca, rotulos de navegacao e rodape, mas NAO escondem os blocos de conversas (Novo, Busca, Arquivadas, Lixeira, Atualizar) nem os botoes de servico, que continuam em largura cheia e vazam. Criterio de aceite do conserto: no estado recolhido, cada elemento da barra ou cabe em 64 px (so icone) ou fica oculto; nada cortado; nenhuma rolagem horizontal; captura em 64 px sem corte. Entra em `melhoria:auditoria-painel-responsivo`; nao consertado (so leitura).
