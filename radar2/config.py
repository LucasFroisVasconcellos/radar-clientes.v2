"""Pastas e valores fixos. RADAR2_DADOS troca a pasta de dados (testes)."""
import os
import re
import sys
from pathlib import Path

NOME = "Radar do Cliente 2.0"
FUSO = "America/Sao_Paulo"
ID_ELEMENTO = re.compile(r"[esi]_[a-z0-9]{2,12}")     # todo elemento clicavel do site


def pasta_dados() -> Path:
    if fixa := os.environ.get("RADAR2_DADOS"):
        base = Path(fixa)
    elif sys.platform == "win32":
        base = Path(os.environ["LOCALAPPDATA"]) / "RadarDoCliente2"
    else:
        base = Path.home() / ".radar2"
    base.mkdir(parents=True, exist_ok=True)
    return base


def recurso(*partes: str) -> Path:
    """Arquivo que vai junto do programa. Funciona no codigo e no .exe (PyInstaller onedir)."""
    return Path(__file__).resolve().parent.joinpath(*partes)
