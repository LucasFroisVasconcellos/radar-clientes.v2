"""Agenda, ficha, roteiros, objecoes e conta do Google, pelo QML de verdade. Google e Gemini falsos."""
from tests.test_janela import rodar
from tests.test_tela_editor import COM, FIM

INICIO = COM + """
import json
from PySide6.QtCore import QUrl
from tests.test_google import Google, ir
from radar2 import chaves, segredos
from radar2.agenda import compromissos, google, sincronia
from radar2.dados import datas
from radar2.telas import ponte_conversa
ag, cv = ponte.agenda, ponte.conversa
for p in (ag, cv, ponte.empresas): p.falhou.connect(lambda c, m: falhas.append((c, m)))
recados = []; ponte.aviso.connect(lambda t, d: recados.append(t))
abertos = []
for p in (ag, ponte.empresas): p.abrir_fora = lambda u, **k: abertos.append(u)
def espera(como, s=6):
    fim = time.monotonic() + s
    while not como() and time.monotonic() < fim: gira(0.05)
    assert como(), (falhas, recados)
def sim(): gira(0.2); acha(raiz.findChild(QObject, "confirmar").property("contentItem"), "sim").acionado.emit(); gira(0.1)
def tela(n): raiz.setProperty("atual", n); app.sendPostedEvents(None, QEvent.Type.DeferredDelete); gira(0.3)
def clica(nome, onde=None):
    no = acha(onde or raiz.contentItem(), nome); assert no and no.isVisible(), nome
    no.acionado.emit(); gira(0.2)
def jan(n): return raiz.findChild(QObject, n)
def na_ficha(aba, extra=""):
    tela(1); ponte.empresas.escolher(7); gira(0.2)
    f = next(o for o in raiz.findChildren(QObject) if "Ficha_QMLTYPE" in o.metaObject().className())
    if extra: f.setProperty("extra", extra)
    acha(f, "marcarReuniao")
    a = next(o for o in f.childItems() if o.property("nomes") is not None and o.property("atual") is not None)
    a.setProperty("atual", aba); gira(0.3); return f
con.execute("DELETE FROM compromissos"); con.commit() if con.in_transaction else None
menu = raiz.property("menu"); menu = menu.toVariant() if hasattr(menu, "toVariant") else menu
AGENDA, MODELOS = (next(i for i, t in enumerate(menu) if t["arquivo"] == n) for n in ("Agenda", "Modelos"))
"""


def test_marcar_mudar_concluir_e_desfazer():
    rodar(INICIO + """
tela(AGENDA); assert ag.grupos == []
clica("novoCompromisso"); p = jan("pedirCompromisso"); assert p.property("visible"); d = p.property("contentItem")
acha(d, "compromisso-titulo").setProperty("texto", "Visita <b>negrito</b>"); acha(d, "compromisso-dia").setProperty("texto", "99/99")
clica("compromisso-guardar", d); assert falhas[-1][0] == "falta_dado" and p.property("visible")
hoje = datas.dia(db.agora()); amanha = hoje.fromordinal(hoje.toordinal() + 1)
acha(d, "compromisso-dia").setProperty("texto", f"{amanha:%d/%m}"); clica("compromisso-guardar", d); assert not p.property("visible")
ident = con.execute("SELECT id FROM compromissos").fetchone()[0]
assert ag.grupos == []; clica("avancar"); assert ag.grupos[0]["linhas"][0]["titulo"] == "Visita <b>negrito</b>" and "Amanhã" in ag.periodo
clica(f"amanha-{ident}"); assert ag.grupos == [] and compromissos.ler(con, ident)["inicio"] == datas.no_dia(amanha.fromordinal(amanha.toordinal() + 1), 14)
ponte.desfazerAviso(); gira(0.2); assert compromissos.ler(con, ident)["inicio"] == datas.no_dia(amanha, 14)
clica(f"feito-{ident}"); assert compromissos.ler(con, ident)["situacao"] == "feito"; ponte.desfazerAviso(); gira(0.2)
assert compromissos.ler(con, ident)["situacao"] == "aberto"
ag.abrirNoGoogle(ident); assert abertos[-1].startswith("https://calendar.google.com/")
con.execute("UPDATE compromissos SET inicio=?", (datas.mais_dias(db.agora(), -3),)); ag.andar(0); gira(0.2)
assert ag.grupos[0]["nome"] == "Atrasados"; clica(f"adiar-{ident}"); assert p.property("visible"); clica("compromisso-guardar", d)
assert compromissos.ler(con, ident)["inicio"] > db.agora()
""" + FIM)


