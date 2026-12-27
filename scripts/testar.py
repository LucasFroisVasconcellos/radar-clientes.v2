"""Bateria inteira, um processo por arquivo de teste, varios ao mesmo tempo. `testar.py pc` roda tambem as provas que so valem no Windows."""
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
PC = "pc" in sys.argv[1:]


def rodar(nome: str, comando: list[str]) -> tuple[str, int, str, float]:
    inicio = time.monotonic()
    saida = subprocess.run(comando, cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    codigo = 0 if saida.returncode == 5 and "deselected" in saida.stdout else saida.returncode     # 5: arquivo so com provas de PC
    return nome, codigo, saida.stdout + saida.stderr, time.monotonic() - inicio


def main() -> int:
    partes = [("ruff", [sys.executable, "-m", "ruff", "check", "."])]
    marca = [] if PC else ["-m", "not pc"]
    partes += [(a.stem, [sys.executable, "-m", "pytest", "-q", "-rs", "-p", "no:cacheprovider", *marca, str(a)]) for a in sorted((RAIZ / "tests").rglob("test_*.py"))]
    no = shutil.which("node")
    if no:
        partes.append(("worker", [no, "publicador/testar.mjs"]))
    inicio, falhas, passou, pulou = time.monotonic(), 0, 0, 0
    with ThreadPoolExecutor(max(2, min(4, (os.cpu_count() or 2) - 1))) as fila:
        for nome, codigo, texto, tempo in fila.map(lambda p: rodar(*p), partes):
            passou += sum(int(n) for n in re.findall(r"(\d+) passed", texto))
            pulou += sum(int(n) for n in re.findall(r"(\d+) skipped", texto))
            falhas += codigo != 0
            print(f"{'ok   ' if codigo == 0 else 'FALHA'} {nome} ({tempo:.0f}s)", flush=True)
            if codigo or "skipped" in texto:
                print(texto[-6000:])
    print(f"{passou} testes de Python passaram, {pulou} pulados, {falhas} partes com falha, {time.monotonic() - inicio:.0f}s")
    if not no:
        print("NAO TESTADO: o Worker da amostra (falta o Node neste computador).")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
