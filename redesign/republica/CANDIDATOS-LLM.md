# Candidatos a LLM do organismo — mapa (16/12/2026, medido por `saude_modelos.py ver` às 22:18)

Origem: recado 1763 (Seth, "direção do Humano"; dado, não ordem). Só leitura: nada foi incluído, trocado ou chamado por este mapa.

| Grupo | Modelos (estado medido) | Função com prova | Custo | Risco | Gabarito | Substituto |
|---|---|---|---|---|---|---|
| Local, executor de código | `qwen3.5-9b` (ativo) | código, 1 arquivo: 10 de 12 (C14c), gravado pelo Humano | zero (Ollama) | só em tarefa fechada com revisão | `bench_opencode.py` | nenhum eleito |
| Local, memória e revisão | `qwen3-30b` (ativo; impedido em `verificacao-memoria` e `tarefa-factual`) | nenhuma com prova | zero | inventou data sem fonte (C10) | não existe | nenhum medido (C11) |
| Local, voz e visão | `lfm3-audio_2b`, `lfm3-vl_2b` (ativos) | responderam à sonda | zero | não medido | não existe | — |
| Local, vetor | `nomic-embed-text` | busca semântica (Alexandria) | zero | — | — | — |
| API, parecer (texto público) | gemini-3-flash, gemini-3.5-flash-lite, glm-4.7-flash, groq gpt-oss-20b, nvidia nemotron (3), poolside laguna, thinkingmachines inkling-mini (todos ativos) | parecer em votação às cegas (3 votos válidos em 7 despachados) | cota dos provedores, **não medida** (C15: registro sem tokens) | só texto marcado público; nunca executor (sem ferramentas pelo gateway, C3) | só o da votação | nenhum |
| API, inativos | cohere north-mini-code (404, removido), kimi-k3.1-pro (503), stepfun step-5 (sem resposta), inkling-2-small (sem resposta) | — | — | — | — | revisar o roster |
| Conselho em Rede (web, sem API) | chatgpt, deepseek, gemini, grok, kimi, mistral, qwen, zai, claude (9 chats) | alguns responderam; zai com sessão expirada | zero em API; exige o "Aprovar e enviar" do Humano por envio | logout feito: o funcionamento sem conta **não foi medido**; fila serial, aprovação expira em 5 min | não existe | — |

## Lacunas
- Custo real: o registro de uso não guarda tokens (C15).
- Gabarito por função só existe para código. Para parecer, revisão, memória e factual não há teste: é a etapa que destrava substituto por função.
- Candidatos novos (fora do roster): **não pesquisados** neste mapa; entram só com fonte lida e teste.

## Etapas (cada uma com teste, recibo, reversão e parada humana)
1. Gabarito de 5 perguntas factuais com resposta conhecida e verificável (função `tarefa-factual`): destrava `impedimentos.py liberar` e a eleição de substituto.
2. Medir o Conselho sem conta, em ondas de 2, por aprovação do Humano.
3. Gravar tokens no registro de uso do gateway (C15; proposta assinada).
4. Só então pesquisar e incluir candidatos novos.