def test_retornos_na_agenda_e_na_ficha():
    rodar(INICIO + """
ponte.empresas.mudarEtapa(7, "abordado"); gira(0.2)
if raiz.findChild(QObject, "confirmar") and raiz.findChild(QObject, "confirmar").property("visible"): sim()
tela(AGENDA); acha(raiz.contentItem(), "abasAgenda").setProperty("atual", 2); gira(0.2)
assert sum(len(g["linhas"]) for g in ag.grupos) == 3, ag.grupos
na_ficha(3); marcados = ag.daEmpresa(7); assert len(marcados) == 3; clica(f"feito-{marcados[0]['id']}")
assert len([m for m in ag.daEmpresa(7) if not m["feito"]]) == 2
clica("outroCompromisso"); p = jan("pedirCompromisso").property("p"); assert (p.toVariant() if hasattr(p, "toVariant") else p)["empresa"] == 7
""" + FIM)


def test_entrar_no_google_enviar_e_sair():
    rodar(INICIO + """
g = Google(); ag.sincronia.pedir = g
assert ag.google["situacao"] == "sem_arquivo"; ag.entrar(); assert falhas[-1][0] == "falta_chave" and not abertos
arquivo = pasta_dados() / "cliente.json"
arquivo.write_text(json.dumps({"web": {}})); ag.escolherArquivo(QUrl.fromLocalFile(str(arquivo))); assert falhas[-1][0] == "arquivo_invalido"
arquivo.write_text(json.dumps({"installed": {"client_id": "123-inventado.apps.googleusercontent.com", "client_secret": "segredo-inventado"}}))
ag.escolherArquivo(QUrl.fromLocalFile(str(arquivo))); assert ag.google["situacao"] == "sem_login" and arquivo.exists() and not abertos
from urllib.parse import parse_qs, urlsplit
ag.entrar(); assert abertos[-1].startswith("https://accounts.google.com/") and ag.google["situacao"] == "entrando"
ag.cancelarLogin(); espera(lambda: ag.google["situacao"] == "sem_login"); assert falhas[-1][0] == "login_cancelado"
ag.entrar(); q = {k: v[0] for k, v in parse_qs(urlsplit(abertos[-1]).query).items()}
assert ir(q["redirect_uri"] + f"?state={q['state']}&code=codigo-inventado")[0] == 200
espera(lambda: ag.google["situacao"] == "ligado")
hoje = datas.dia(db.agora()); compromissos.criar(con, "reuniao", "Reuniao inventada", datas.mais_dias(db.agora(), 1), db.agora())
ag.sincronia(con, db.agora())
assert len(g.eventos) == 1; ag.ver("semana"); assert "No Google" in json.dumps(ag.grupos, ensure_ascii=False)
bruto = (pasta_dados() / "dados.db").read_bytes(); assert b"renova-1" not in bruto and b"segredo-inventado" not in bruto
ag.sair(); sim(); espera(lambda: ag.google["situacao"] != "ligado"); assert len(g.eventos) == 1
""" + FIM)


