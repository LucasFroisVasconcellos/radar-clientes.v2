"""Pix de teste, cobranca, recibo, metas, indicacoes, precos e entrega, pelo QML de verdade."""
from tests.test_janela import rodar
from tests.test_tela_agenda import INICIO as COMUM
from tests.test_tela_editor import FIM

INICIO = COMUM + """
from radar2.dados import ajustes, dinheiro as D
din = ponte.dinheiro; din.falhou.connect(lambda c, m: falhas.append((c, m)))
con.execute("DELETE FROM cobrancas"); PIX = {}
def com_pix(testado=True):
    chaves.guardar("pix", {"tipo": "email", "chave": "inventada@exemplo.com.br", "nome": "Pessoa Inventada", "cidade": "Vila Exemplo"})
    if testado: din.pixCaiu()
    din.atualizar()
def texto(onde, nome, valor): acha(onde, nome).setProperty("texto", valor)
def ir(arquivo): tela(next(i for i, t in enumerate(menu) if t["arquivo"] == arquivo))
"""


def test_sem_pix_de_teste_nada_e_liberado():
    rodar(INICIO + """
ir("Cobrancas"); assert din.pix == "sem_chave" and acha(raiz.contentItem(), "pixAjustes").isVisible()
din.nova(0, ""); assert falhas[-1][0] == "falta_pix" and not jan("novaCobrancaJanela").property("visible")
com_pix(False); gira(0.2); assert din.pix == "sem_teste"; din.nova(0, ""); assert falhas[-1][0] == "falta_pix"
assert not din.criar({"valor": "250", "forma": "vista"}) and con.execute("SELECT count(*) FROM cobrancas").fetchone()[0] == 0
clica("pixTeste"); d = jan("verCobranca").property("contentItem"); assert acha(d, "qrPix").property("sourceSize").width() > 100
clica("copiarCodigo", d); assert "54040.01" in app.clipboard().text() and "inventada@exemplo.com.br" in app.clipboard().text()
clica("pixCaiu", d); assert din.pix == "pronto"
chaves.guardar("pix", {"tipo": "email", "chave": "outra@exemplo.com.br", "nome": "Pessoa Inventada", "cidade": "Vila Exemplo"}); assert din.pix == "sem_teste", "chave nova pede teste novo"
bruto = (pasta_dados() / "dados.db").read_bytes(); assert b"exemplo.com.br" not in bruto
""" + FIM)


def test_cobrar_em_duas_partes_pagar_e_desmarcar():
    rodar(INICIO + """
com_pix(); ir("Cobrancas"); clica("novaCobranca"); j = jan("novaCobrancaJanela"); d = j.property("contentItem")
clica("cobranca-guardar", d); assert falhas[-1][0] == "falta_dado" and j.property("visible")
texto(d, "cobranca-cliente", "Cliente <b>X</b>"); texto(d, "cobranca-valor", "250,01"); acha(d, "cobranca-guardar").acionado.emit(); gira(0.2)
assert not j.property("visible") and con.execute("SELECT count(*), sum(valor_centavos) FROM cobrancas").fetchone()[:] == (2, 25001)
v = jan("verCobranca"); d = v.property("contentItem"); assert v.property("visible") and "125,01" in v.property("title") and "Cliente <b>X</b>" in acha(d, "mensagemCobranca").property("text")
texto(d, "pagou-dia", "99/99"); clica("marcarPaga", d); assert falhas[-1][0] == "falta_dado"
import datetime; hoje = datas.dia(db.agora()); texto(d, "pagou-dia", f"{hoje:%d/%m}"); clica("marcarPaga", d)
recibo = pasta_dados() / "recibos" / "recibo-0001.pdf"; assert recibo.read_bytes().startswith(b"%PDF") and v.property("visible") and acha(d, "desmarcar").isVisible()
din.ver("pagas"); assert len(din.linhas) == 1 and "recibo 1" in din.linhas[0]["quando"] and "125,01" in din.total
texto(d, "motivoDesmarcar", "engano"); clica("desmarcar", d); assert not recibo.exists() and din.linhas == []
din.ver("abertas"); assert len(din.linhas) == 2; ident = din.linhas[0]["id"]
din.cancelar(ident); assert len(din.linhas) == 1; ponte.desfazerAviso(); gira(0.1); assert len(din.linhas) == 2
""" + FIM)


def test_vender_oferece_a_cobranca_e_mensalidade():
    rodar(INICIO + """
com_pix(); na_ficha(2); assert ponte.empresas.mudarComDado(7, "convertido", {"valor": "250,00"}); gira(0.3)
j = jan("novaCobrancaJanela"); d = j.property("contentItem"); assert j.property("visible") and acha(d, "cobranca-valor").property("texto") == "250,00"
acha(d, "cobranca-forma").setProperty("currentIndex", 2); acha(d, "cobranca-forma").activated.emit(2); gira(0.1); assert acha(d, "cobranca-valor").property("texto") == "30,00"
texto(d, "cobranca-diaMes", "31"); clica("cobranca-guardar", d); assert falhas[-1][0] == "falta_dado"
hoje = datas.dia(db.agora()); comeca = datas.do_texto(acha(d, "cobranca-comeca").property("texto"), hoje); assert (comeca - hoje).days == 30, "30 dias depois da entrega"
texto(d, "cobranca-comeca", f"{hoje:%d/%m/%Y}"); texto(d, "cobranca-diaMes", str(min(hoje.day, 28))); clica("cobranca-guardar", d); assert not j.property("visible"), falhas
din.ver("mensais"); assert len(din.linhas) == 1 and "30,00 por mês" in din.total
if hoje.day <= 28: assert len(din.daEmpresa(7)) == 1 and any(x["tipo"] == "cobranca" for x in ponte.inicio.resumo["hoje"])
din.encerrarMensal(din.linhas[0]["id"], "X"); sim(); assert din.linhas == []
""" + FIM)


