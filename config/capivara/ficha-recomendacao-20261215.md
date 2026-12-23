# Ficha de recomendação por capacidade — pesquisa de 15/12/2026

Fonte: 2 rodadas de WebSearch (agente haiku, 15/12/2026). LIMITE: só resumos de busca; nenhuma página aberta. Cifra = "citada no resumo", abrir a URL antes de decidir. NM = não medido/não encontrado. Nada aqui altera rota; é insumo para o registro `medido` da Capivara e para decisão do Humano.

## Local (Ollama + llama.cpp)
| Modelo | Params (total/ativos) | Contexto | Evidência | Nota | Decisão proposta |
|---|---|---|---|---|---|
| Qwen3-30B-A3B-Instruct-2507 | 30,5B/3,3B | 262K | MMLU-Pro 78,4; GPQA 70,4; AIME25 61,3 (HF card) | alta | manter (fundo local das filas, 831) |
| Qwen3.5-9B | 9B | 262K | GPQA Diamond 81,7 (card oficial) | alta | manter |
| Nemotron 3.5 Lightning 30B-A3B | ~30B/~3B | 1M | MMLU-Pro 81,94 (NVIDIA). PT-BR NÃO está nos idiomas oficiais | alta (EN) | manter sob vigilância; sem PT-BR para conversa da Seth |
| gpt-oss-20b | 20,9B/3,6B | 131K | AIME25 91,7 / GPQA 71,5 (esforço alto, OpenAI) | média | manter |
| Qwen3-Coder-30B-A3B | 30B/3B | 262K | sem benchmark achado | NM | manter até medir |
| Phi-4-mini-instruct | 3,8B | 128K | MMLU 67,3; MMLU multilíngue 49,3; card NVIDIA avisa de nomes de função inventados | média/baixa | REMOVER (fraco em PT-BR e em chamada de ferramenta; sem referência no código) |
| Qwen3-4B / Qwen3-8B | 4B/8B | 32K (131K YaRN) | sem benchmark; Qwen3.5-9B tem 262K e mesma faixa | NM; provável dominado | Qwen3-8B (rlm-qwen3-8b-teste): REMOVER; qwen3:4b: manter (14 refs em scripts) |
| LFM3 (1.7B, omni, audio, vl) | 1,7–2,2B | 32K–256K | só números do fabricante | NM | manter: frente 5 sentidos |
| lumi-4b | NM | 262K (agregador) | sem fonte oficial | NM | manter, sem rota; reavaliar |
| nomic-embed-text | 137M | 8K | MTEB 62,39 | alta p/ porte | manter |
| qwen3.5:9b (tag) | = qwen3.5-9b-64k (mesmo blob) | — | duplicata | — | REMOVER a tag (0 GB) |

## Nuvem (filas da Seth)
| Modelo | Status/sucessor (fonte) | Decisão proposta |
|---|---|---|
| Nemotron 3.5 Super VL 120B-A12B | ativo (HPCwire 15/10/2026) | manter (1º tier) |
| Nemotron 3 Ultra 550B-A55B | ativo, 1M | manter (pesado) |
| Nemotron 3.5 Bolt E4B | ativo, 64K, lançado ~23/10/2026 | manter (rápido/código) |
| Gemini 2.5 Flash | CONFLITO: desligamento 16/10/2026 no snapshot antigo; "sem data" no novo; relato de 404 em 09/07/2026 | verificar página oficial; candidato a sair |
| Gemini 3.1 Flash-Lite | sucedido por 3.5 Flash-Lite (doc Google) | candidato a sair das filas |
| Gemini 3.5 Flash-Lite | ativo, model card 07/2026 | manter |
| GLM-4.7-Flash | linha GLM-5.x existe; Flash sucessor não confirmado; endpoint free aparece desativado | candidato a sair (verificar) |
| Cohere North Mini Code (free) | ativo; sem JSON (response_format); benchmarks contraditórios | manter só em código |
| Poolside Laguna XS 2.1 (free) | ativo; Laguna S 2.1 é porte maior | manter |
| Ministral 14B / Codestral | sem API gratuita confirmada | fora das filas se não houver cota |
| ENTRAM em avaliação | Nemotron 3.5 Lightning (OpenRouter :free, 1M); Laguna S 2.1; GLM-5.3; Gemini 3.8 Flash (pago pelas fontes) | só após medir (benchmark próprio) |

