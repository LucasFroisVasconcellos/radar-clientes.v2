"""Funil so com o teclado, etapas que pedem dado, Nao contatar e Inicio (INI1). Na tela de verdade."""
import time

from radar2.config import pasta_dados
from radar2.dados import db
from radar2.telas.ponte_empresas import PonteEmpresas
from tests.apoio import empresa
from tests.test_janela import rodar
from tests.test_tela_buscar import FIM, TELA


def test_QUA8_teclado_muda_de_etapa_e_o_foco_acompanha():
    rodar(TELA + """
povoar(ponte.banco.con); abre(3)
con = ponte.banco.con
coluna = ver("coluna-base"); cartao = coluna.property("contentItem").childItems()
cartao = next(c for c in cartao if c.property("empresa") is not None)
ident = cartao.property("empresa").toVariant()["id"] if hasattr(cartao.property("empresa"), "toVariant") else cartao.property("empresa")["id"]
cartao.forceActiveFocus(); QTest.keyClick(raiz, Qt.Key.Key_Right, Qt.KeyboardModifier.ControlModifier); gira(0.3)
etapa = lambda: con.execute("SELECT etapa FROM empresas WHERE id=?", (ident,)).fetchone()[0]
assert etapa() == "abordado"
foco = raiz.activeFocusItem().property("empresa"); foco = foco.toVariant() if hasattr(foco, "toVariant") else foco
assert foco and foco["id"] == ident, "o foco se perdeu"
QTest.keyClick(raiz, Qt.Key.Key_Right, Qt.KeyboardModifier.ControlModifier); gira(0.4)
d = ver("pedirDado"); assert d.property("visible") and etapa() == "abordado"
ver("pedir-dia").setProperty("texto", "31/02"); ver("pedir-hora").setProperty("texto", "10h"); clica("pedir-guardar")
assert d.property("visible") and etapa() == "abordado" and "dia e a hora" in recados[-1]
ver("pedir-dia").setProperty("texto", "28/12/2027"); clica("pedir-guardar"); gira(0.3)
assert etapa() == "agendado" and not d.property("visible")
assert con.execute("SELECT inicio FROM compromissos WHERE empresa_id=? AND situacao='aberto'", (ident,)).fetchone()[0] == "2027-12-28T13:00:00Z"
""".replace('"28/12/2027"', '__import__("datetime").date.today().replace(day=28, month=12, year=__import__("datetime").date.today().year + 1).strftime("%d/%m/%Y")')
          .replace('"2027-12-28T13:00:00Z"', 'f"{__import__(\'datetime\').date.today().year + 1}-12-28T13:00:00Z"') + FIM)


def test_FUN2_nao_contatar_confirma_e_volta_por_ajustes():
    rodar(TELA + """
from radar2 import segredos
if sys.platform != "win32": segredos.ler.__defaults__ = segredos.gravar.__defaults__ = (lambda _f, d: d,)
povoar(ponte.banco.con); abre(3)
con = ponte.banco.con
ponte.empresas.mudarEtapa(1, "nao_contatar"); gira(0.3)
etapa = lambda: con.execute("SELECT etapa FROM empresas WHERE id=1").fetchone()[0]
assert etapa() != "nao_contatar"
acha(ver("confirmar").property("contentItem"), "sim").acionado.emit(); gira(0.3)
assert etapa() == "nao_contatar" and con.execute("SELECT count(*) FROM telefones_marcados").fetchone()[0] == 1
abre(10); acha(tela(), "abasAjustes").setProperty("atual", 2); gira(0.2)
clica("voltar-1"); gira(0.3); acha(ver("confirmar").property("contentItem"), "sim").acionado.emit(); gira(0.3)
assert etapa() == "base" and con.execute("SELECT count(*) FROM telefones_marcados").fetchone()[0] == 0
""" + FIM)


def test_INI1_numero_abre_a_lista_e_a_lista_abre_a_ficha():
    rodar(TELA + """
from radar2.dados import db as banco
abre(0); assert ver("passo-0") and not ver("listaDoNumero").property("visible")
povoar(ponte.banco.con)
ponte.banco.con.execute("UPDATE empresas SET abordado_em=? WHERE id IN (2, 3)", (banco.agora(),)); ponte.empresas.atualizar(); gira(0.2)
n = next(x for x in ponte.inicio.resumo["mes"] if x["id"] == "contatos"); assert n["escrito"] == "2"
ver("numero-contatos").clicked.emit(); gira(0.2)
assert ver("listaDoNumero").property("visible") and ver("linhasDoNumero").property("count") == 2
linha = next(c for c in ver("linhasDoNumero").property("contentItem").childItems() if c.property("um"))
nome = linha.property("um"); linha.clicked.emit(); gira(0.3)
assert raiz.property("atual") == 1 and ponte.empresas.escolhida["nome"] == nome
""" + FIM)


def test_QUA2_tela_com_5000_responde_em_300_ms():
    from PySide6.QtCore import QCoreApplication
    app = QCoreApplication.instance() or QCoreApplication([])
    con = db.migrar(pasta_dados() / "dados.db")
    con.execute("BEGIN")
    for n in range(5000):
        empresa(con, nome=f"Empresa Inventada {n}", pontuacao=n % 101, telefone_e164=f"+55169{n:08}", etapa=("base", "abordado", "agendado", "follow_up")[n % 4])
    con.execute("COMMIT")
    con.close()
    ponte = PonteEmpresas()
    ponte.abrirTela("Buscar")
    for acao in (lambda: ponte.filtrar("texto", "inventada 49"), lambda: ponte.filtrar("texto", ""), lambda: ponte.abrirTela("Funil"), lambda: ponte.mudarEtapa(1, "abordado"), lambda: ponte.escolher(77)):
        inicio = time.perf_counter()
        acao()
        assert time.perf_counter() - inicio < 0.3
    ponte._banco.fechar()
    assert app
