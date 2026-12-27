"""Buscar de ponta a ponta na tela: previsao, busca com rede falsa, guardar, WhatsApp. Nada sai do PC."""
import sys

import pytest

from tests.test_janela import ABRE, rodar

so_windows = pytest.mark.skipif(sys.platform != "win32", reason="a cifra das chaves so existe no Windows")
TELA = """
import json
from radar2 import chaves
from radar2.busca import cidades, serper, servico
from radar2.empresas import analise
from radar2.rede import Resposta
from radar2.telas import ponte as base
from tests.apoio import lugar, povoar
pedidos, abertos = [], []
def rede(metodo, url, **k):
    pedidos.append((metodo, url, k.get("corpo")))
    if url.endswith("/account"): r = {"balance": 100}
    elif "ibge" in url: r = [{"id": 3500001, "nome": "Vila Exemplo"}, {"id": 3500002, "nome": "Vila Modelo"}]
    else:
        n = k["corpo"].get("page", 1)
        r = {"places": [lugar(i, website="https://loja.exemplo.com" if i == 1 else None) for i in range(n * 20 - 19, n * 20 + 1)], "credits": 3}
    return Resposta(200, {}, json.dumps(r).encode())
servico.executar.__kwdefaults__["pedir"] = rede
serper.saldo.__defaults__ = (rede,)
cidades.garantir.__defaults__ = (rede,)
analise.varias.__kwdefaults__.update(internet=lambda: True, olhar=lambda s, r, **k: analise._resposta("bom", abre="sim", ssl="sim", celular="sim", contato="sim", meta="sim"))
base.QDesktopServices = type("Falso", (), {"openUrl": staticmethod(lambda u: abertos.append(u.toString()) or True)})
""" + ABRE + """
def ate(cond, s=10):
    fim = time.monotonic() + s
    while not cond():
        assert time.monotonic() < fim, ("demorou", avisos)
        app.processEvents(); time.sleep(0.005)
def tela(): return raiz.findChild(QObject, "tela").property("item")
def ver(nome): return acha(raiz, nome) or raiz.findChild(QObject, nome)
def texto(nome): return ver(nome).property("text")
def clica(nome): ver(nome).acionado.emit(); gira(0.05)
def abre(i): raiz.setProperty("atual", i); gira(0.2)
recados = []
ponte.aviso.connect(lambda t, d: recados.append(t))
"""
FIM = """
del motor
assert not avisos, avisos
print("ok")
"""


def test_vazio_diz_o_proximo_passo_e_sem_chave_explica():
    rodar(TELA + """
abre(1)
assert ver("vaziaBuscar").property("visible")
clica("vaziaBuscar"); gira(0.4)
assert "chave do Serper" in texto("busca-previsao") and ver("busca-chave").property("visible") and not ver("busca-ir").property("visible")
assert not [p for p in pedidos if "serper" in p[1]]
clica("busca-chave"); gira(0.3)
assert raiz.property("atual") == 10
""" + FIM)


@so_windows
def test_BUS1_BUS2_da_previsao_ao_funil():
    rodar(TELA + """
chaves.guardar("serper", {"chave": "serper-inventada-123456"})
abre(1); clica("abrirBusca")
ate(lambda: any("account" in p[1] for p in pedidos) and any("ibge" in p[1] for p in pedidos))
ate(lambda: ponte.buscar.sugerir("SP", "vila"))
assert [c["nome"] for c in ponte.buscar.sugerir("SP", "vila")] == ["Vila Exemplo", "Vila Modelo"]
ver("busca-ramo").setProperty("texto", "Barbearia"); ver("busca-cidade").setProperty("texto", "Vila Exemplo")
ver("busca-ramo").mexido.emit()
ate(lambda: "gastar até 6" in texto("busca-previsao") and "Você tem 100" in texto("busca-previsao"))
assert not [p for p in pedidos if p[0] == "POST"], "buscou antes de confirmar"
clica("busca-ir")
ate(lambda: not ponte.buscar.ocupado and ponte.empresas.total == 40)
assert len([p for p in pedidos if p[0] == "POST"]) == 2 and "Resultado: Barbearia em Vila Exemplo" == texto("andamento")
con = ponte.banco.con
assert con.execute("SELECT situacao_site FROM empresas WHERE site IS NOT NULL").fetchone()[0] == "bom" and con.execute("SELECT count(*) FROM empresas WHERE no_funil=1").fetchone()[0] == 0
lista = ver("listaEmpresas"); lista.forceActiveFocus()
QTest.keyClick(raiz, Qt.Key.Key_Down); QTest.keyClick(raiz, Qt.Key.Key_Space); gira(0.1)
assert ponte.empresas.marcadas == 1 and texto("rodape") == "1 marcadas"
clica("guardarMarcadas")
assert con.execute("SELECT count(*) FROM empresas WHERE no_funil=1").fetchone()[0] == 1 and recados[-1] == "1 empresa foi para o funil."
clica("verTodas"); assert ponte.empresas.total == 1
clica("abrirBusca"); ate(lambda: "não gasta nada" in texto("busca-previsao"))
clica("busca-ir"); gira(0.2)
assert ponte.empresas.total == 40 and len([p for p in pedidos if p[0] == "POST"]) == 2
""" + FIM)


