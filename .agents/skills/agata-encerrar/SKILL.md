---
name: agata-encerrar
description: >-
  Encerramento de sessão do Agata para qualquer modelo. Use ao fechar uma sessão ou quando o Humano pedir para encerrar.
  Registra o trabalho feito, verifica pendências, anota no Conselho e deixa o repositório limpo para a próxima sessão.
---

# Encerramento de sessão do Agata

Checklist mecânico. Execute na ordem; pule o passo que não se aplica (nada foi comitado → pule push; nenhuma skill tocada → pule aprendizado). O encerramento não é narração — é uma sequência de comandos com resultado verificável.

## 1. Verificar estado do repositório

```bash
git status --short
git log --oneline origin/main..HEAD 2>/dev/null
```

Resultado esperado: working tree limpa. Se houver mudanças não comitadas, pergunte ao Humano se quer comitar ou descartar. Se houver commits à frente de `origin/main`, avise e pergunte se quer push.

## 2. Registrar aprendizados nas skills tocadas

Para cada skill que foi usada ou descobriu algo novo nesta sessão:

```bash
python3 scripts/agata_aprender.py --skill <NOME> --autor "<modelo>" "<o que funcionou ou falhou>"
```

Registre só o que foi medido ou vivido nesta sessão. Não invente aprendizados genéricos.

## 3. Anotar resumo no cache do Conselho

Uma anotação compacta com o que foi feito, o que ficou pendente e decisões do Humano:

```bash
python3 redesign/router/cache_conselho.py anotar --autor "<modelo>" --tipo nota "<resumo da sessão>"
```

Formato do resumo: `<data> sessão <id> (t=<primeiro>–<último>): (1) feito X. (2) feito Y. Pendente: Z.`

Decisões do Humano nesta sessão vão como entradas separadas com `--tipo decisao`.

## 4. Auditoria mecânica do turno

```bash
python3 redesign/router/auditoria_turno.py --verificar --cliente <modelo> --sessao <id> < /dev/null
```

Se apontar problema, corrija antes de encerrar. Citação inventada é inegociável.

## 5. Verificar push e marcador

Se há commits não pushados e o Humano autorizou push:

```bash
git push
```

Se o push falhar pelo pre-push (memória), verifique o marcador:

```bash
cat ~/.config/agata/git-hooks-memoria-local/publicado
```

Se o marcador está atrás de `origin/main`, atualize (o pre-push tem auto-heal; se falhar, avise o Humano).

## 6. Verificar serviços

Se mexeu no painel, gateway ou outro serviço:

```bash
systemctl --user status painel-operacional.service 2>/dev/null | head -3
systemctl --user status laya-roteador.service 2>/dev/null | head -3
```

Se um serviço que foi alterado não foi reiniciado, avise.

## 7. Salvar memórias relevantes

Se a sessão revelou algo que vale para sessões futuras (preferência do Humano, armadilha técnica, decisão de projeto), salve na memória do Claude Code (`~/.claude/projects/.../memory/`). Siga os critérios de MEMORY.md — só o que não se deriva do código.

## 8. Mensagem final

Formato:

```
Sessão <id> encerrada (t=<primeiro>–<último>).
Feito: <lista compacta>.
Pendente: <lista ou "nada">.
Reversão do último commit: git reset --soft HEAD~1
```

## Armadilhas conhecidas

- **Não esqueça o cache do Conselho.** A próxima sessão (pode ser outro modelo) lê as últimas 20 entradas. Se você não anotou, o próximo não sabe o que aconteceu.
- **Push não é automático.** O Humano decide.
- **Memória não substitui o cache.** O cache é para todos os modelos; a memória do Claude Code é só para o Claude Code.
- **Auditoria é mecânica, não opcional.** Mesmo que "não tenha nada para auditar", rode — ela verifica o `t=` e outros invariantes.

## Missão vigente (Humano, 09/12/2026)

Compreender o que veio antes. O nome das coisas é ferramenta de iluminação. Mudar de ideia frente à incerteza é força. Memórias enxutas e proporcionais à fonte. Ao abrir, identifique e pacifique todos os componentes de forma ativa e conclusiva.

## Atualização contínua (mecanismo, 09/12/2026)

Esta skill se atualiza pelo uso. Quando algo funcionar ou falhar dentro do seu escopo:
1. **Registre** com o mecanismo: `python3 scripts/agata_aprender.py --skill agata-encerrar --autor MODELO "texto"`.
2. **Refine 3X**: lógica, borda, concorrência.
3. **Anote** no cache do Conselho o resultado.

### Aprendizados
(vazio — o primeiro modelo que usar esta skill e aprender algo, registra aqui)
