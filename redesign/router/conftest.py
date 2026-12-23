"""Testes herméticos: a bandeira da política de memória e o Jev vivos da Máquina não valem aqui (15/12/2026).
Sem isto, com a bandeira ligada todo pedido de teste ia ao Ollama real, e cada resposta JSON esperava até 2 s pelo Jev."""
import os
import pytest

os.environ.setdefault("SETH_MEMORIAS_SOMENTE_LOCAIS", "/nonexistent/agata-teste-sem-bandeira")
# O registro de uso (uso_modelos.py) não suja o do dia a dia da Máquina com pedidos de teste (16/12/2026).
os.environ.setdefault("SETH_USO_DIR", "/tmp/agata-teste-uso")


@pytest.fixture(autouse=True)
def _sem_jev_vivo(monkeypatch):
    try:
        import decisor
    except ImportError:
        return
    monkeypatch.setattr(decisor, "decidir", lambda *a, **k: None)


@pytest.fixture(autouse=True)
def _disjuntor_zerado(monkeypatch):
    """(16/12/2026) O disjuntor da rota local é estado de processo: cada teste começa com ele fechado."""
    try:
        import disjuntor_local
    except ImportError:
        return
    monkeypatch.setattr(disjuntor_local, "DISJUNTOR", disjuntor_local.Disjuntor())
