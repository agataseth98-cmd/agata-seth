# Auditoria de espaço: o que é reconstruível (17/12/2026, só leitura; NADA foi apagado)
Item da fila `melhoria:auditoria-estrutura-espaco` (recado 2236). Disco 950 GB, 721 GB usados (77%), 227 GB livres: **não há urgência**; isto é para o Humano decidir com números.
Critério de classe: **R** = reconstruível por download público (custo: banda e tempo, nenhum dado perdido); **D** = derivado, reconstruível rodando o sistema (custo: computação); **U** = único, sem cópia por download (perder é perder); **?** = origem não verificada; **H** = do Humano, fora do Agata (não classifico, só informo).

| Pasta | GB | Classe | Evidência (medida hoje) | Se apagar |
|---|---|---|---|---|
| `~/.local/share/ollama` blobs não referenciados | 22,9 | R/lixo | 104,3 GB de blobs, 81,5 referenciados por manifesto, 22,9 por nenhum | nada usa; é resto de modelo removido |
| `~/.cache/agata/models/*.gguf` (nemotron 24, qwen3-coder 18, qwen3-30b 18, gpt-oss 12) | 72 | R | 3 unidades `llamacpp-*` são `static` e `inactive`; nenhuma habilitada | rebaixar ao ligar; some a opção llama.cpp |
| qwen3-30b em DOIS lugares | 18 | R | gguf em `models/` (18 G) e `qwen3-30b-a3b-64k` no ollama (18,6 G); mesmo modelo, igualdade de hash NÃO conferida | um dos dois é redundante |
| ollama `flint` + `glm-4.7-flash` | 41,9 | R | manifestos de 08/12; citados só em `gratuitos_omniroute.json` e fichas de rota, sem unidade que os carregue; uso real NÃO medido | rebaixar sob demanda |
| `~/.local/share/agata-laya/modelos` (roteador-v1, v2, candidato) | 3,8 | **U** | treinados localmente (Laya); 3 versões de 1,3 G | perde o histórico de treino |
| `~/.local/share/agata/nova-versao` (Alexandria 15 G) | 17 | D | derivado do corpus; reindexa pelo post-commit | custo de reindexar |
| `~/.local/share/agata/inovacao` (FreeToken 7,6 G) | 7,6 | D | dados de A/B do FreeToken | refazer o A/B |
| `~/.cache/agata/ollaya` / `relay-profile` / `openvino` | 7,5 / 1,2 / 0,85 | D | caches | recriados |
| `~/agata/redesign/igpu/.venv` | 1,6 | R | ambiente virtual | recria com requisitos |
| `~/agata-arquivo` (oot-cache-backup 6,2; modelos-removidos-20261215 2,4; fase-2026-11 1,4) | 14 | U/? | arquivo histórico; conteúdo não reaberto | perde histórico |
| `ollama lumi-4b`, `rlm-qwen3-8b-teste` | 7,8 | ? | origem (ajuste fino próprio ou público) NÃO verificada | pode ser único |
| `~/.local/share/Trash` (jogos Aurora 21 G + zip 16 G) | 39 | H | Lixeira do Humano | só ele esvazia |
| `~/.local/share/Steam` 210, `~/Games` 100, `~/Downloads` 21 | 331 | H | jogos e downloads | fora do Agata |

## Leitura
- O CÓDIGO é pequeno (`~/agata` 3,7 G com 17 worktrees; `.git` 114 MB). O peso é modelo.
- Ganho certo e sem risco: **22,9 GB** de blobs órfãos do ollama. Ganho provável: o duplicado qwen3-30b (18 G, falta conferir hash). Ganho por decisão: ggufs do llama.cpp (72 G) e `flint`/`glm` (42 G), todos reconstruíveis, mas sem uso medido. Lixeira (39 G) é do Humano.
- Total reconstruível por download sem perda: ~**155 GB**, contra 227 GB livres hoje.
- LACUNAS: não medi uso real (último acesso por programa) dos modelos; não conferi hash do qwen3-30b; não classifiquei `lumi-4b` e `rlm-qwen3-8b-teste`; o backup do HD está desconectado agora, então "U" não tem cópia verificada nesta hora.

