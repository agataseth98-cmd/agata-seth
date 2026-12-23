# Decisões do Humano — Passaporte de Continuidade

Status: **respondidas em 16/12/2026** (aceitas as recomendações do arquiteto; Q5 resolvida pela fala do Humano). Este arquivo registra as respostas; a spec em `spec.md` foi ajustada só onde estava em conflito.

Limite de cinco perguntas, de múltipla escolha, como manda o ciclo do time.

## Q1. Conteúdo do passaporte

Pergunta: o que o arquivo carrega além de hashes?
- (a) Só hashes do canon, cadeia do cache e lacunas. **Proposta do arquiteto (v1).** Prova, não restaura.
- (b) Hashes mais índice de entradas (número, data e hash de cada linha; sem texto).
- (c) Pacote com o texto do canon. Restaura, mas exige cifra e passa pela varredura inteira. Fica para depois.

Resposta (16/12/2026): **(a)**. Só hashes do canon, cadeia do cache e lacunas, sem texto.

## Q2. Arquivos locais de memória (`MEMÓRIAS.md`, `MEMORIAS-MORNO.md`)

Estão no `~/agata`, fora do git (gitignored), e podem ter dado pessoal. Pergunta: como tratar?
- (a) Excluir e declarar como lacuna. **Proposta do arquiteto.**
- (b) Entrar só como hash, sem índice.
- (c) Decidir caso a caso, a cada exportação.

Resposta (16/12/2026): **(a)**. `MEMÓRIAS.md` e `MEMORIAS-MORNO.md` ficam de fora e são declarados como lacuna. O script nem abre esses arquivos.

## Q3. Decisões do Humano dentro do passaporte

Pergunta: como as decisões do Humano entram?
- (a) Só id, data e hash da linha; o texto fica de fora. **Proposta do arquiteto.**
- (b) Texto curado, escolhido pelo Humano antes de cada exportação.
- (c) Não entram.

Resposta (16/12/2026): **(a)**. Entram só id, data e hash da linha do cache tipo `decisao`, sem texto.

## Q4. Assinatura do arquivo e do script

Pergunta: o passaporte e o script são assinados?
- (a) Não na v1: o script vai como proposta P-8 com assinatura (classificação "segurança"), e o arquivo gerado não é assinado. **Proposta do arquiteto.**
- (b) O arquivo gerado é assinado com a chave de aprovação já existente no host (caminho em `~/.config/agata`, não lido por esta spec).
- (c) Outra forma de assinatura, a indicar.

Resposta (16/12/2026): **(a)**. O script é proposta P-8 com assinatura do Humano. O arquivo gerado não é assinado.

## Q5. Onde guardar o backup fora da Predator

Pergunta: qual destino do arquivo `.passaporte`?
- (a) Mídia removível guardada fora de casa.
- (b) Disco externo ligado a outra máquina da tailnet.
- (c) Outra máquina, a indicar.

Resposta (16/12/2026): **(a), mídia removível**: disco externo ou pendrive fora da Predator, com o hash conferido por `verificar`. O script só grava no caminho dado por `--saida`, não copia sozinho para lugar nenhum, e não escolhe destino.
