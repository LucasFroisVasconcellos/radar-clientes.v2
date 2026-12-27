"""Leitura garantida nos dois temas (QUA9) e a ponte das telas de lista."""
import json

import pytest

from radar2.config import pasta_dados, recurso
from radar2.dados import db
from radar2.telas.ponte_empresas import PonteEmpresas
from tests.apoio import povoar
from tests.test_janela import ABRE, rodar

PARES = [("texto", "fundo"), ("texto", "quadro"), ("texto", "superficie"), ("texto", "painel"), ("texto", "escolhido"), ("texto2", "fundo"), ("texto2", "quadro"), ("texto2", "superficie"), ("texto2", "painel"),
         ("sobrePrincipal", "principal"), ("perigo", "superficie"), ("sucesso", "superficie"), ("menuTexto", "menu"), ("menuTextoAtual", "menuAtual"), ("sobreContador", "contador"),
         ("menuTexto", "menuAtual"), ("fundo", "texto"), ("texto", "passar"), ("texto2", "passar"), ("texto2", "escolhido"), ("perigo", "fundo"), ("perigo", "painel"), ("perigo", "passar")]


def luz(cor: str) -> float:
    partes = [int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in partes)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


@pytest.mark.parametrize("tema", ["claro", "escuro"])
def test_QUA9_contraste(tema):
    cores = json.loads(recurso("telas", "tokens.json").read_text(encoding="utf-8"))[tema]
    for frente, atras, minimo in [(*p, 4.5) for p in PARES] + [("bordaCampo", "superficie", 3), ("foco", "fundo", 3), ("menuMarca", "menuAtual", 3), ("bordaCampo", "fundo", 3), ("bordaCampo", "painel", 3), ("bordaCampo", "quadro", 3), ("foco", "superficie", 3), ("foco", "painel", 3), ("foco", "escolhido", 3), ("principal", "escolhido", 3), ("contador", "menuAtual", 3)]:
        a, b = sorted((luz(cores[frente]), luz(cores[atras])), reverse=True)
        assert (a + 0.05) / (b + 0.05) >= minimo, (frente, atras, round((a + 0.05) / (b + 0.05), 2))


def test_X2_pecas_do_qt_seguem_o_tema():
    """Barra de rolagem, dica e barra de titulo: no escuro vem dos tokens; no claro, o padrao do Qt."""
    rodar(ABRE + """
from PySide6.QtGui import QPalette
P = QPalette.ColorRole; tema = raiz.property("tema"); cor = lambda p: app.palette().color(p).name().upper()
claro = [cor(p) for p in (P.Window, P.Mid, P.ToolTipBase)]
tema.escuro = True; gira()
assert [cor(p) for p in (P.Window, P.Mid, P.ToolTipBase)] == [tema.cor[n] for n in ("fundo", "bordaCampo", "superficie")]
tema.escuro = False; gira()
assert [cor(p) for p in (P.Window, P.Mid, P.ToolTipBase)] == claro
del motor
assert not avisos, avisos
print("ok")
""")


def test_procurar_e_mudar_etapa(tmp_path):
    con = db.migrar(pasta_dados() / "dados.db")
    povoar(con)
    con.close()
    ponte = PonteEmpresas()
    avisos, perguntas = [], []
    ponte.aviso.connect(avisos.append)
    ponte.perguntar.connect(lambda etapa, ident: perguntas.append((etapa, ident)))
    ponte.abrirTela("Buscar")
    assert ponte.total == 19
    ponte.filtrar("texto", "  ODONTO ")
    assert ponte.total == 1 and ponte.lista.rowCount() == 1
    ponte.mudarEtapa(1, "convertido")
    assert perguntas == [("convertido", 1)] and ponte.mudarComDado(1, "convertido", {"valor": "250,00"}) is True
    ponte.mudarEtapa(1, "inventada")
    ponte.mudarEtapa(999, "base")
    ponte.escolher(1)
    assert ponte.escolhida["etapa"] == "convertido" and ponte.escolhida["valor"] == "R$ 250,00" and avisos == ["Odonto Exemplo foi para Convertido."]
    ponte.filtrar("texto", "")
    ponte.abrirTela("Funil")
    assert sum(c.total for c in ponte.colunas) == ponte.total == 19
    ponte._banco.fechar()