Atenção: `openrouter/free` escolhe um modelo por requisição e pode cair em pago. PT-BR: nenhuma fonte avaliou nenhum modelo. Retenção/treino em plano gratuito: NM.

## Modelos citados pelo OpenCode (P-8 roteador-especializado-20261208) — fontes primárias abertas em 15/12/2026
O OpenCode atribuiu os números a "avaliação interna 08/12/2026"; não existe registro dessa avaliação (último benchmark: 19/11). Nenhum dos três está instalado (`ollama list`). Números abaixo vêm do card oficial; conferidos por 2ª leitura (curl) os de Flint e Inkling.
| Modelo | Fabricante / licença / data | Params (total/ativos) | Contexto | Números do card oficial [F] | Ollama (nome/tamanho) | Veredito sobre a afirmação do OpenCode |
|---|---|---|---|---|---|---|
| Inkling 2 Mini | Thinking Machines Lab, Apache 2.0, 20/11/2026 — thinkingmachines.ai/model-card/inkling-2-mini | 26,4B / 5,4B (3 passes) ou 3,4B (1 passe) | 1M; texto+imagem | SWE-bench Verified 79,2; SWE-bench Pro v2 Hard 77,9; Multilingual 73,7; GPQA 86,6; Terminal Bench v2.1 71,6; BrowseComp 79,0. Sem BFCL/tau/IFEval; PT-BR não medido | `inkling-2-mini`, 19-20 GB | "16 GB" e "128k" divergem; "agentic coding" confere; "debug multi-arquivo/tool use/multilíngue" sem número |
| Flint | Recursive (RecursiveSI), Apache 2.0, ~18-21/10/2026 — huggingface.co/RecursiveSI/flint | 39,8B / 2,5B (MoE 256 experts) | 262K (512K declarado); texto | SWE-bench Pro v2 89,7 (v2, não comparável ao Pro original); Verified 74,2; Terminal-Bench 2.1 54,9. IFEval 95,1 / IFBench 89,2 só em fonte secundária (gráfico) [R] | `flint`, 23 GB | "SWE-bench Pro" confere (v2); "IFEval 95,1" não verificável no card; "128k" diverge |
| Qwen3.6-35B-A3B | Alibaba Qwen, Apache 2.0, ~abr/2026 [R] — huggingface.co/Qwen/Qwen3.6-35B-A3B | 35B / 3B | 262K nativo; 1,01M com YaRN | SWE-bench Verified 73,4; Pro 49,5; LiveCodeBench v6 80,4; AIME26 92,7; GPQA 86,0; MMLU-Pro 85,2; TAU3 67,2. Sem BFCL/IFEval; PT-BR não medido | `qwen3.6:35b-a3b`, 23-24 GB | "coding competitivo", "multimodal", "~24 GB" conferem; "1M" só com YaRN |
| GLM-4.7-Flash | já pesquisado acima (nuvem) | — | — | — | — | OpenCode: "HumanEval 94,2%" não verificado; endpoint free aparece desativado |

Máquina (RTX 4060 Laptop, 8 GB VRAM, 38 GB RAM): os três pesam 19-24 GB em Q4, não cabem na VRAM; só rodam com offload para a RAM, lentos. Tokens/s e VRAM em Q4 NÃO medidos (estimativa [I]). Os 4 modelos juntos somariam ~85 GB em disco. "Filas seth-debug/seth-instrucao" do commit 142d97cc não existem no OmniRoute.
