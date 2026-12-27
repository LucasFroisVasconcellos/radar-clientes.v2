"""O Git guarda todo o codigo e nenhum dado real (D4, D5)."""
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]


def ignorado(caminho: str) -> bool:
    saida = subprocess.run(["git", "check-ignore", "-q", "--no-index", caminho], cwd=RAIZ, check=False)
    assert saida.returncode in (0, 1), "o Git nao respondeu"
    return saida.returncode == 0


def test_nenhum_codigo_fica_fora():
    fora = [a.relative_to(RAIZ).as_posix() for pasta in ("radar2", "tests", "scripts", "publicador") for a in (RAIZ / pasta).rglob("*")
            if a.is_file() and not {"__pycache__", ".wrangler", "node_modules"} & set(a.parts) and ignorado(a.relative_to(RAIZ).as_posix())]
    assert fora == []


@pytest.mark.parametrize("caminho", ["dados/x.txt", "dados.db", "radar2/dados.db-wal", "segredos.bin", "segredos.novo", ".env", "client_secret_1.json", "empresas.csv", "registro.log"])
def test_D4_D5_dado_e_chave_nunca_entram(caminho):
    assert ignorado(caminho)
