"""Baixar a base, negocios recentes, dono na ficha e apagar, pelo QML de verdade. Receita e internet falsas."""
from tests.test_janela import rodar
from tests.test_tela_agenda import INICIO as COMUM
from tests.test_tela_editor import FIM

INICIO = COMUM + """
from functools import partial
from radar2 import rede
from radar2.dados import ajustes
from radar2.empresas import dono
from radar2.receita import baixar, importar
from radar2.telas import ponte_receita
from tests.receita_falsa import BASE, Receita, empresa, estab, socio
import datetime
dias = lambda n: f"{datas.dia(db.agora()) - datetime.timedelta(days=n):%Y%m%d}"
def servir(s):
    baixar.mais_novo.__defaults__ = (s,); importar.executar.__kwdefaults__["pedir"] = s; return s
MINHAS = [estab("11111111", fantasia="Lanchonete <b>Exemplo</b>", abertura=dias(5)), estab("22222222", fantasia="SALAO EXEMPLO", cnae="9602501", numero="77", fone="99990005", abertura=dias(80)), estab("33333333", fantasia="SEM FONE", numero="90", fone="", abertura=dias(10))]
srv = servir(Receita(Estabelecimentos0=MINHAS))
con.execute("INSERT OR IGNORE INTO municipios VALUES('3548906','SP','São Carlos','sao carlos')"); con.execute("INSERT OR IGNORE INTO municipios VALUES('3530805','SP','Moji Mirim','moji mirim')")
rec = ponte.receita; rec.falhou.connect(lambda c, m: falhas.append((c, m)))
NOVOS, AJUSTES = (next(i for i, t in enumerate(menu) if t["arquivo"] == n) for n in ("Novos", "Ajustes"))
def digita(onde, nome, valor): acha(onde, nome).setProperty("texto", valor)
def abre_e_baixa(cidades=("São Carlos",)):
    j = jan("baixarReceita"); d = j.property("contentItem"); assert j.property("visible"); acha(d, "receita-uf").setProperty("currentIndex", next(i for i, u in enumerate(ponte.buscar.ufs) if u["id"] == "SP"))
    for c in cidades: digita(d, "receita-cidade", c); clica("receita-juntar", d)
    espera(lambda: rec.previsao.get("da")); return j, d
def cheia():
    tela(NOVOS); clica("baixarPrimeira"); _, d = abre_e_baixa(); clica("receita-ir", d); espera(lambda: not rec.ocupado and len(rec.linhas) == 2)
"""


def test_baixar_filtrar_guardar_e_abrir_a_ficha():
    rodar(INICIO + """
tela(NOVOS); r = raiz.contentItem(); assert not rec.base and acha(r, "baixarPrimeira").isVisible() and not acha(r, "listaNovos").isVisible()
clica("baixarPrimeira"); j, d = abre_e_baixa(("Atlântida",)); assert j.property("cidades").toVariant() == [] if hasattr(j.property("cidades"), "toVariant") else not j.property("cidades")
digita(d, "receita-cidade", ""); abre_e_baixa(); assert "dezembro de 2026" in acha(d, "receita-previsao").property("text") and not srv.baixados, "nada baixa antes do ok"
clica("receita-ir", d); assert not j.property("visible"); espera(lambda: not rec.ocupado and len(rec.linhas) == 2)
assert acha(r, "dataDaBase").property("text") == "Dados até dezembro de 2026" and rec.linhas[0]["nome"] == "Lanchonete <b>Exemplo</b>" and "2 empresas" in rec.total
rec.filtrar("telefone", False); espera(lambda: len(rec.linhas) == 3); rec.filtrar("dias", 30.0); espera(lambda: len(rec.linhas) == 2); rec.filtrar("ramo", "cabeleireiros"); espera(lambda: rec.linhas == []); assert "período maior" in rec.total
rec.filtrar("dias", 90); espera(lambda: len(rec.linhas) == 1); rec.filtrar("ramo", ""); espera(lambda: len(rec.linhas) == 3); gira(0.2)
clica("guardar-11111111000100"); e = con.execute("SELECT id, no_funil, origem FROM empresas WHERE cnpj='11111111000100'").fetchone(); assert tuple(e)[1:] == (1, "receita") and "Guardada" in recados[-1]
gira(0.2); clica("guardar-11111111000100"); gira(0.4); assert raiz.property("atual") == 1 and ponte.empresas.escolhida["id"] == e["id"] and ponte.empresas.escolhida["semResposta"]
rec.conferirGoogle(e["id"]); assert falhas, "sem a chave do Serper, avisa e nao gasta"
""" + FIM)


