# Fichas de recurso (geradas por scripts/inventario_recursos.py --fichas)

Tutorial em 5 passos: 1) rode `python3 scripts/inventario_recursos.py` (so leitura); 2) leia o campo Estado medido: `responde` = a porta respondeu agora; `funciona` = uma pergunta com resposta conhecida passou (ainda nenhum); `quebrado` = a sonda falhou; `nao medido` = sem sonda; 3) unidade ativa NAO prova que funciona; 4) metrica `nao levantada` = o recurso nao expoe numero; 5) corrija o que estiver quebrado pela fila (`scripts/fila_correcao.py`).

## seth-gateway
- **O que e:** Agata -- seth_gateway: reidrata a Seth antes do OmniRoute (:20126)
- **Como usa:** http://127.0.0.1:20126/
- **Metrica disponivel:** nao levantada
- **Estado medido:** responde — GET :20126/ -> 200 (gateway responde) (2026-12-17T17:58:56-03:00)

## sanitizador-omniroute
- **O que e:** Proxy de sanitizacao de segredo antes do OmniRoute (Agata P1-02)
- **Como usa:** http://127.0.0.1:20127/
- **Metrica disponivel:** nao levantada
- **Estado medido:** responde — GET :20127/ -> 403 (recusa sem credencial, como projetado) (2026-12-17T17:58:56-03:00)

## omniroute
- **O que e:** OmniRoute AI gateway (Agata, Fase 1 -- P1-00)
- **Como usa:** http://127.0.0.1:20128/
- **Metrica disponivel:** nao levantada
- **Estado medido:** responde — GET :20128/ -> 307 (roteador responde) (2026-12-17T17:58:56-03:00)

## painel-operacional
- **O que e:** Agata -- painel operacional (leitura local, :20146), sobe e cai com a Seth
- **Como usa:** http://127.0.0.1:20146/
- **Metrica disponivel:** nao levantada
- **Estado medido:** funciona — FUNCAO: /api/status commit=4cee83a3 esperado=4cee83a (2026-12-17T17:58:56-03:00)

## correio-api
- **O que e:** Agata -- painel operacional (leitura local, :20146), sobe e cai com a Seth
- **Como usa:** http://127.0.0.1:20146/api/correio
- **Metrica disponivel:** nao levantada
- **Estado medido:** funciona — FUNCAO: recado 2366 com h 2ddc96d5baaa (2026-12-17T17:58:56-03:00)

## seth-verificador
- **O que e:** Agata -- seth_verificador: canal de VERIFICAÇÃO read-only da Seth (:20141)
- **Como usa:** http://127.0.0.1:20141/
- **Metrica disponivel:** nao levantada
- **Estado medido:** funciona — FUNCAO: git_log traz 4cee83a (2026-12-17T17:58:56-03:00)

## seth-escriba
- **O que e:** Agata -- seth_escriba: canal de escrita APPEND-ONLY da Seth (:20140)
- **Como usa:** http://127.0.0.1:20140/health
- **Metrica disponivel:** nao levantada
- **Estado medido:** responde — GET :20140/health -> 200 (health do escriba) (2026-12-17T17:58:56-03:00)

## voz-piper
- **O que e:** Agata -- Piper TTS (voz pt-BR local, shim OpenAI-compat, :8890) -- MEMÓRIAS (387)
- **Como usa:** http://127.0.0.1:8890/health
- **Metrica disponivel:** nao levantada
- **Estado medido:** funciona — FUNCAO: 28598 bytes, inicio=b'RIFF' (2026-12-17T17:58:56-03:00)

## ollama
- **O que e:** nao levantado (sem unidade de usuario)
- **Como usa:** http://127.0.0.1:11434/api/tags
- **Metrica disponivel:** nao levantada
- **Estado medido:** funciona — FUNCAO: resposta='5' esperado=5 (2026-12-17T17:58:56-03:00)

## predator-console
- **O que e:** nao levantado (sem unidade de usuario)
- **Como usa:** http://127.0.0.1:20616/
- **Metrica disponivel:** nao levantada
- **Estado medido:** responde — GET :20616/ -> 200 (responde (403 sem credencial)) (2026-12-17T17:58:56-03:00)

## carteiro
- **O que e:** Agata -- carteiro local do Correio: entrega pedidos PARA: aos modelos, sem gastar token de orquestrador
- **Como usa:** servico interno, sem endereco sondado
- **Metrica disponivel:** nao levantada
- **Estado medido:** funciona — FUNCAO: carteiro.json regravado ha 8s, ultimo_n=2388, correio em 2388 (2026-12-17T17:58:56-03:00)

## agata-monitor
- **O que e:** Agata Monitor — coleta discreta de métricas do sistema (JSON-first)
- **Como usa:** servico interno, sem endereco sondado
- **Metrica disponivel:** nao levantada (o agata-monitor coleta metricas do sistema em JSON)
- **Estado medido:** funciona — FUNCAO: coleta ha 17s (limite 300s), memoria total 39818 MiB (2026-12-17T17:58:56-03:00)

## vigia
- **O que e:** Agata -- vigia unico do Correio: decide quem acordar (regra mecanica, LLM local nos ambiguos) e grava a fila de avisos
- **Como usa:** servico interno, sem endereco sondado
- **Metrica disponivel:** nao levantada
- **Estado medido:** funciona — FUNCAO: ultima entrega do vigia: 2026-12-17T17:52-03:00 (2026-12-17T17:58:56-03:00)

## navegador-mcp
- **O que e:** nao levantado (sem unidade de usuario)
- **Como usa:** servico interno, sem endereco sondado
- **Metrica disponivel:** nao levantada
- **Estado medido:** funciona — FUNCAO: 7 ferramentas MCP; 'navegar' presente (2026-12-17T17:58:56-03:00)

## openvino-embeddings
- **O que e:** OpenVINO embeddings na iGPU (Agata, Fase 2 -- P2-03)
- **Como usa:** servico interno, sem endereco sondado
- **Metrica disponivel:** nao levantada
- **Estado medido:** nao medido — sem sonda funcional; unidade ativa nao prova funciona (2026-12-17T17:58:56-03:00)

## laya-roteador
- **O que e:** Ágata — Laya ajustado que escolhe a fila da Seth; o Jev fica em sombra (MEMÓRIAS (718)/(719))
- **Como usa:** servico interno, sem endereco sondado
- **Metrica disponivel:** nao levantada
- **Estado medido:** nao medido — sem sonda funcional; unidade ativa nao prova funciona (2026-12-17T17:58:56-03:00)