@so_windows
def test_BUS4_parar_e_continuar():
    rodar(TELA + """
chaves.guardar("serper", {"chave": "serper-inventada-123456"})
abre(1)
def lenta(*a, **k): time.sleep(0.3); return rede(*a, **k)
servico.executar.__kwdefaults__["pedir"] = lenta
ponte.buscar.prever({"uf": "SP", "cidade": "Vila Exemplo", "bairro": "", "ramo": "Barbearia", "quantidade": 60})
assert ponte.buscar.buscar(False) is True
gira(0.1); clica("pararBusca")
ate(lambda: not ponte.buscar.ocupado)
assert ponte.empresas.total == 20 and "parou na página 1 de 3" in texto("andamento")
clica("continuarBusca"); ate(lambda: not ponte.buscar.ocupado)
assert ponte.empresas.total == 60 and [p[2].get("page", 1) for p in pedidos if p[0] == "POST"] == [1, 2, 3] and not ponte.buscar.parada
assert ponte.banco.con.execute("SELECT count(*), min(situacao), max(creditos) FROM buscas").fetchone()[:] == (1, "completa", 9)
""" + FIM)


def test_FUN4_V4_so_o_sim_marca_abordado():
    rodar(TELA + """
povoar(ponte.banco.con); abre(1)
ident = ponte.empresas.escolhida["id"]
e = lambda: ponte.banco.con.execute("SELECT etapa FROM empresas WHERE id=?", (ident,)).fetchone()[0]
ponte.banco.con.execute("UPDATE empresas SET etapa='base' WHERE id=?", (ident,)); ponte.empresas.atualizar(); gira(0.1)
clica("abrirWhatsapp"); gira(0.3)
assert len(abertos) == 1 and abertos[0].startswith("https://wa.me/55169") and e() == "base"
d = ver("confirmar"); assert d.property("visible") and d.property("title") == "Você enviou a mensagem?"
d.close(); gira(0.3); assert e() == "base"
clica("abrirWhatsapp"); gira(0.3); acha(ver("confirmar").property("contentItem"), "sim").acionado.emit(); gira(0.2)
assert e() == "abordado" and ver("respondeu").property("visible")
ponte.desfazerAviso(); gira(0.1); assert e() == "base"
""" + FIM)


def test_FUN5_nota_e_edicao_pela_ficha():
    rodar(TELA + """
povoar(ponte.banco.con); abre(1)
campo = ver("notaRapida"); campo.setProperty("text", "Falar com a dona"); campo.forceActiveFocus(); QTest.keyClick(raiz, Qt.Key.Key_Return); gira(0.1)
assert campo.property("text") == "" and ponte.empresas.escolhida["notas"][0]["texto"] == "Falar com a dona"
f = dict(ponte.empresas.escolhida)
form = ver("formEmpresa"); QMetaObject.invokeMethod(ver("formEmpresa"), "open"); gira(0.3); form.close(); gira(0.2)
assert ponte.empresas.editar(f["versao"], {"nome": "Nome certo", "ramo": f["ramo"]}) is True
r = ponte.banco.con.execute("SELECT nome, campos_editados FROM empresas WHERE id=?", (f["id"],)).fetchone()
assert tuple(r) == ("Nome certo", '["nome"]')
assert ponte.empresas.editar(f["versao"], {"nome": "Outro"}) is False and "atualizei" in recados[-1]
""" + FIM)
