# Sincronia painel × sistema (17/12/2026, só leitura; `scripts/painel_sincronia.py`)
Item `melhoria:auditoria-painel-sincronia`. Método: para cada afirmação de estado POR RECURSO que o painel faz, comparar com a realidade medida agora (`systemctl --user is-active` e o inventário com sondas de função). Nada foi alterado no sistema.

**Resultado: 25 comparações, 6 divergências, todas do mesmo tipo (SUPERAFIRMA: o painel diz "ok" e a medida só prova "responde").** Nenhuma divergência de unidade (todas as unidades que o painel diz ativas estão ativas) e nenhuma de CI.

| Tela | Item | Painel | Medido | Divergência |
|---|---|---|---|---|
| Panorama/serviços | omniroute.service | ok | responde (GET :20128 → 307) | "ok" sem função provada |
| Panorama/serviços | omniroute-sanitizer.service | ok | responde (GET :20127 → 403 como projetado) | idem |
| Panorama/serviços | seth-gateway.service | ok | responde (GET :20126 → 200) | idem |
| Sistema/capacidades | conversar | ok | seth-gateway: responde | idem |
| Sistema/capacidades | rota | ok | omniroute: responde | idem |
| Sistema/capacidades | acrescentar | ok | seth-escriba: responde (health 200) | idem |

**Bateram (19):** as 4 unidades de Panorama/serviços quanto a estar ativas; as 10 integrações de Sistema/integrações (ok ↔ active; sob_demanda ↔ inactive); `verificar` e `navegar` (função provada pelo inventário: funciona); CI (head `1539168c` e 96 passos ok = `ultimo.json`); o vigia `codex` em alerta no painel e `inactive` de fato (painel certo).

**Causa comum:** o painel deriva "ok" de unidade ativa e/ou resposta HTTP. O inventário separa "responde" de "funciona". Os 3 recursos acima ficam "responde" porque a sonda de função deles custaria (gateway: chamar modelo de nuvem) ou escreveria (escriba), ou não foi feita (omniroute, sanitizador).

**Correção recomendada (não aplicada):** onde o painel mostra "ok" para um recurso do inventário, mostrar o estado do inventário (`funciona` / `só responde` / `não medido`) em vez de "ok". A aba Início já faz isso; falta levar a regra ao Panorama/serviços e Sistema/capacidades, no servidor, igual ao B7.

**Fora desta comparação (lacunas declaradas):**
- Capacidades `ouvir` e `buscar` não têm recurso mapeado no inventário (whisper e a busca por sentido não têm sonda): não comparei.
- `/api/modelos` (120 itens "indisponível") e `/api/seth/modelos`: catálogo de nuvem, comparar custaria chamada externa.
- Importantes, Nova versão, Qualidade (golden/skills/hidratação), Visão do sistema e Backup (este já corrigido em 17/12) não foram recompridos item a item.
- 26 rotas de ação e as telas Conversas/Conselho não foram testadas.