## Execução e correção (17/12/2026, ordem do Humano: "sim, com certeza, oficialize isso")
- `scripts/limpar_ollama_orfaos.py` é o método OFICIAL de limpar blobs órfãos do ollama (dry-run por padrão; `--executar` apaga). Recusa com download recente (`*-partial` com menos de 24 h) ou manifesto ilegível; ignora blobs com menos de 1 h; relê os manifestos antes de apagar.
- Executado: 39 blobs, **22,85 GB aparentes** apagados (36 eram `*-partial` abandonados de 08/12). Depois: `ollama list` ok e a sonda de função do ollama passa (2+3=5); segunda passada: 0 órfãos.
- **CORREÇÃO da minha estimativa:** os 22,9 GB eram tamanho APARENTE; parte dos parciais é esparsa. O livre do disco subiu de 227 G para 237 G (**~10 GB reais**), não 22,9. Medi com `df`, depois de esperar o btrfs liberar.
- Os demais itens da tabela (ggufs, flint/glm, duplicado) seguem sem decisão e sem apagar.

## Hash do qwen3-30b (17/12/2026, medido a pedido do Humano)
- `models/Qwen3-30B-A3B-Instruct-2507-Q4_K_M.gguf`: sha256 `6c997b8a…`, 18 556 686 752 bytes.
- ollama `qwen3-30b-a3b-64k` (camada modelo): sha256 `141671e6…` (o próprio blob confere com o nome), os MESMOS 18 556 686 752 bytes.
- **Não são idênticos:** `cmp` acha 330 bytes diferentes, a partir do byte 5 933 581 (região de metadados do GGUF, não dos pesos; a posição é inferência, não li o cabeçalho). Inodes diferentes, sem compartilhamento: são 2 cópias completas.
- Conclusão: **quase duplicata, não duplicata exata**. Provavelmente os mesmos pesos com metadado ajustado (o sufixo `-64k` sugere contexto). Apagar um deles é seguro quanto aos dados só se o consumidor do outro aceitar o metadado dele; isso NÃO foi testado.

## Origem de lumi-4b e rlm-qwen3-8b-teste + CORREÇÃO sobre qual ollama (17/12/2026, a pedido do Humano)
**Origem (metadado do GGUF + `models/RECONSTRUCAO.md`):**
- **lumi-4b: R (reconstruível).** Conversão de terceiros (HyperScale) do `ceia-br/lumi-4b`; o `general.name` do arquivo é a revisão `1c8928e1`, igual à que `RECONSTRUCAO.md` registra; família nemotron_h, 4,0 B, Q4_K_M; há URL de download e cópia local em `~/.cache/agata/models/lumi-4b` (2,7 G): as duas cópias do mesmo modelo. Não foi ajuste nosso.
- **rlm-qwen3-8b-teste: U (única cópia conhecida).** GGUF "Rlm Qwen3 8b v0.1" (MIT, base Qwen3 8B), ajuste de terceiros, mas `RECONSTRUCAO.md` e `modelos-padrao.md` dizem que depende de um GGUF **privado local**, sem URL registrada. O arquivo de origem em `memoria/missoes/rlm-3caminhos/modelo/` **não existe mais** (a pasta tem só 4,1 MB). A única cópia que achei é o blob de 5,03 GB no armazém do usuário (`sha256-c3b6bfbc…`, 20/08). A ficha da Capivara recomenda REMOVER (sem uso comprovado). **Não apagar o armazém do usuário sem decidir isso.**

**CORREÇÃO importante (erro meu na verificação de hoje cedo):** há DOIS armazéns do ollama.
- O servidor em execução é um serviço de SISTEMA (usuário `ollama`, porta 11434) e usa `/usr/share/ollama/.ollama/models`, **ilegível para mim**; ele serve só 5 modelos (lfm3-audio, lfm3-vl, qwen3-30b-a3b-64k, qwen3.5-9b-64k, nomic-embed-text).
- Os 22,85 GB que apaguei estavam no armazém do USUÁRIO (`~/.local/share/ollama`, 12 modelos, 76 GB agora), que nenhum servidor lê agora. A limpeza foi segura (eram órfãos pelos manifestos DESSE armazém, e conferi que os 12 manifestos têm todos os blobs), mas a conferência "ollama list ok + sonda passa" que fiz depois NÃO provava nada sobre o armazém limpo: ela falou com o outro servidor.
- Consequência para a tabela: `flint` e `glm-4.7-flash` (42 G) e o qwen3-30b "duplicado" estão no armazém do usuário; o qwen3-30b que o serviço usa pode ser uma terceira cópia dentro do armazém do sistema (não medi, sem permissão).
- `scripts/limpar_ollama_orfaos.py` tem o aviso no cabeçalho: o padrão é o armazém do usuário; o do sistema exige rodar como o usuário `ollama` com `--raiz`.
