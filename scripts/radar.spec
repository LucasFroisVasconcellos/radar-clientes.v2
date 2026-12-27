# PyInstaller em pasta (onedir): abre mais rapido e deixa as DLLs do Qt trocaveis, como a LGPL pede..
from pathlib import Path

raiz = Path(SPECPATH).parent
pastas = ["dados/migrations", "dados/receita", "previa", "telas/qml", "telas/fontes", "sites/fontes", "ia/reserva"]
dados = [(str(raiz / "radar2" / p), f"radar2/{p}") for p in pastas] + [(str(raiz / "radar2/telas" / j), "radar2/telas") for j in ("tokens.json", "licencas.json", "icone.ico")] + [(str(raiz / "radar2/sites" / j), "radar2/sites") for j in ("estilo.css", "animar.js", "aceite.js", "visuais.json")] + [(str(raiz / "radar2/empresas/enderecos_de_site.json"), "radar2/empresas")]
a = Analysis([str(raiz / "radar2" / "__main__.py")], pathex=[str(raiz)], datas=dados,
             hiddenimports=["PySide6.QtWebEngineCore", "PySide6.QtWebEngineQuick"],   # o editor carrega depois, sob demanda
             excludes=["PySide6.QtWebEngineWidgets", "PySide6.QtWebView", "PySide6.QtCharts", "PySide6.QtMultimedia", "PySide6.Qt3DCore", "tkinter", "pytest"])
exe = EXE(PYZ(a.pure), a.scripts, exclude_binaries=True, name="RadarDoCliente", console=False, icon=str(raiz / "radar2/telas/icone.ico"))
COLLECT(exe, a.binaries, a.datas, name="RadarDoCliente")
