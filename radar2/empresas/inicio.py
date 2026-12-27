"""Tela inicial (V8): cada numero do mes e a soma ou a conta da lista que ele abre (INI1)."""
from datetime import timedelta

from radar2.dados import ajustes, datas
from radar2.erros import ErroApp

NUMEROS = {"contatos": "Contatos", "respostas": "Respostas", "sites": "Sites feitos", "vendas_pagas": "Vendas pagas", "a_receber": "A receber", "atrasado": "Atrasado"}
DINHEIRO = ("vendas_pagas", "a_receber", "atrasado")
PASSOS = [{"texto": "Traga do Radar antigo quem você já abordou", "tela": "Ajustes"}, {"texto": "Guarde a chave do Serper", "tela": "Ajustes"}, {"texto": "Faça a primeira busca", "tela": "Buscar"}]
_EMPRESAS = "SELECT id empresa_id, nome, cidade detalhe, 0 centavos FROM empresas WHERE excluido_em IS NULL AND {0}>=? AND {0}<? ORDER BY {0} DESC, id"
_COBRANCAS = "SELECT empresa_id, nome_cliente nome, descricao || ', vence em ' || strftime('%d/%m', vencimento) detalhe, valor_centavos centavos FROM cobrancas WHERE situacao=? AND {} ORDER BY vencimento, id"


def lista(con, ident: str, agora: str) -> list[dict]:
    primeiro, depois = datas.mes(agora)
    momentos, dias, hoje = (datas.no_dia(primeiro), datas.no_dia(depois)), (primeiro.isoformat(), depois.isoformat()), datas.dia(agora).isoformat()
    consultas = {
        "contatos": (_EMPRESAS.format("abordado_em"), momentos), "respostas": (_EMPRESAS.format("respondeu_em"), momentos),
        "sites": ("SELECT s.empresa_id, coalesce(e.nome, s.nome) nome, s.nome detalhe, 0 centavos FROM sites s LEFT JOIN empresas e ON e.id=s.empresa_id WHERE e.excluido_em IS NULL AND s.criado_em>=? AND s.criado_em<? ORDER BY s.criado_em DESC", momentos),
        "vendas_pagas": (_COBRANCAS.format("paga_em>=? AND paga_em<?"), ("paga", *dias)), "a_receber": (_COBRANCAS.format("1"), ("aberta",)), "atrasado": (_COBRANCAS.format("vencimento<?"), ("aberta", hoje)),
    }
    if ident not in consultas:
        raise ErroApp("filtro_invalido", "Esse número não existe.")
    return [dict(r) for r in con.execute(*consultas[ident])]


def hoje(con, agora: str) -> list[dict]:
    """O que venceu e o que e de hoje. Vencido continua aqui ate ser feito, adiado ou cancelado."""
    amanha = datas.no_dia(datas.dia(agora) + timedelta(days=1))
    return [{**dict(r), "quando": datas.falada(r["inicio"], agora), "atrasado": datas.dia(r["inicio"]) < datas.dia(agora)}
            for r in con.execute("SELECT id, empresa_id, tipo, titulo, detalhe, inicio FROM compromissos WHERE situacao='aberto' AND inicio<? ORDER BY inicio, id", (amanha,))]


def cobrar(con, agora: str) -> list[dict]:
    """Cobrancas que vencem hoje ou ja venceram (C3)."""
    hoje = datas.dia(agora)
    return [{"id": r["id"], "empresa_id": r["empresa_id"], "tipo": "cobranca", "titulo": f"Cobrar: {r['nome_cliente']}", "detalhe": r["descricao"], "quando": datas.dia_curto(datas.do_dia(r["vencimento"]), hoje), "atrasado": r["vencimento"] < hoje.isoformat()}
            for r in con.execute("SELECT id, empresa_id, nome_cliente, descricao, vencimento FROM cobrancas WHERE situacao='aberta' AND vencimento<=? ORDER BY vencimento, id", (hoje.isoformat(),))]


def resumo(con, agora: str) -> dict:
    vazio = not con.execute("SELECT EXISTS(SELECT 1 FROM empresas WHERE excluido_em IS NULL) OR EXISTS(SELECT 1 FROM cobrancas)").fetchone()[0]
    mes = []
    for ident, nome in NUMEROS.items():
        linhas = lista(con, ident, agora)
        mes.append({"id": ident, "nome": nome, "valor": sum(x["centavos"] for x in linhas) if ident in DINHEIRO else len(linhas), "dinheiro": ident in DINHEIRO})
    saldo = ajustes.ler(con, "serper_saldo")
    return {"vazio": vazio, "passos": PASSOS if vazio else [], "mes": mes, "hoje": hoje(con, agora) + cobrar(con, agora), "saldo_buscas": saldo if saldo >= 0 else None}
