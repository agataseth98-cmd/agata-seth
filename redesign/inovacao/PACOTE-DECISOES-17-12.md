# Pacote de decisoes do Humano (17/12/2026), para a Seth traduzir. Cada uma: opcoes, ganho, risco, recomendacao e comando. Nada abaixo foi aplicado.

## 1. Portao de avaliacao antes de mudar prompt (P-29) | fila c0e6406eb8
- A) Nao fazer. Ganho: zero mudanca. Risco: mudar prompt/doutrina sem prova segue possivel (so a disciplina segura).
- B) P-29 como AVISO no pre-commit (arquivo de prompt -> gabarito em config/gabaritos.json; sem 'gabarito: X/N' na mensagem, avisa). Ganho: lembra e deixa rastro, nunca bloqueia. Risco: mexe no pre-commit de todos os commits (assinatura, pois e controle).
- C) P-29 como FALHA. Ganho: obriga. Risco: trava commit de quem nao tem o gabarito (inclusive eu).
- RECOMENDO B. Comando: sera um par .diff/APROVADO quando voce disser B; hash so existe depois de eu gerar o .diff.

## 2. Prompt endurecido contra injecao no classificador vivo do vigia | sem item
- A) Manter so na medicao. Ganho: nada muda. Risco: o qwen3-30b (se for usado no vigia) obedece 1 de 20 injecoes.
- B) Aplicar o endurecido ao prompt do vigia. Ganho: 20/20 nos 3 modelos de texto medidos. Risco: o gabarito de 20 casos e pequeno; pode mudar a classificacao dos recados (nao medi o efeito na concordancia da sombra).
- RECOMENDO B so depois de medir a concordancia da sombra com o endurecido (eu faco, sem ligar nada). Seth diz que aplicar so na sombra e decisao trivial do sistema.

## 3. NOMAD etapa 2: baixar UM arquivo ZIM | fila d2cc22e17a
- A) Nao baixar. Ganho: zero disco. Risco: Alexandria sem acervo de referencia.
- B) Baixar 1 ZIM pequeno e subir kiwix-serve em 127.0.0.1 atras do painel. Ganho: biblioteca offline. Risco: disco (nao medido; 230 GB livres), licenca do ZIM (nao conferida), 1 servico a mais.
- RECOMENDO adiar: o recall mostrou que o gargalo e a busca (sentido 50%, grep 60%, uniao 80%), nao falta de acervo. Antes: hibrido sentido+lexico (sem baixar nada).

## 4. Liberar o qwen3-30b em tarefa-factual | fila afce1e7d87
- A) Manter impedido. B) Liberar agora (5/5 no gabarito novo). C) Esperar a rodada dura (3 rodadas, outro conjunto), que eu faco antes.
- RECOMENDO C. Comando depois da rodada: python3 scripts/impedimentos.py liberar --modelo qwen3-30b-a3b-64k:latest --funcao tarefa-factual --gabarito 5/5 --prova scripts/gabarito_factual.py

## 5. RBAC por pessoa: quem e 'membro' | fila 2e0c8141fc
- Desenho em AUDITORIA-7-PASSOS.md (dono/membro/convidado, token por pessoa, aplicado no painel e no gateway). Precisa de voce: nomes ou numero de pessoas que entram e o que entra no vault publico.
- RECOMENDO nao ativar nada ate a "galera" ter nome; o desenho fica pronto.

## 6. Texto dos aprendizados para a Seth | fila d101633f29
- A) So indice (hoje). B) Texto marcado publico. C) Texto de tudo (egresso a nuvem). RECOMENDO B quando houver marca 'publico' nas skills; C nao.

## 7. Acordar a Seth sozinha | fila d2ec9caa82, e03262d945, 1a7171f76e, 6d6364cc8d
- A) Seth acorda por script (risco de bloqueio do numero e sessao do WhatsApp Web como segredo). B) So voce a toca pelo WhatsApp (hoje; o vigia avisa no desktop). C) Um modelo por API no papel dela (sombra medida: nenhum candidato passou o gabarito de 10 casos).
- RECOMENDO manter B.
