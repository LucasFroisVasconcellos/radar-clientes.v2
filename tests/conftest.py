import os
import socket

import pytest

os.environ.setdefault("QT_QUICK_BACKEND", "software")


@pytest.fixture(autouse=True)
def isolado(tmp_path, monkeypatch):
    """Pasta de dados propria e rede proibida em todo teste."""
    monkeypatch.setenv("RADAR2_DADOS", str(tmp_path / "dados"))

    def proibido(*_a, **_k):
        raise AssertionError("teste tentou usar a rede")
    monkeypatch.setattr(socket, "create_connection", proibido)
    return tmp_path
