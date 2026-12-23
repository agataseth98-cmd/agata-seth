# Brainstorm — Passaporte de Continuidade

Ideia da Seth (documento único, seção 7, prioridade 2): qualquer pessoa carrega a própria Agata entre modelos, máquinas e anos, provando regras, memória, decisões, lacunas e limites de compartilhamento, sem entregar a memória a um fornecedor.

Status: rascunho do arquiteto. Nada aqui é decisão. As escolhas que dependem do Humano estão em `decision.md` (Q1 a Q5), todas pendentes.

## Usuários

- **Dono da Agata** (o Humano): exporta a própria casa, guarda fora da Predator, confere depois de meses.
- **Outro modelo ou outra máquina** que vai continuar o trabalho: importa o passaporte, mede o que bate com o canon local e lê as lacunas declaradas.
- **Neófito** (futuro): primeiro contato com a Agata; o passaporte é o caminho para voltar sem perder a história. Fora do escopo da menor versão.
- **Revisor/crítico**: confere que o arquivo não contém segredo nem dado de terceiro, sem precisar abrir o conteúdo.

## Estado que muda

- Um arquivo novo, fora do repositório, com o caminho escolhido na exportação. É o único efeito colateral da exportação.
- A importação não muda o canon. Só pode anotar um recibo no cache do Conselho (append-only, por chave de idempotência).
- Nenhuma escrita em `redesign/`, `scripts/`, `config/` ou `.agents/` por causa do passaporte.

## Erros e concorrência

- **Segredo ou dado pessoal no conteúdo final:** recusa a exportação inteira. Não grava arquivo parcial. O relatório mostra só rótulo e posição, nunca o trecho.
- **Sanitizador indisponível** (padrões não carregam): falha fechada. Sem varredura, sem exportação.
- **Canon ausente** (ex.: `MEMÓRIAS.md` e `INDICE_MEMORIAS*.md` existem só na cópia local, gitignored): vira lacuna declarada no passaporte, nunca pulo silencioso.
- **Cache com cadeia quebrada:** exportação recusada, com a linha onde quebrou (saída de `cache_conselho.py verificar`).
- **Concorrência:** duas exportações ao mesmo tempo gravam em arquivo temporário na mesma pasta e trocam com `os.replace`. Sem trava global. O cache já tem trava própria (`flock`).
- **Arquivo do passaporte alterado depois:** `verificar` reprova pelo hash do próprio arquivo e pela cadeia interna.

## Migração

- Não há dado antigo a migrar. É formato novo, versão 1, com campo de versão no topo.
- Formato futuro (v2) entra por campo de versão; verificador v1 recusa versão desconhecida, sem tentar adivinhar.

## Observabilidade

- Saída do `verificar`: uma linha por item (canon, cache, manifesto) com `igual`, `divergente`, `ausente` ou `íntegro`/`quebrado`. Sem texto de conversa.
- Contagem de entradas do cache e último hash (12 caracteres), igual ao que o `cache_conselho.py` já mostra.
- Nenhum log novo. Se for preciso registrar uso, vale o `skills_ledger` já existente, não um arquivo novo.

## Reversão

- Exportação: apagar o arquivo gerado. Repositório e cache ficam como estavam.
- Importação: o recibo no cache é append-only; não se apaga. Reverter é nova entrada de correção (Regra 4). Por isso a importação grava recibo só com flag explícita.
- Nenhum passo altera o canon; logo, não há restauração de canon a fazer.

## Sucesso

- Um arquivo gerado, sem segredo, que um segundo checkout verifica com `verificar` e reporta as divergências corretamente.
- Teste que prova que um segredo plantado no canon faz a exportação falhar.
- Medição de tamanho e tempo com o canon real: **não medido** até a implementação.

## Opções

1. **Só hashes (manifesto).** Prova que o canon é aquele, não o restaura. Menor risco de vazamento. Recomendada para a v1.
2. **Hashes + índice de entradas** (número, data, hash da linha; sem texto). Permite apontar "a entrada 1.242 existe e é esta", sem o conteúdo. Custo: mais linhas no arquivo.
3. **Pacote com conteúdo** (canon inteiro dentro do arquivo). Restaura de verdade, mas o conteúdo passa pela varredura inteira e o arquivo vira o próprio risco. Fica para depois, se o Humano pedir (Q2).
4. **Assinatura do arquivo** com a chave de aprovação já existente no host. Dá autoria; não dá sigilo. Depende de decisão (Q4).
5. **Serviço externo ou nuvem.** Descartado: contraria "sem entregar a memória a um fornecedor".

## Menor primeira versão

- Um script único, `passaporte.py`, só biblioteca padrão, com dois subcomandos: `exportar` e `verificar`.
- Conteúdo: versão, data, manifesto SHA-256 do canon que existir (lista fixa), lacunas declaradas, verificação da cadeia do cache (resultado, contagem, último hash), e um campo `cadeia` com o hash de cada bloco.
- Varredura: `varrer` e `varrer_pessoal` do `sanitizar.py` sobre os bytes finais antes de gravar.
- Testes: uma suíte com os critérios de `acceptance.json`.
- A importação é o próprio `verificar` aplicado a um arquivo de outra máquina. Sem subcomando novo.

## Reuso (menor mecanismo primeiro)

- Cadeia e hash: já existem em `redesign/router/cache_conselho.py` (`verificar()`, `_sha`, `_canon`). Reusar a função de verificação, não reimplementar a cadeia.
- Varredura: `redesign/router/sanitizar.py` (`varrer`, `varrer_pessoal`, `compilar`). Não criar outra régua.
- Recibo de importação: `cache_conselho.anotar` com `idempotency_key`. Não criar log novo.
- Pendente de medição: se `cache_conselho` aceita importar sem efeito colateral. Hoje, `anotar` grava; então só é chamado com flag.

## Riscos principais (detalhados em spec.md)

- Vazar pelo manifesto: hash de arquivo pequeno e previsível pode ser adivinhado. Mitigação: hash só de arquivos do canon público e de MEMÓRIAS com aviso; Q3 decide.
- Fingir restauração: um arquivo só com hash não restaura nada. Mitigação: o nome do comando e o relatório dizem "verifica", nunca "restaura".
- Sanitizador com padrões ausentes: falha fechada, testada.