def test_metas_indicacoes_e_precos():
    rodar(INICIO + """
com_pix(); ir("Metas"); campo = acha(raiz.contentItem(), "meta-contatos"); campo.setProperty("text", "abc"); campo.editingFinished.emit(); assert falhas[-1][0] == "falta_dado" and campo.property("text") == ""
campo.setProperty("text", "20"); campo.editingFinished.emit(); gira(0.2); assert ponte.inicio.resumo["metas"][0].endswith("de 20")
campo = acha(raiz.contentItem(), "meta-faturamento"); campo.setProperty("text", "1.000,00"); campo.editingFinished.emit(); gira(0.1)
assert next(m for m in din.metas if m["tipo"] == "faturamento")["alvo"] == 100000
con.execute("UPDATE empresas SET no_funil=1 WHERE id=7"); ir("Indicacoes"); clica("novaIndicacao"); j = jan("pedirIndicacao"); d = j.property("contentItem")
clica("indicacao-guardar", d); assert falhas[-1][0] == "falta_dado"
texto(d, "indicacao-quem", "Quem Indicou"); cx = acha(d, "indicacao-empresa")
cx.setProperty("currentIndex", next(i for i, e in enumerate(din._modelo_clientes.linhas()) if e["id"] == 7)); clica("indicacao-guardar", d); assert not j.property("visible"), falhas
i = din.indicacoes[0]; assert i["regra"] == "10%" and i["empresa"] == 7 and not i["podePagar"]
assert din.criar({"pedido": "a" * 32, "empresa": 7, "nome": "", "descricao": "Site", "valor": "300", "forma": "vista", "dia1": f"{datas.dia(db.agora()):%d/%m}"}); jan("verCobranca").close()
din.pagar(con.execute("SELECT id FROM cobrancas").fetchone()[0], f"{datas.dia(db.agora()):%d/%m}"); gira(0.2)
assert din.indicacoes[0]["devido"] == "R$ 30,00"; clica(f"pagarComissao-{i['id']}"); assert din.indicacoes[0]["paga"]; ponte.desfazerAviso(); assert not din.indicacoes[0]["paga"]
ir("Modelos"); acha(raiz.contentItem(), "abasModelos").setProperty("atual", 3); gira(0.4)
texto(raiz.contentItem(), "piso-simples", "1001"); clica("guardarPreco-simples"); assert falhas[-1][0] == "preco_invalido"
texto(raiz.contentItem(), "piso-simples", "120"); clica("guardarPreco-simples"); assert next(p for p in din.precos() if p["id"] == "simples")["piso"] == "120,00"
""" + FIM)


def test_entregar_o_site():
    rodar(INICIO + """
ent = ponte.entrega; ent.falhou.connect(lambda c, m: falhas.append((c, m))); cria()
acha(raiz.contentItem(), "enviar").acionado.emit(); gira(0.4); clica("entregar", jan("enviarSite").property("contentItem"))
j = jan("entregarSite"); d = j.property("contentItem"); assert j.property("visible") and not acha(d, "fazerPasta").property("enabled")
doc_ = versoes.ler(con, ed._id)
for s in doc_["secoes"]:
    for i in s["itens"]: i["exemplo"] = False
con.execute("UPDATE site_versoes SET conteudo=?", (json.dumps(doc_, ensure_ascii=False),)); projetos.aprovar(con, ed._id, db.agora()); ed.abrirSite(ed._id); ent.abrir(); gira(0.3)
clica("fazerPasta", d); assert falhas[-1][0] == "falta_conferir"
acha(d, "contatoCerto").setProperty("checked", True); clica("fazerPasta", d); espera(lambda: not ent.ocupado and ent.dados["entregue"]); gira(0.2)
pasta = next((pasta_dados() / "entregas").iterdir()); assert (pasta / "index.html").is_file() and (pasta / "LEIA-ME.txt").is_file()
abertas = []; ent.abrir_pasta = abertas.append; clica("abrirEntrega", d); assert abertas == [pasta]
texto(d, "entrega-dominio", "https://x"); clica("guardarRenovacao", d); assert falhas[-1][0] == "falta_dado"
longe = datas.dia(datas.mais_dias(db.agora(), 200)); texto(d, "entrega-dominio", "exemplo-inventado.com.br"); texto(d, "entrega-renovaDominio", f"{longe:%d/%m/%Y}"); clica("guardarRenovacao", d)
assert con.execute("SELECT count(*) FROM compromissos WHERE tipo='renovacao'").fetchone()[0] == 2 and any(s["situacaoNome"] == "Entregue" for s in ed.sites), ed.sites
""" + FIM)


def test_ficha_rola_ate_o_fim_da_aba_aberta():
    rodar(INICIO + """
com_pix(); hoje = datas.dia(db.agora()).strftime("%d/%m")
for n in range(16): assert din.criar({"pedido": f"{n:032x}"[::-1], "empresa": 7, "descricao": "Site", "valor": "300", "forma": "vista", "dia1": hoje})
jan("verCobranca").close(); na_ficha(2); ponte.empresas.atualizar(); gira(0.3); assert len(din.daEmpresa(7)) == 16
botao = acha(raiz.contentItem(), "cobrarEmpresa"); rolo = botao
while rolo.property("contentHeight") is None: rolo = rolo.parentItem()
assert rolo.property("contentHeight") > 16 * 48 + 100
""" + FIM)
