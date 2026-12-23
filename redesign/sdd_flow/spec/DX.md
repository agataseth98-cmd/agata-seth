# DX do sdd_flow (uso real do gabarito, 17/12/2026; retroativo: o componente ja existia)
Conteudo conferido contra `redesign/sdd_flow/README.md` e `runner.py`; o CLI tem 16 subcomandos, so 5 sao de uso diario.

## Superficie
- `runner.py STATE cycle SPEC ACEITE --scope COMP`: roda gates de spec, ancora, criterios e drift; para no primeiro que falha
- `runner.py STATE project DESCRITOR.json`: o mesmo ciclo contra qualquer projeto, gravando fora dele
- `runner.py STATE status`: mostra em que etapa o ciclo esta
- `runner.py STATE spec-check RAIZ`: confere so as secoes da spec
- `anchor.py . COMP`: confere se todo codigo do componente tem dono na spec

## Exemplo minimo
```bash
python3 redesign/sdd_flow/anchor.py . redesign/sdd_flow
```

## Defaults
`anchor.py` nao precisa de opcao: le `COMP/spec/spec.md` (ou `SPEC.md`). `project` grava fora do projeto (padrao `~/.cache/agata/sdd/<nome>/`). Os demais subcomandos (bootstrap, review, consolidate, decision, implementation, verify, drift, complete, acceptance, review-check, spec-init, dispatch-reviews) sao etapas internas do ciclo.

## Erros
- `âncora incompleta:` seguida de linhas `COMP: seção ausente ou vazia: X` -> preencha a seção X em `spec/spec.md`
- `COMP: código órfão (sem dono na SPEC): ARQ` -> liste ARQ entre crases na seção `## Código` da spec
- `COMP: SPEC cita arquivo inexistente: ARQ` -> crie ARQ ou tire a citação da seção `## Código`
- `COMP: sem SPEC.md (nem spec/spec.md)` -> crie `COMP/spec/spec.md` com o agente `agata-spec`

## Reversao
O ciclo nao aplica mudanca protegida e grava estado append-only em JSON: para refazer, apague o arquivo STATE e rode de novo. Para remover este DX.md, `git revert` do commit.
