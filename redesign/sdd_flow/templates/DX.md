# DX: simplicidade da interface (gabarito para spec de feature grande)
Quando o criterio de SDD exige spec (`scripts/sdd_criterio.py`) e a feature tem interface (CLI, API, funcao publica), esta pagina acompanha `spec.md`. Verificada por `scripts/dx_check.py`.

## Superficie
Ate 5 itens, so o que o usuario usa no dia a dia; o resto e interno e fica fora desta lista.
- `comando ou funcao`: o que faz em uma frase

## Exemplo minimo
Um bloco de codigo com no maximo 3 linhas que faz o caso principal funcionar.
```bash
comando arg
```

## Defaults
O que funciona sem nenhuma opcao, e o que cada opcao muda.

## Erros
Cada erro diz o que fazer, no formato `mensagem -> acao`.
- `mensagem exata` -> o que o usuario faz agora

## Reversao
Como desfazer o que a interface faz.
