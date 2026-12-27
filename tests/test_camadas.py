"""Quem pode importar quem: tela > regras > saida > base. So a tela, os PDF e `tarefas` conhecem o Qt. So `site_no_editor` traz navegador."""
import ast
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1] / "radar2"
CAMADA = {"telas": 0, "documentos": 0, "__main__": 0, "empresas": 1, "busca": 1, "receita": 1, "sites": 1, "ia": 1, "vendas": 1, "agenda": 1, "chaves": 1,
          "previa": 2, "rede": 2, "publicar": 2, "empresas.busca_segura": 2, "agenda.google": 2,
          "dados": 3, "segredos": 3, "registro": 3, "tarefas": 3, "config": 3, "erros": 3, "__init__": 3}


def camada(modulo: str) -> int:
    partes = modulo.split(".")
    return CAMADA.get(".".join(partes[:2]), CAMADA[partes[0]])


def importados(arquivo: Path):
    for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8"))):
        if isinstance(no, ast.Import):
            yield from (n.name for n in no.names)
        elif isinstance(no, ast.ImportFrom):
            assert no.level == 0, f"{arquivo}: use import completo"
            yield from (f"{no.module}.{n.name}" for n in no.names)


def erros_em(raiz: Path) -> list[str]:
    erros = []
    for arquivo in raiz.rglob("*.py"):
        nome = ".".join(arquivo.relative_to(raiz).with_suffix("").parts)
        for alvo in importados(arquivo):
            if alvo.startswith("radar2.") and not alvo.startswith("radar2.__version__") and camada(alvo.removeprefix("radar2.")) < camada(nome):
                erros.append(f"{nome} nao pode importar {alvo}")
            if alvo.startswith("PySide6") and nome.split(".")[0] not in {"telas", "documentos", "tarefas"}:
                erros.append(f"{nome} nao pode usar Qt")
            if ("WebEngine" in alvo or "WebView" in alvo) and nome != "telas.site_no_editor":
                erros.append(f"{nome} traz navegador")
    return erros


def test_camadas():
    assert erros_em(RAIZ) == []


@pytest.mark.parametrize("pasta, linha, motivo", [
    ("empresas", "from PySide6.QtCore import QObject", "nao pode usar Qt"),
    ("vendas", "from radar2.telas.tema import Tema", "nao pode importar"),
    ("dados", "from radar2.sites import render", "nao pode importar"),
    ("telas", "from PySide6.QtWebEngineCore import QWebEnginePage", "traz navegador")])
def test_import_errado_e_pego(tmp_path, pasta, linha, motivo):
    (tmp_path / pasta).mkdir()
    (tmp_path / pasta / "errado.py").write_text(linha, encoding="utf-8")
    assert motivo in erros_em(tmp_path)[0]


def test_navegador_num_lugar_so():
    donos = [a.name for a in (RAIZ / "telas" / "qml").rglob("*.qml") if "QtWebEngine" in a.read_text(encoding="utf-8")]
    assert donos == ["SiteNoEditor.qml"]


def test_visual_separado():
    """Cor fixa so em tokens.json. Tela nenhuma escreve #rrggbb."""
    for arquivo in (RAIZ / "telas" / "qml").rglob("*.qml"):
        assert not re.search(r'"#[0-9A-Fa-f]{3,8}"', arquivo.read_text(encoding="utf-8")), arquivo.name
