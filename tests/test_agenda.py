"""Compromissos, retornos e a ida ao Google, com um Google falso."""
import json
from datetime import date

import pytest

from radar2 import segredos
from radar2.agenda import compromissos, retornos, sincronia
from radar2.dados import ajustes, datas
from radar2.erros import ErroApp
from tests.apoio import N, banco, empresa
from tests.test_google import Google

DIA28 = "2026-12-28T17:00:00Z"


@pytest.fixture
def con(tmp_path, monkeypatch):
    guardado = {}
    monkeypatch.setattr(segredos, "ler", lambda *_a: dict(guardado))
    monkeypatch.setattr(segredos, "gravar", lambda novos, *_a: guardado.update(novos))
    c = banco(tmp_path)
    yield c
    c.close()


class Entrou:
    @staticmethod
    def esperar():
        return "renova-1"


def ligar(con, g):
    sincronia.guardar_conta({"id": "123-inventado.apps.googleusercontent.com", "segredo": "segredo-inventado"})
    sincronia.conectar(con, Entrou, N, pedir=g)


def situacoes(con):
    return [r[0] for r in con.execute("SELECT google_situacao FROM compromissos ORDER BY id")]


def test_AGE1_retornos_uma_vez_as_10h(con):
    e = empresa(con)
    assert len(retornos.criar(con, e, 1, N)) == 3 and retornos.criar(con, e, 1, N) == []
    assert [datas.falada(r["inicio"], N) for r in compromissos.retornos(con)] == ["27/12, 10h", "01/01/2027, 10h", "08/01/2027, 10h"]


def test_AGE4_perto_da_meia_noite(con):
    compromissos.criar(con, "outro", "Tarde da noite", datas.no_dia(date(2026, 12, 28), 23, 59), N)
    compromissos.criar(con, "outro", "Meia-noite", datas.no_dia(date(2026, 12, 29)), N)
    assert [c["titulo"] for c in compromissos.no_periodo(con, date(2026, 12, 28), 1)] == ["Tarde da noite"] and [c["titulo"] for c in compromissos.no_periodo(con, date(2026, 12, 29), 1)] == ["Meia-noite"]


def test_adiar_concluir_e_reabrir(con):
    ident = compromissos.criar(con, "ligacao", "  Ligar   para ", DIA28, N, empresa_id=empresa(con))
    assert compromissos.adiar(con, ident, "2026-12-30T17:00:00Z", N) == DIA28
    compromissos.concluir(con, ident, "feito")
    with pytest.raises(ErroApp):
        compromissos.adiar(con, ident, DIA28, N)
    compromissos.reabrir(con, ident)
    assert compromissos.ler(con, ident)["titulo"] == "Ligar para"
    bloqueada = empresa(con, etapa="nao_contatar", telefone_e164=None)
    for ruim in (("ligacao", "", DIA28, {}), ("festa", "x", DIA28, {}), ("outro", "x", "2026-12-25T16:00:00Z", {}), ("outro", "x", "amanha", {}), ("outro", "x", DIA28, {"empresa_id": 999}), ("outro", "x", DIA28, {"empresa_id": bloqueada})):
        with pytest.raises(ErroApp):
            compromissos.criar(con, *ruim[:3], N, **ruim[3])
    con.execute("UPDATE compromissos SET inicio='2026-12-20T10:00:00Z'")
    assert [c["id"] for c in compromissos.atrasados(con, N)] == [ident]


def test_link_sem_login_so_titulo_hora_e_o_que_fazer(con):
    ident = compromissos.criar(con, "reuniao", "Reunião & café", DIA28, N, detalhe="Mostrar a amostra", empresa_id=empresa(con))
    url = compromissos.link_google(compromissos.ler(con, ident))
    assert url.startswith("https://calendar.google.com/calendar/render?") and "20261228T170000Z%2F20261228T173000Z" in url and "%26" in url and "90000" not in url