def test_roteiro_na_ficha_guarda_a_ia_pede_ok_e_volta_ao_pronto():
    rodar(INICIO + """
nome = con.execute("SELECT nome FROM empresas WHERE id=7").fetchone()[0]
na_ficha(4, "Roteiros"); caixa = acha(raiz.contentItem(), "roteiro"); assert nome in caixa.property("text") and "{" not in caixa.property("text")
pedidos = []; certo, ponte_conversa.roteiros.ajustar, chave, ponte_conversa.chaves.segredo = ponte_conversa.roteiros.ajustar, lambda *a, **o: pedidos.append(1) or "Oi", ponte_conversa.chaves.segredo, lambda s: "x"
caixa.setProperty("text", "Meu jeito de falar"); gira(0.1); clica("ajustarRoteiro"); gira(0.3); assert not pedidos and caixa.property("text") == "Meu jeito de falar", "apagou sem perguntar o que faltava guardar"
raiz.findChild(QObject, "confirmar").close(); gira(0.2); cv.mudou.emit(); gira(0.1); assert caixa.property("text") == "Meu jeito de falar"
ponte_conversa.roteiros.ajustar, ponte_conversa.chaves.segredo = certo, chave; clica("guardarRoteiro")
assert cv.roteiro(7, "ligacao")["origem"] == "usuario" and nome in cv.roteiro(8, "ligacao")["texto"] or cv.roteiro(8, "ligacao")["origem"] == "pronto"
vistos = []; ponte_conversa.roteiros.ajustar = lambda molde, tipo, **o: (vistos.append((molde, o)), "Oi, aqui e da {empresa}?")[1]
ponte_conversa.chaves.segredo = lambda s: "chave-inventada"
clica("ajustarRoteiro"); assert not vistos, "ROT1: trocou sem perguntar"
sim(); espera(lambda: cv.roteiro(7, "ligacao")["origem"] == "ia"); gira(0.2)
assert nome in caixa.property("text") and nome not in json.dumps([vistos[0][0], vistos[0][1]]), "o nome nao vai para a IA"
clica("roteiroPronto"); sim(); assert cv.roteiro(7, "ligacao")["origem"] == "pronto"
acha(raiz.contentItem(), "abasRoteiro").setProperty("atual", 1); gira(0.2); antes = len(abertos)
clica("roteiroWhatsapp"); assert len(abertos) == antes + 1 and "wa.me" in abertos[-1] or falhas[-1][0] == "sem_telefone"
""" + FIM)


def test_objecoes_e_moldes_em_modelos():
    rodar(INICIO + """
na_ficha(4, "Objeções"); lista = cv.objecoes(7); assert len(lista) >= 6 and all("{fato}" not in o["provar"] for o in lista)
QMetaObject.invokeMethod(acha(raiz.contentItem(), "objecao-0"), "click"); gira(0.2)
tela(MODELOS)
abas = acha(raiz.contentItem(), "abasModelos"); abas.setProperty("atual", 1); gira(0.3)
caixa = acha(raiz.contentItem(), "roteiro"); caixa.setProperty("text", "Oi, {telefone}"); gira(0.1); clica("guardarRoteiro"); assert falhas[-1][0] == "texto_invalido"
caixa.setProperty("text", "Oi, {empresa}"); gira(0.1); clica("guardarRoteiro"); assert cv.roteiro(8, "ligacao")["texto"].startswith("Oi, ") and "{" not in cv.roteiro(8, "ligacao")["texto"]
abas.setProperty("atual", 2); gira(0.3); clica("novaObjecao"); j = jan("editarObjecao"); d = j.property("contentItem")
clica("objecao-guardar", d); assert falhas[-1][0] == "falta_dado" and j.property("visible")
acha(d, "objecao-titulo").setProperty("texto", "<i>Minha</i>")
for p in ("entender", "responder", "provar", "perguntar"): acha(d, "objecao-" + p).setProperty("text", "Texto " + p)
clica("objecao-guardar", d); assert not j.property("visible") and cv.objecoes(0)[-1]["titulo"] == "<i>Minha</i>"
cv.apagarObjecao({"id": cv.objecoes(0)[-1]["id"], "chave": ""}); sim(); assert cv.objecoes(0)[-1]["titulo"] != "<i>Minha</i>"
""" + FIM)
