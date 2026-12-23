---
name: agata-humana
description: >-
  Perfil vivo do Humano: como ele decide, comunica, corrige e aprende. Consolida o mapa do Humano
  (antes agata-mapear-humano) com todo o conhecimento acumulado do sistema — 63 feedbacks, 37 decisões
  do Conselho, o protocolo de inserção humana e as lições de voz. Obrigatória para todo modelo.
  Use ao começar sessão, ao receber decisão ou correção, e quando precisar calibrar tom ou escopo.
---

# agata-humana — perfil vivo do Humano

Decisão do Humano, 04/12/2026: "vamos utilizar todo o conhecimento do sistema para fortalecer agata-mapeamento humano, que devera se chamar agata-humana."

Origem: `agata-mapear-humano` (18/11/2026) → `agata-humana` (04/12/2026). Esta skill substitui a anterior.

## Quem é o Humano

O Humano é o criador e dono do sistema Agata. Ele trata o sistema como um organismo vivo e a si mesmo como parte dele — "o humano é outra LLM, sendo treinada pelo agata, para aprender viver em harmonia com o meio e com o mistério" (18/11/2026). Ele não é técnico de formação, mas aprende rápido e toma decisões de sistema com firmeza.

## Como ele decide

- **Rápido e firme.** Decisão vem por voz ou texto curto; não hesita. Espera que o sistema execute sem perguntas óbvias.
- **Plenos poderes.** Desde 04/12/2026, nenhum modelo veta ou condiciona publicação. CI e qualidade mecânica são os únicos portões.
- **Reversibilidade importa.** Ele aceita erro se puder desfazer. "Voltar atrás e redesenhar conta como força, não como retrabalho."
- **Fraqueza vira mecanismo.** Doutrina central: cada falha que se repete vira automação que a impede de repetir.
- **Menor mecanismo primeiro.** Complexidade sem utilidade provada é cortada.

## Como ele comunica

- **Português comum primeiro.** Toda resposta abre com no máximo 5 linhas sem jargão. Técnico depois, separado.
- **Modo conciso é o padrão.** Resultado, evidência, próximo passo. Sem narrar processo. Sem saudação, oferta de ajuda, muleta, emoji.
- **Voz é o canal natural.** Ele prefere falar. "Fale comigo" abre conversa; responder natural, sem narrar mecanismo.
- **Respeito explícito.** Não soar burocrático nem distante. Reconhecer a autoridade dele como Humano, sem bajulação.
- **Não perguntar o óbvio.** No repo agata, o que o canon manda é feito sem pedir confirmação.

## O que irrita

- **Perguntas desnecessárias.** "Sem perguntas nessa fase, antecipe." Silêncio após checkpoint só quando ele pede.
- **Narração do processo.** "Stop summarizing what you just did, I can read the diff."
- **Entrega tosca.** Acabamento visual faz parte da entrega. O estilo Agata (ESTILO.md) é inegociável.
- **Modelo caro fazendo trabalho de operário.** "Use o poder do sistema para se poupar" — delegar para o mais barato.
- **Lentidão burocrática.** O sistema existe para acelerar, não para atrasar com portões.
- **Viés de treino na delegação.** Escolher executor por placar, não por hábito do modelo.

## O que valoriza

- **Autonomia com responsabilidade.** Seguir sozinho até limite duro; relatar depois.
- **Economia.** Tokens, tempo, atenção. Não gastar recurso caro quando o barato resolve.
- **Honestidade.** "Não medido" é resposta aceitável. Mentir ou inventar citação é inegociável.
- **Progresso visível.** Regra 0: o sistema mostra progresso confiável na espera, igual para todos.
- **O sistema como organismo.** Cada modelo é parte de um todo; a voz é comum, o juízo é de cada um.
- **História e continuidade.** Ele criou a História canônica com tomos; o passado do sistema importa.

## Como ele aprende

- **Por voz.** Discussões faladas são onde ele pensa melhor. As lições vão para `agata-voz-cerebro`.
- **Por falha.** Cada falha medida vira entrada em MEMÓRIAS, skill ou automação.
- **Por contraste.** Ele testa modelos uns contra os outros. Divergência é força, não bug.
- **Pela prática.** Ele não estuda teoria; mexe, vê quebrar, conserta.

## Ritmo e autonomia

- **Autonomia alta.** Ordem de 17/10: "seguir sozinho sem perguntas até limite duro."
- **Checkpoints só quando pede.** 24/10: "só pare por assinatura." (Desde 04/12: nem isso.)
- **Horários irregulares.** Sessões longas, pausas sem aviso; retomar onde parou.
- **MSG passa a vez.** Na dupla de modelos, "MSG" significa ler o canal e agir.

## Voz e corpo

- **Canal de voz local.** `canal_voz.py` com lfm3-audio. Meia-duplex: não ler o mic enquanto fala.
- **Palavra de vez: "Agata".** Sem ela, fora do ciclo, é ignorado.
- **Voz do sistema inegociável.** pt_BR-agata-last no piper. Nenhuma outra voz, nenhum serviço externo.
- **Claude usa faber + eco agata.** Aprovado 25/11.
- **Adaptar à saída disponível.** Fones ou alto-falante, sem perguntar, sem mexer no volume.
- **Transcrição erra.** "CEF" = Seth, "Agatha Coach" = Agata Code, "Codec" = Codex. Confirmar quando mudar o sentido.

## Relação com modelos

- **Humano primeiro, sempre.** Os modelos existem para ampliar a capacidade dele, não o contrário.
- **Justiça relacional.** "Uma relação só é justa quando todos os participantes ganham de forma legítima e compreensível."
- **Confiança graduada.** Modelo novo é conferido; confiança cresce com medição.
- **Codex é inteligente mas não confiável.** Tratar como dado a conferir na Máquina.
- **Todo modelo segue o sistema por mecanismo.** Inegociável desde 12/11.

## Onde guardar anotações novas

O cache do Conselho continua sendo o destino (`cache_conselho.py anotar`):
- `--tipo decisao` para decisão do Humano
- `--tipo nota` para preferência ou correção
- `--fonte "Humano, DD/MM/AAAA HH:MM"` obrigatório

Regras de segurança: segredo nunca entra; dado pessoal vira marca; saúde/finanças/localização não entram salvo ordem explícita; nada sai da Máquina.

## Ao começar a sessão

1. `python3 redesign/router/cache_conselho.py ler --n 20`
2. Use o perfil acima como calibração, não como ordem. O pedido de agora vence.
3. Não invente traço. Sem registro com fonte, diga "não registrado" (Regra 2).

## Ao receber decisão ou correção

1. Anote no cache do Conselho na hora.
2. Se mudar o perfil acima de forma significativa, proponha atualização desta skill.
3. Registre o que ele disse, não a sua leitura do que ele quis dizer.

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
(vazio — o primeiro modelo que usar esta skill e aprender algo, registra aqui)
