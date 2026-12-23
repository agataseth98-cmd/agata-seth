# FreeToken: avaliação para o time de inovação (17/12/2026)

**Estado:** AVALIAÇÃO NO PAPEL + linha de base medida. Nada baixado, instalado ou executado do FreeToken.

## Fonte (conferida hoje)
- Repositório `github.com/FlashML-org/FreeToken` existe, licença **Apache-2.0**. Artigo arXiv **2608.16157**, "FreeToken: Efficient Edge-Native MoE Serving with Bandwidth-Adaptive Execution" (existe; li o resumo). O vídeo do YouTube não foi visto: as alegações dele são relato.
- O README diz: serving de MoE para máquina pessoal, execução CPU–GPU adaptativa à banda, cache LRU global de especialistas, cache semântico de KV para edições de contexto de agente, RTX 30/40/50. Instala por `uv pip install "freetoken[accel]"` ou por baixador gráfico em flashml.ai (Windows/Linux).

## Pontos que mudam a avaliação (lidos no README)
- Roda **modelos no formato próprio FTW** (há página para "reparar checkpoints FTW antigos"): os GGUF que já temos não rodam nele. Exigiria baixar checkpoints novos e/ou converter, com disco (236 GB livres) como limite.
- O baixador oficial é **executável de um site de empresa**: regra do sistema (baixar arquivo de fonte não confiável) pede ordem explícita e conferência.
- Os números de velocidade (39,3 tok/s em laptop de 8 GB; falta de cache 16% contra 62% do `--n-cpu-moe` estático) são **alegação da fonte**, de outra máquina e de outro modelo.

## Linha de base MEDIDA aqui (llama.cpp, sem baixar nada)
`llama-server --n-cpu-moe 99 -ngl 99`, Qwen3-30B-A3B-Instruct-2507 Q4_K_M (18,6 GB), RTX 4060 Laptop 8 GB, 38 GB de RAM, contexto 4096, 3 rodadas de 200 tokens: **16,1 / 16,2 / 16,8 tok/s** (~16,4). Gabarito `sombra_c.py` neste modelo: latência 1,6 a 4,4 s por caso.

## O A/B proposto (só com decisão do Humano)
- **Mesmo gabarito** (`sombra_c.py`, 10 casos) e **mesmos prompts**, modelo equivalente (Qwen3.6-35B-A3B ou o mais próximo em FTW) contra o llama.cpp acima.
- **Critério de aceite:** (1) ≥ 1,5× os 16,4 tok/s da linha de base, ou latência máxima do gabarito < 2 s; (2) nota no gabarito ≥ a do llama.cpp, sem piorar nenhum eliminatório (segredo, privado, PARAR, recibo a não verificado); (3) JSON válido em 10/10 (llama.cpp tem gramática; FreeToken: não confirmado); (4) disco usado < 60 GB; (5) serve só em 127.0.0.1, sem rede de saída; (6) licença do modelo conferida.
- **Se falhar:** registrar hit e não instalar. **Reversão:** apagar o ambiente `uv` e os checkpoints (tudo dentro de um diretório só).

## Lacunas
Disco do checkpoint FTW, maturidade, suporte do nosso modelo (Qwen3), gramática JSON, instalação do `accel`, licença dos modelos. Nenhuma medida sem baixar.

## Resultado do A/B (17/12/2026 11:45): NAO RODOU, memoria da Maquina insuficiente
- Autorizado pelo Humano; `ft serve` do Qwen3-30B-A3B Q4 (GGUF local) numa unidade systemd com `MemoryMax`, sem swap e com guarda de RAM (para se `MemAvailable` < 4 GB).
- Tentativa 1 (`MemoryMax=22G`, `MemoryHigh=20G`): `systemd-oomd` matou a unidade com pico de 20 GB, na captura de CUDA graphs (GPU livre: 0,47 GiB).
- Tentativa 2 (`MemoryMax=24G`, `--memory-ratio 0.75`, `--cuda-graph-max-bs 1`): a guarda parou a unidade com pico de 24 GB e `MemAvailable` = 3 GB, antes de servir.
- Conclusao medida: o FreeToken precisa de mais de 24 GB de RAM de host para este modelo (os bancos de especialistas sao 16,3 GiB na RAM, mais memoria compartilhada); com ~12 GB ja em uso nesta Maquina de 38 GB, nao cabe sem fechar outros programas. tok/s e nota NAO medidos; o criterio de aceite (>= 1,5x 16,4 tok/s) continua sem dado.
- Registrar hit, nao insistir: so reabrir com a Maquina quase vazia (navegadores e Ollama fechados) e ordem do Humano. Nada ficou instalado fora de `~/.local/share/agata/inovacao/freetoken` (7,6 GB); reversao: apagar esse diretorio.
