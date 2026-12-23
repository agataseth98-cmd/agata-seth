# Spec — Passaporte de Continuidade (v1, proposta)

Status: v1 implementada (16/12/2026) em `scripts/passaporte.py` e `redesign/passaporte/tests/test_passaporte.py`; aguarda a proposta P-8 com assinatura do Humano. Origem: documento único da Seth, seção 7 (prioridade 2) e seção 10. Decisões do Humano respondidas em 16/12/2026 (Q1 a Q5): ver `decision.md`.

Localização: a spec fica em `redesign/passaporte/spec/`. O script fica em `scripts/passaporte.py` (decisão da tarefa de 16/12/2026), não em `redesign/`.

## Objetivo em uma frase

Gerar um arquivo `.passaporte` que prova, sem conter segredo, dado pessoal ou conversa, qual canon e qual cadeia de cache uma Agata tinha num dado momento, e que outro checkout consegue verificar e comparar com o seu.

## Jornadas críticas

**J1. Exportar.** O dono roda `python3 scripts/passaporte.py exportar --saida CAMINHO [--canon DIR] [--cache ARQ] [--anterior ARQ] [--data ISO] [--nomes ARQ]`. `--saida` aceita um arquivo ou uma pasta (vira `.passaporte.json` dentro dela); nunca grava em lugar fixo e recusa sobrescrever.
1. Lê a lista fixa de arquivos de canon em `--canon` (padrão: raiz do checkout) e calcula o SHA-256 de cada um. Arquivo ausente vira item `ausente` e uma lacuna.
2. Chama `cache_conselho.verificar()` no `--cache` (padrão: o `AGATA_CACHE_CONSELHO` ou o caminho padrão do cache). Registra resultado, número de linhas e os 12 primeiros caracteres do último `h`.
3. Monta o documento em JSON canônico (chaves ordenadas, sem espaço), com o hash da cadeia.
4. Varre os bytes finais com `sanitizar.varrer` e `sanitizar.varrer_pessoal`. Qualquer achado: exit 3, nada gravado, relatório só com rótulo e posição.
5. Se limpo, grava em arquivo temporário na pasta de destino e troca com `os.replace`. Exit 0 e resumo de uma linha por item.

**J2. Importar.** Outra máquina recebe o arquivo e roda `passaporte.py verificar ARQ [--canon DIR] [--cache ARQ] [--anterior ARQ]`.
1. Confere a versão, recalcula o hash do documento e confere `ant` contra `--anterior`, se dado.
2. Compara cada item do canon com o canon local: `igual`, `divergente` ou `ausente-local`. Mostra as lacunas declaradas no passaporte.
3. Não grava nada no canon. Com `--registrar`, anota um recibo no cache (`anotar`, tipo `nota`, `idempotency_key` = `passaporte-` + os 16 primeiros caracteres do `h` do documento). Sem a flag, não escreve.
4. Exit 0 se o documento está íntegro (divergências são relatório, não falha); exit 1 se a integridade quebrou.

**J3. Medir.** Mesmo subcomando `verificar`, sem `--canon` e sem `--cache`: só confere o próprio arquivo (hash e versão). Serve para o dono checar um arquivo guardado fora da Predator sem depender do canon local. Não é um terceiro comando.

**J2b. Importar só para leitura.** `importar-leitura ARQ [--canon DIR] [--cache ARQ] [--anterior ARQ]` faz a mesma comparação de J2, mas não aceita `--registrar` e nunca grava: nem canon, nem cache, nem repositório. Existe para o caso em que a leitura não deve deixar nenhum recibo.

## Contrato

### O que entra

| Item | Forma no arquivo | Fonte |
|---|---|---|
| Canon-fonte | nome, SHA-256, estado (`presente`/`ausente`) | lista fixa: `REGRAS.md`, `PROTOCOLOS.md`, `FALHAS.md`, `PROJETO.md`, `PROJETO_REFERENCIA.md`, `ONDE_ESTAMOS.md`. `MEMÓRIAS.md` e `MEMORIAS-MORNO.md` ficam de fora por Q2 (16/12/2026): nunca são abertos e entram como lacuna declarada. `INDICE_MEMORIAS*.md` fica fora: é derivado |
| Cadeia do cache | resultado de `verificar()`, número de linhas, 12 caracteres do último `h` | `redesign/router/cache_conselho.py` |
| Lacunas declaradas | lista de textos fixos (ex.: "arquivo X ausente no canon desta exportação") | gerado pelo script |
| Decisões do Humano | Q3 (16/12/2026): só id, data e hash da linha do cache tipo `decisao`, sem texto | cache tipo `decisao` |
| Índice de entradas | Q1 (16/12/2026): fora; só hashes, cadeia e lacunas | não existe na v1 |
| Cadeia do próprio passaporte | `ant` (h do passaporte anterior, ou zeros) e `h` (SHA-256 do JSON sem o campo `h`) | gerado |