def test_AGE2_sem_internet_espera_e_vai_uma_vez(con):
    g, hora = Google(), [0.0]
    ligar(con, g)
    compromissos.criar(con, "outro", "Um", DIA28, N)
    s = sincronia.Sincronia(g, lambda: hora[0])
    g.falha = "sem_internet"
    vezes = []
    for _ in range(40 * 60):
        antes = len(g.pedidos)
        s(con, N)
        if len(g.pedidos) > antes:
            vezes.append(hora[0])
        hora[0] += 1
    assert vezes == [0, 60, 360, 2160] and s.erro[0] == "sem_internet" and situacoes(con) == ["nao"]
    g.falha = ""
    s = sincronia.Sincronia(g, lambda: hora[0])
    s(con, N)
    s(con, N)
    assert len(g.eventos) == 1 and situacoes(con) == ["ok"] and s.erro == ("", "")


def test_AGE2_caiu_depois_de_enviar_nao_duplica(con):
    g = Google()
    ligar(con, g)
    ident = compromissos.criar(con, "outro", "Um", DIA28, N)
    sincronia.passar(con, N, pedir=g)
    con.execute("UPDATE compromissos SET google_situacao='pendente'")
    compromissos.adiar(con, ident, "2026-12-30T17:00:00Z", N)
    sincronia.passar(con, N, pedir=g)
    assert [e["start"]["dateTime"] for e in g.eventos.values()] == ["2026-12-30T17:00:00Z"] and situacoes(con) == ["ok"]


def test_AGE5_cancelar_apaga_so_o_que_o_app_criou(con):
    g = Google()
    ligar(con, g)
    um, dois = (compromissos.criar(con, "outro", t, DIA28, N) for t in ("Um", "Dois"))
    g.eventos["dele"] = {"id": "dele", "status": "confirmed"}
    sincronia.passar(con, N, pedir=g)
    compromissos.concluir(con, um, "cancelado")
    sincronia.passar(con, N, pedir=g)
    assert {k: v["status"] for k, v in g.eventos.items()} == {"dele": "confirmed", f"radar{um:08d}": "cancelled", f"radar{dois:08d}": "confirmed"}
    compromissos.reabrir(con, um)
    sincronia.passar(con, N, pedir=g)
    assert g.eventos[f"radar{um:08d}"]["status"] == "confirmed" and sincronia.passar(con, N, pedir=g) == 0


def test_AGE3_login_vencido_para_e_entrar_de_novo_usa_a_mesma_agenda(con):
    g = Google()
    ligar(con, g)
    compromissos.criar(con, "outro", "Um", DIA28, N)
    s = sincronia.Sincronia(g)
    g.falha = "pedido_recusado"
    s(con, N)
    quantos = len(g.pedidos)
    s(con, N)
    assert s.erro[0] == "login_vencido" and "Entre de novo" in s.erro[1] and len(g.pedidos) == quantos
    g.falha = ""
    criadas = sum(p[1] == "/calendar/v3/calendars" for p in g.pedidos)
    sincronia.conectar(con, Entrou, N, pedir=g)
    s.zerar()
    s(con, N)
    assert situacoes(con) == ["ok"] and sum(p[1] == "/calendar/v3/calendars" for p in g.pedidos) == criadas


def test_nada_vai_sem_ele_ligar_e_sair_para(con):
    g = Google()
    compromissos.criar(con, "outro", "Um", DIA28, N)
    sincronia.Sincronia(g)(con, N)
    assert g.pedidos == []
    ligar(con, g)
    sincronia.sair(con, N, pedir=g)
    quantos = len(g.pedidos)
    sincronia.Sincronia(g)(con, N)
    assert len(g.pedidos) == quantos and "renova" not in sincronia.conta() and ajustes.ler(con, "agenda_google") is False and g.pedidos[-1][1] == "/revoke"


def test_so_vai_o_combinado(con):
    g = Google()
    ligar(con, g)
    retornos.criar(con, empresa(con), 1, N)
    sincronia.passar(con, N, pedir=g)
    foi = json.dumps(list(g.eventos.values()), ensure_ascii=False)
    assert "Padaria Inventada" in foi and "sem resposta" in foi and "90000" not in foi and "Vila Exemplo" not in foi
