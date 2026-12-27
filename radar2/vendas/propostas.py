"""Propostas preservam os dados combinados, mesmo após mudar a ficha ou a tabela."""
import json
from datetime import timedelta

from radar2.dados import datas, db
from radar2.erros import ErroApp
from radar2.vendas import precos

VALIDADE_DIAS = 7
PAGAMENTOS = {
    "metade": "Metade para começar e metade com o site pronto e aprovado, por Pix",
    "vista": "Tudo no Pix, antes de começar",
}


def partes(total, pagamento) -> list[int]:
    if not isinstance(pagamento, str) or pagamento not in PAGAMENTOS:
        raise ErroApp("preco_invalido", "Escolha metade ou tudo à vista por Pix.")
    if type(total) is not int or not 1 <= total <= 10_000_000:
        raise ErroApp("preco_invalido", "Informe um valor entre R$ 0,01 e R$ 100.000,00.")
    return [(total + 1) // 2, total // 2] if pagamento == "metade" else [total]


def criar(con, empresa_id, agora, *, site_id, modelo, total, incluso, prazo_dias, ajustes, pagamento, meu_nome, meu_contato) -> int:
    precos.validar(modelo, preco=total, piso=0, incluso=incluso, prazo_dias=prazo_dias, ajustes=ajustes)
    partes(total, pagamento)
    if not isinstance(meu_nome, str) or not meu_nome.strip():
        raise ErroApp("falta_ajuste", "Preencha seu nome em Ajustes, Limites e serviços.")
    if not isinstance(meu_contato, str):
        raise ErroApp("falta_ajuste", "Confira seu contato em Ajustes, Limites e serviços.")
    if not datas.valida(agora):
        raise ErroApp("data_invalida", "Confira a data e tente criar a proposta novamente.")
    validade = (datas.dia(agora) + timedelta(days=VALIDADE_DIAS)).isoformat()
    with db.escrita(con):
        empresa = con.execute("SELECT nome, etapa FROM empresas WHERE id=? AND excluido_em IS NULL", (empresa_id,)).fetchone()
        if empresa is None:
            raise ErroApp("empresa_nao_encontrada", "Empresa não encontrada. Selecione outra ficha.")
        if empresa["etapa"] == "nao_contatar":
            raise ErroApp("nao_contatar", "Esta empresa está marcada como não contatar. Selecione outra ficha.")
        if site_id is not None and con.execute("SELECT id FROM sites WHERE id=? AND empresa_id=?", (site_id, empresa_id)).fetchone() is None:
            raise ErroApp("site_invalido", "Selecione um site desta empresa ou crie a proposta sem site.")
        dados = {
            "empresa": empresa["nome"], "modelo": modelo, "nome_modelo": precos.tabela(con)[modelo]["nome"],
            "incluso": list(incluso), "nao_incluso": list(precos.NAO_INCLUSO), "prazo_dias": prazo_dias,
            "ajustes": ajustes, "pagamento": pagamento, "forma_pagamento": PAGAMENTOS[pagamento],
            "meu_nome": meu_nome.strip(), "meu_contato": meu_contato,
        }
        cursor = con.execute(
            "INSERT INTO propostas(empresa_id,site_id,dados,total_centavos,validade,criado_em) VALUES(?,?,?,?,?,?)",
            (empresa_id, site_id, json.dumps(dados, ensure_ascii=False), total, validade, agora),
        )
        con.execute("INSERT INTO eventos_empresa(empresa_id,tipo,para,criado_em) VALUES(?,'proposta','criada',?)", (empresa_id, agora))
        return cursor.lastrowid


def _dados(linha) -> dict:
    return {**json.loads(linha["dados"]), "id": linha["id"], "empresa_id": linha["empresa_id"], "site_id": linha["site_id"],
            "total": linha["total_centavos"], "validade": linha["validade"], "criado_em": linha["criado_em"]}


def ler(con, ident) -> dict:
    linha = con.execute("SELECT * FROM propostas WHERE id=?", (ident,)).fetchone()
    if linha is None:
        raise ErroApp("proposta_nao_encontrada", "Proposta não encontrada. Selecione outra proposta.")
    return _dados(linha)


def listar(con, empresa_id) -> list[dict]:
    return [_dados(linha) for linha in con.execute("SELECT * FROM propostas WHERE empresa_id=? ORDER BY criado_em DESC, id DESC", (empresa_id,))]