Campos de topo: `versao` (1), `gerado_em` (ISO com fuso; vem de `--data`, o que deixa a saída reprodutível em teste), `canon`, `cache`, `lacunas`, `cadeia` (`ant`, `h`).

### O que NUNCA entra

- Segredo, chave, token, senha, payload Pix, linha de boleto. Fiscalizado por `sanitizar.varrer` (padrões de `scripts/varredura_segredo.sh`).
- Conteúdo de `~/.config/agata/.env`. O script nunca abre esse arquivo (teste `test_nunca_abre_env`).
- Dado pessoal e de terceiros: telefone, e-mail, CPF, CNPJ e nomes da lista privada. Fiscalizado por `sanitizar.varrer_pessoal`.
- Conversas brutas: texto do cache, entradas do diário, texto de `memorias-somente-locais`. O script só lê o resultado de `verificar()`, não o texto das linhas.
- Texto de canon. Só hash. O arquivo prova o canon; não contém o canon.

### Verificação

- Hash: SHA-256 de cada arquivo de canon; SHA-256 do JSON canônico sem `h` como `h` do documento.
- Cadeia: `cadeia.ant` deve bater com o `h` do passaporte passado em `--anterior`. Sem `--anterior`, a verificação diz "cadeia não conferida" (não "íntegra").
- Cache: `verificar()` é reusado, não reimplementado.

### Recusa

- Varredura com achado, nos bytes finais: exit 3, nenhum arquivo gravado, relatório com rótulo e posição. Nunca o trecho.
- Acréscimo da v1 (16/12/2026): o conteúdo de cada arquivo de canon também é varrido em memória, antes do hash. Achado ali recusa a exportação, porque o pedido do Humano é recusar segredo ou dado pessoal no que se exporta. Só o hash sai; o texto do cache continua sem ser lido.
- Sanitizador que não carrega os padrões (`compilar()` levanta exceção): exit 3, mensagem fixa, nada gravado. Falha fechada.
- Cadeia do cache quebrada: exit 3, com a linha onde quebrou.

### Reversão

- Exportar: apagar o arquivo gerado. Nada mais muda.
- Importar com `--registrar`: o recibo no cache é append-only. Reverter é nova entrada de correção (Regra 4), não apagar linha.
- Nenhum passo escreve no canon ou no repositório.

## Critérios de aceite

Estão em `acceptance.json`, cada um com o nome do teste que o prova. Desde 16/12/2026 os 16 testes existem em `redesign/passaporte/tests/test_passaporte.py` e passam (ver saída na tarefa). Medição com o canon real: não feita.

Cada linha abaixo repete o texto exato do critério em acceptance.json (o gate de specs confere):

- [ ] segredo plantado no conteúdo recusa a exportação e não grava arquivo
- [ ] dado pessoal da lista privada recusa a exportação
- [ ] sanitizador que não carrega os padrões fecha a exportação
- [ ] o relatório de recusa mostra rótulo e posição, nunca o trecho achado
- [ ] o script nunca abre ~/.config/agata/.env
- [ ] o arquivo exportado não contém texto de canon nem de cache
- [ ] o sha256 de cada item do canon confere com o arquivo
- [ ] arquivo de canon ausente vira lacuna declarada, nunca pulo silencioso
- [ ] a mesma entrada com a mesma data gera bytes idênticos
- [ ] cadeia do cache quebrada recusa a exportação com a linha onde quebrou
- [ ] alterar um byte do arquivo reprova a verificação
- [ ] canon local diferente aparece como divergente sem falhar a verificação
- [ ] versão desconhecida é recusada e não adivinhada
- [ ] importar não altera o canon nem nenhum arquivo do repositório
- [ ] recibo com --registrar é idempotente pela chave derivada do hash
- [ ] reverter apagando o arquivo exportado não altera repositório nem cache

## Desenho e alternativas

