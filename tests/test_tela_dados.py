"""Copia, volta, lixeira, excluir e exportar na ficha, 6 meses no Inicio e o botao do proximo passo, pelo QML de verdade."""
from tests.test_janela import rodar
from tests.test_tela_agenda import INICIO as COMUM
from tests.test_tela_editor import FIM

INICIO = COMUM + """
from radar2.dados import copia as copias
gd = ponte.dados; gd.falhou.connect(lambda c, m: falhas.append((c, m)))
CASA, AJUSTES = (next(i for i, t in enumerate(menu) if t["arquivo"] == n) for n in ("Inicio", "Ajustes"))
nome = con.execute("SELECT nome FROM empresas WHERE id=7").fetchone()[0]
def existe(i=7): return con.execute("SELECT excluido_em FROM empresas WHERE id=?", (i,)).fetchone()
def aba_dados(): tela(AJUSTES); jan("abasAjustes").setProperty("atual", 2); gira(0.3)
destino = pasta_dados().parent / "Cópias do João"; destino.mkdir()
url = lambda p: QUrl.fromLocalFile(str(p))
"""


def test_copia_e_volta_por_ajustes():
    rodar(INICIO + """
gd.mudou.emit(); tela(CASA); r = raiz.contentItem(); assert acha(r, "avisoCopia").isVisible() and "ainda não têm cópia" in gd.copia["aviso"]
aba_dados(); gd.escolherPasta(url(pasta_dados())); assert falhas.pop()[0] == "ajuste_invalido"
gd.escolherPasta(url(destino)); espera(lambda: not gd.ocupado); zipe, = destino.iterdir(); assert recados[-1] == "Cópia feita." and not gd.copia["aviso"] and gd.copia["ultima"].endswith("1 guardada.")
clica("copiarAgora"); espera(lambda: not gd.ocupado); assert len(list(destino.iterdir())) == 1 and not falhas
ruim = destino / "outro.zip"; ruim.write_bytes(b"x"); gd.voltarCopia(url(ruim)); espera(lambda: not gd.ocupado); assert falhas.pop()[0] == "copia_ruim" and not gd.copia["volta"]
gd.voltarCopia(url(zipe)); espera(lambda: not gd.ocupado); assert gd.copia["volta"] and "Feche e abra" in recados[-1]
gira(0.2); assert acha(raiz.contentItem(), "voltarCopia").property("texto") == "Desistir"; clica("voltarCopia"); assert not gd.copia["volta"] and not copias.volta_pendente()
tela(CASA); assert not acha(raiz.contentItem(), "avisoCopia").isVisible()
""" + FIM)


def test_excluir_desfazer_lixeira_apagar_e_exportar():
    rodar(INICIO + """
f = na_ficha(0); clica("excluirEmpresa", f); assert existe()[0] and ponte.empresas.escolhida.get("id") != 7 and nome in recados[-1]
ponte.desfazerAviso(); gira(0.2); assert existe()[0] is None
for fim in (".json", ".txt"):
    gd.exportar(7, url(destino / ("dados" + fim))); assert nome in (destino / ("dados" + fim)).read_text(encoding="utf-8")
gd.exportar(7, url(destino / "dados.exe")); assert falhas.pop()[0] == "arquivo_invalido"
gd.excluir(7); aba_dados(); clica("recuperar-7"); assert existe()[0] is None and gd.lixeira == []
gd.excluir(7); gira(0.3); clica("apagar-7"); p = raiz.findChild(QObject, "confirmar"); assert nome in p.property("titulo" if p.property("titulo") else "title") and "14 cópias" in p.property("texto") and existe()
sim(); espera(lambda: not gd.ocupado); assert existe() is None and gd.lixeira == [] and recados[-1] == "Apagada de vez." and not falhas
""" + FIM)


def test_paradas_ha_6_meses_no_inicio():
    rodar(INICIO + """
velho = datas.mais_dias(db.agora(), -200); con.execute("UPDATE empresas SET movimento_em=? WHERE id IN (3,7,10,18)", (velho,)); gd.mudou.emit(); tela(CASA)
assert acha(raiz.contentItem(), "paradas").isVisible() and {p["id"] for p in gd.paradas} == {3, 7, 10}, "o cliente convertido fica fora"
clica("manter-3"); assert {p["id"] for p in gd.paradas} == {7, 10}
clica("apagarTodas"); assert existe() and existe()[0] is None, "so apaga com o ok"; sim(); espera(lambda: not gd.ocupado); assert existe() is None and existe(10) is None and existe(3) and recados[-1] == "2 apagadas de vez." and gd.paradas == []
""" + FIM)


def test_botao_do_proximo_passo():
    rodar(INICIO + """
f = na_ficha(0); assert not acha(f, "proximoPasso").isVisible() and acha(f, "criarAmostra").isVisible() and acha(f, "abrirWhatsapp").property("tipo") == "principal"
con.execute("UPDATE empresas SET etapa='follow_up' WHERE id=7"); ponte.empresas.atualizar(); gira(0.2); assert acha(f, "proximoPasso").property("texto") == "Marcar retorno" and acha(f, "abrirWhatsapp").property("tipo") == "secundario"
clica("proximoPasso", f); assert jan("pedirCompromisso").property("visible"); jan("pedirCompromisso").close()
con.execute("UPDATE empresas SET etapa='convertido' WHERE id=7"); ponte.empresas.atualizar(); gira(0.2); assert acha(f, "proximoPasso").property("texto") == "Cobrar" and not acha(f, "criarAmostra").isVisible()
""" + FIM)
