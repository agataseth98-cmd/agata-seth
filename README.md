# Agata — projeto de referência

Esqueleto do sistema: regras, ferramentas e agentes genéricos, sem memórias nem dado pessoal. Comece por `AGENTS.md`.

## Versões
- A referência é a `main` deste repositório, com tags `v<versão>` (`VERSION`, `CHANGELOG.md`).
- O desenvolvimento acontece no repositório de trabalho, que não envia nada para cá sozinho.
- Para oficializar algo: levar o trecho para o esqueleto, rodar `bash scripts/ci_sdd_local.sh` com HOME vazio,
  rodar a varredura de anonimato (`scripts/conferir_anonimato.py`), subir a versão, criar a tag e só então enviar.

## Licença
Apache License 2.0 (`LICENSE`, `NOTICE`). Segurança: `SECURITY.md`. Contribuir: `CONTRIBUTING.md`.
