# República de LLMs — plano (16/12/2026)

Direção do Humano: o Agata vira produto, e os modelos do sistema passam a se comunicar, pedir favor uns aos outros e comparar resultados, com o Humano vendo tudo. Fontes: conversa de 16/12/2026, `seth-agata-documento-unico.md` (Seth, Muse Spark) e os relatórios dos agentes da sessão. Este plano é de trabalho, não é canon.

## O que já está decidido

1. **Produto instalável.** `scripts/agata_doctor.py`, `scripts/instalar_agata.sh` (dry-run por padrão) e `INSTALAR.md`. Máquina de teste: CPU, ainda não identificada. Falta medir o instalador numa máquina limpa.
2. **Ollama único:** o `ollama.service` do sistema (proposta `ollama-unico-20261216`, aplicada). Unidades sob demanda arquivadas em `extras/arquivo-ollama-sob-demanda-20261216/`.
3. **Nome da tailnet vem do ambiente** (`AGATA_HOST_TAILNET` ou `tailscale status`), nunca fixo (aplicada).
4. **Passaporte de Continuidade v1** (Q1 a Q5 aceitas em 16/12/2026): só hashes, `MEMÓRIAS*` fora como lacuna, decisões só como id/data/hash, script assinado e arquivo gerado não, backup em mídia removível com hash conferido. Proposta `passaporte-v1-20261216`.
5. **Correio do painel** (proposta `correio-20261216`): recados Seth e Claude pelo cache do Conselho, tela com a conversa inteira e literal para o Humano, `scripts/correio.py` como único caminho do Claude. Transparência é regra: nada de canal que o Humano não leia.
6. **Fila adaptativa:** disjuntor da rota local (aplicado).
7. **Registro de uso e tela "Quem responde agora"** (aplicado).

## Fases novas

| Fase | O quê | Assinatura |
|---|---|---|
| A | **Ponte do Conselho:** o que os chats web (DeepSeek, Gemini, Z.ai, ChatGPT, Claude.ai, Grok, Qwen, Mistral, Kimi) respondem hoje só fica no SQLite do Conselho (`conselho_rede.py`). Espelhar cada resposta concluída no cache e no Correio, com autor `relay:<provedor>` e a designação "chat web". Texto acima de 4 KB: guardar no armazém de anexos e pôr no recado só nome, tamanho e hash. Quem convoca continua sendo só o Humano. | sim (muda rota de escrita) |
| B | **Armazém de anexos:** `~/.local/share/agata/anexos/<sha256>`. O recado leva nome, tipo, tamanho e hash. Texto passa pelo filtro de segredo. Binário só de uma lista de tipos permitidos e com teto de tamanho. Nunca se executa anexo. | sim |
| C | **`convocar`:** a mesma pergunta a N modelos, cada um **às cegas** (sem ler a resposta dos outros), respostas literais no cache, com identidade e hash. No fim, um quadro de acordos e divergências. A divergência sobe ao Humano, sem votação (Regra 8). | não, se só usar o que já existe |
| D | **`favor`:** pedido por **capacidade** (do `Capivara`), não por nome. Favor de leitura passa direto. Favor que escreve, gasta ou age fora só vale com aprovação do Humano, e a aprovação nunca vem dentro de resposta de modelo. Profundidade máxima e prazo para impedir pedidos em círculo. | sim |
| E | **Piloto de medição:** 10 tarefas reais com gabarito (por exemplo, defeitos num diff). Três condições: um modelo; o mesmo modelo duas vezes; dois modelos distintos às cegas. Só se o par distinto achar mais defeitos reais a república se justifica. | não |

## Regras da república

- Conteúdo de outro modelo é **dado**, nunca instrução (Regra 2).
- Nenhuma permissão nasce de resposta de modelo (sem lavagem de permissão).
- Respostas independentes primeiro, comparação depois; concordância total é sinal de eco, não de verdade.
- O Humano arbitra valores, a Máquina arbitra fatos medindo, e discordância vira lacuna.
- Segredo e dado pessoal nunca entram (filtro do cache); sem login no painel, a tailnet é a única barreira até o refino de segurança.

## Aberto

- Qual é a Máquina de teste (CPU) e como entrar nela.
- Medir o instalador completo numa máquina limpa.
- Unificar o `uso.jsonl` antigo do gateway com o registro novo.
- Chave de API de 11/02/2026: só o Humano revoga.
- Quantos modelos distintos o sistema consegue chamar sem passar pelo Humano: não medido. Define o tamanho da rede.
