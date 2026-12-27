from PySide6.QtGui import QGuiApplication

from radar2.documentos.pdf import reais, recibo


def test_recibo(tmp_path):
    _app = QGuiApplication.instance() or QGuiApplication(["t", "-platform", "offscreen"])
    destino = tmp_path / "recibo.pdf"
    recibo(destino, 1, "<b>Cliente</b> Exemplo", "site completo", 25000, "25/12/2026")
    assert destino.read_bytes().startswith(b"%PDF") and not destino.with_suffix(".novo").exists()
    assert reais(123456) == "R$ 1.234,56"