def test_parar_continuar_desistir_e_cidade_duvidosa():
    rodar(INICIO + """
baixar.PEDACO = 60; lento = Receita(Estabelecimentos0=MINHAS); lento.antes = lambda s, u: time.sleep(0.3); servir(lento)
tela(NOVOS); clica("baixarPrimeira"); _, d = abre_e_baixa(("São Carlos", "Moji Mirim")); clica("receita-ir", d)
espera(lambda: "Baixando" in rec.progresso); gira(0.1); clica("pararReceita"); espera(lambda: not rec.ocupado); assert rec.parada and acha(raiz.contentItem(), "continuarReceita").isVisible()
lento.antes = None; clica("continuarReceita"); espera(lambda: not rec.ocupado, 30); assert rec.perguntas[0]["nome"] == "Moji Mirim" and rec.perguntas[0]["opcoes"][-1]["id"] == ""
gira(0.2); assert acha(raiz.contentItem(), "qualCidade").property("displayText") == "MOGI MIRIM"; clica("responderCidade"); espera(lambda: not rec.ocupado and bool(rec.base), 60); assert len(rec.base["cidades"]) == 2 and not rec.parada
lento.cair_em = len(lento.baixados) + 3; clica("baixarBase"); _, d = abre_e_baixa(()); clica("receita-ir", d); espera(lambda: not rec.ocupado); assert rec.parada and rec.base["ate"], "a base velha continua valendo"
clica("desistirReceita"); sim(); assert not rec.parada and rec.base["ate"] and not (pasta_dados() / "receita").exists()
""" + FIM)


def test_dono_empate_digitar_cnpj_e_apagar_a_base():
    rodar(INICIO + """
gemeas = [estab(r, fantasia="GEMEA", numero="55", fone="99990002") for r in ("77777777", "88888888")]
servir(Receita(Estabelecimentos0=[*MINHAS, *gemeas], Socios0=[*BASE["Socios0"], socio("77777777", "PRIMEIRA INVENTADA"), socio("88888888", "SEGUNDA INVENTADA")]))
tela(NOVOS); clica("baixarPrimeira"); _, d = abre_e_baixa(); clica("receita-ir", d); espera(lambda: not rec.ocupado and bool(rec.base))
con.execute("UPDATE empresas SET nome='Gemea', telefone_e164='+5516999990002', endereco='R. XV de Novembro, 55 - Centro', cidade='São Carlos', uf='SP', cnpj=NULL WHERE id=7"); ponte.empresas.atualizar()
f = na_ficha(0); clica("procurarDono", f); j = jan("escolherDono"); espera(lambda: j.property("visible")); d = j.property("contentItem"); gira(0.2)
assert "Mais de uma" in acha(d, "avisoDono").property("text") and not ponte.empresas.escolhida["dono"]; acha(d, "candidata-88888888000100").clicked.emit(); espera(lambda: ponte.empresas.escolhida["dono"] == "SEGUNDA INVENTADA")
assert acha(f, "seloDono").property("text") == "confirmado" and "Receita, dezembro de 2026" in ponte.empresas.escolhida["donoFonte"]
clica("digitarDono", f); digita(d, "dono-nome", "Ana <i>Inventada</i>"); clica("dono-guardar", d); assert acha(f, "dono").property("text") == "Ana <i>Inventada</i>" and not acha(f, "procurarDono").isVisible()
clica("digitarDono", f); clica("dono-guardar", d); assert not ponte.empresas.escolhida["dono"]
idos = []; dono.pela_cnpja.__defaults__ = (lambda m, u, **k: idos.append(u) or rede.Resposta(200, {}, b'{"company": {"partners": [{"name": "Dona Consultada"}]}}'),)
clica("digitarDono", f); digita(d, "dono-cnpj", "11.222.333/0001-80"); clica("dono-consultar", d); assert falhas[-1][0] == "campo_invalido" and not idos and j.property("visible")
digita(d, "dono-cnpj", "11.222.333/0001-81"); clica("dono-consultar", d); espera(lambda: ponte.empresas.escolhida["dono"] == "Dona Consultada"); assert acha(f, "seloDono").property("text") == "provável" and len(idos) == 1
antes = con.execute("SELECT count(*) FROM empresas").fetchone()[0]
tela(AJUSTES); acha(raiz.contentItem(), "abasAjustes").setProperty("atual", 2); gira(0.2); clica("apagarBase"); sim(); assert not rec.base and not importar.arquivo().exists() and con.execute("SELECT count(*) FROM empresas").fetchone()[0] == antes
ponte.ajustes.ajustar("receita_semanal", True); assert ajustes.ler(con, "receita_semanal") is True
""" + FIM)


def test_mes_novo_so_avisa():
    rodar(INICIO + """
cheia(); r = importar.abrir(); r.execute("INSERT OR REPLACE INTO conferencia VALUES(1,'2027-01',?)", (db.agora(),)); r.close(); rec.atualizar(); gira(0.2)
assert acha(raiz.contentItem(), "mesNovo").isVisible() and "janeiro de 2027" in acha(raiz.contentItem(), "mesNovo").property("text") and not rec.ocupado
""" + FIM)