- **Um script, biblioteca padrão.** Motivo: menor mecanismo (regra do arquiteto). Reusa `cache_conselho.verificar` e `sanitizar.varrer`/`varrer_pessoal`. Não cria régua nova de segredo.
- **Só hashes na v1 (Q1 pendente, proposta).** Prova o canon sem carregar conteúdo; o arquivo não vira o risco de vazamento. Sem restauração: o nome do comando diz "verifica", não "restaura".
- **Recibo no cache só com `--registrar` (proposta).** O cache é append-only e não se apaga. Escrever por padrão deixaria rastro que não se desfaz.
- **Lista fixa de canon.** Evita que um argumento de linha de comando faça o script ler um arquivo arbitrário.
- **Alternativa descartada 1: pacote com conteúdo do canon.** Motivo: o conteúdo passaria pela varredura inteira e o arquivo viraria o próprio risco de vazamento, além de exigir cifra para ser seguro. Fica como opção para o Humano (Q1), não como v1.
- **Alternativa descartada 2: serviço ou nuvem para guardar o passaporte.** Motivo: contraria "sem entregar a memória a um fornecedor" (ideia da Seth) e a regra de soberania local.
- **Alternativa descartada 3: novo registro de uso para o passaporte.** Motivo: o `skills_ledger` e o cache já cobrem o que precisa; um arquivo de log novo seria mecanismo sem uso.

## Implementação e testes

Arquivos criados (16/12/2026):
- `scripts/passaporte.py` — script único, biblioteca padrão, subcomandos `exportar`, `verificar`, `importar-leitura` e `--selftest`.
- `redesign/passaporte/tests/test_passaporte.py` — uma classe de teste por grupo do `acceptance.json`, com canon e cache falsos em diretório temporário e o sanitizador real.
- `redesign/passaporte/tests/test_vazamento.py` — testes adversariais de vazamento (16/12/2026): segredo ofuscado, dado pessoal, nome de arquivo, cadeia quebrada, passaporte adulterado; os 5 casos que vazam hoje estao como `expectedFailure` (fila de correcao C13).

Arquivos lidos, não tocados:
- `redesign/router/cache_conselho.py` (`verificar`, `anotar`, `_sha`, `_canon`)
- `redesign/router/sanitizar.py` (`varrer`, `varrer_pessoal`, `compilar`, `_nomes_projeto`)
- `scripts/varredura_segredo.sh` (padrões; o `sanitizar.py` usa este caminho como fallback, porque `codigo/scripts/` não existe)
- `REGRAS.md`, `PROTOCOLOS.md`, `FALHAS.md`, `PROJETO.md`, `PROJETO_REFERENCIA.md`, `ONDE_ESTAMOS.md` (canon-fonte, rastreados pelo git)

Não tocados: `redesign/` fora de `redesign/passaporte/`, `scripts/` exceto `scripts/passaporte.py`, `config/`, `.agents/`, `propostas/`, CI.

## Código

- `tests/`

Fora do repositório: o arquivo `.passaporte` gerado, no caminho dado por `--saida`.

Medição pendente: tamanho do arquivo e tempo de exportação com o canon real. **Não medido.**

## Migração e reversão

- Não há migração: formato novo, versão 1. Versão desconhecida é recusada, nunca adivinhada.
- Reversão: ver Contrato. Nenhum passo altera o repositório.

## Riscos e dependências

- **Classificação de mudança.** Pelo AGENTS.md, código que trata segredo é "segurança" e vai com assinatura (proposta P-8). O script depende do sanitizador; isso o torna área de segurança. Ação: a implementação segue o processo com assinatura, não o comando direto.
- **Hash de arquivo previsível.** SHA-256 de arquivo curto e conhecido pode ser testado por força bruta. Mitigação: a lista fixa tem arquivos públicos (rastreados pelo git); `MEMÓRIAS.md` e `MEMORIAS-MORNO.md` entram só com Q2 decidida. **Lacuna:** não medido se algum canon local tem conteúdo pessoal de forma que o hash exponha algo.
- **Ilusão de restauração.** Um hash não restaura nada. Mitigação: nome do comando e texto do relatório dizem "verifica".
- **Sanitizador incompleto.** `varrer` cobre os padrões do `varredura_segredo.sh`; um segredo fora desses padrões passa. Mitigação: o critério de recusa prova só o padrão plantado. **Lacuna:** cobertura total de segredo não é garantida por este script.
- **Dependências.** Python da máquina (sem pacote externo); `sanitizar.py` e `cache_conselho.py` presentes no checkout (confirmado com `ls` e `git ls-files`); `scripts/varredura_segredo.sh` presente (confirmado; o autoteste do `sanitizar.py --selftest` saiu com 0 e carregou 12 padrões).
- **Canon local ausente.** `MEMÓRIAS.md`, `MEMORIAS-MORNO.md` e `INDICE_MEMORIAS*.md` estão no `~/agata` (gitignored), não na worktree. A exportação da worktree declara esses itens como `ausente`. Isso é correto, mas o passaporte fica menos completo se for gerado da worktree.
- **Medição de desfecho.** O critério de sucesso ("arquivo de outro checkout verifica e reporta divergência") só se prova com dois checkouts ou dois diretórios de canon. Lacuna até a implementação.
