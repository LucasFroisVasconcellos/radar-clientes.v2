"""Metas do mes: o alvo e digitado, o feito e sempre contado (V7)."""
from radar2.dados import datas, db
from radar2.empresas import inicio
from radar2.erros import ErroApp

TIPOS = {"contatos": "Contatos", "reunioes": "Reuniões", "vendas": "Vendas", "faturamento": "Faturamento"}


def gravar(con, tipo: str, alvo: int, agora: str) -> None:
    if tipo not in TIPOS or type(alvo) is not int or not 0 <= alvo <= 100_000_000:
        raise ErroApp("falta_dado", "Escreva a meta só com números.")
    # 0 vale "sem meta": a linha apagada faria voltar a do mes passado, entao as antigas saem junto
    mes = f"{datas.dia(agora):%Y-%m}"
    with db.escrita(con):
        if alvo:
            con.execute("INSERT INTO metas(mes,tipo,alvo) VALUES(?,?,?) ON CONFLICT(mes,tipo) DO UPDATE SET alvo=excluded.alvo", (mes, tipo, alvo))
        else:
            con.execute("DELETE FROM metas WHERE tipo=? AND mes<=?", (tipo, mes))


def resumo(con, agora: str) -> list[dict]:
    primeiro, depois = datas.mes(agora)
    entre = (datas.no_dia(primeiro), datas.no_dia(depois))
    feito = {"contatos": len(inicio.lista(con, "contatos", agora)), "faturamento": sum(x["centavos"] for x in inicio.lista(con, "vendas_pagas", agora)),
             "vendas": con.execute("SELECT count(*) FROM empresas WHERE excluido_em IS NULL AND fechado_em>=? AND fechado_em<?", entre).fetchone()[0],
             "reunioes": con.execute("SELECT count(*) FROM compromissos WHERE tipo='reuniao' AND situacao='feito' AND inicio>=? AND inicio<?", entre).fetchone()[0]}
    alvos = {t: con.execute("SELECT alvo FROM metas WHERE tipo=? AND mes<=? ORDER BY mes DESC LIMIT 1", (t, f"{primeiro:%Y-%m}")).fetchone() for t in TIPOS}
    return [{"tipo": t, "nome": n, "feito": feito[t], "alvo": alvos[t][0] if alvos[t] else 0, "dinheiro": t == "faturamento"} for t, n in TIPOS.items()]
