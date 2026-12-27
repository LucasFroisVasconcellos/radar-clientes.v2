"""Quem indicou cliente e a comissao, que so existe depois de pago (V7, COB6)."""
from radar2.dados import datas, db
from radar2.dados.textos import limpar
from radar2.erros import ErroApp

_ABERTA = "EXISTS(SELECT 1 FROM cobrancas c WHERE c.empresa_id=i.empresa_id AND c.contrato_id IS NULL AND c.situacao='aberta')"


def _limpa(quem, contato, tipo, valor) -> tuple:
    quem, contato = limpar(quem, 80), limpar(contato, 80)
    if not quem:
        raise ErroApp("falta_dado", "Escreva quem indicou.")
    if tipo not in ("percentual", "fixo") or type(valor) is not int or not 1 <= valor <= (10_000 if tipo == "percentual" else 10_000_000):
        raise ErroApp("falta_dado", "Confira a comissão: até 100% ou um valor em reais.")
    return quem, contato, tipo, valor


def _uma(con, ident: int):
    i = con.execute(f"SELECT i.*, {_ABERTA} falta_receber FROM indicacoes i WHERE id=?", (ident,)).fetchone()      # noqa: S608
    if i is None:
        raise ErroApp("nao_achei", "Essa indicação não existe mais.")
    return i


def _nao_paga(con, ident: int):
    i = _uma(con, ident)
    if i["pago_em"]:
        raise ErroApp("comissao_paga", "Essa comissão já foi paga. Desfaça o pagamento antes.")
    return i


def _livre(con, empresa_id, menos: int = 0) -> None:
    if empresa_id is None:
        return
    if not con.execute("SELECT 1 FROM empresas WHERE id=? AND excluido_em IS NULL", (empresa_id,)).fetchone():
        raise ErroApp("nao_achei", "Essa empresa não existe mais.")
    if con.execute("SELECT 1 FROM indicacoes WHERE empresa_id=? AND id<>?", (empresa_id, menos)).fetchone():
        raise ErroApp("ja_indicada", "Essa empresa já tem uma indicação.")


def criar(con, agora: str, *, quem: str, contato: str, tipo: str, valor: int, empresa_id: int | None = None) -> int:
    dados = _limpa(quem, contato, tipo, valor)
    with db.escrita(con):
        _livre(con, empresa_id)
        ident = con.execute("INSERT INTO indicacoes(quem,contato,tipo,valor,empresa_id,criado_em) VALUES(?,?,?,?,?,?)", (*dados, empresa_id, agora)).lastrowid
        recalcular(con, empresa_id)
        return ident


def editar(con, ident: int, *, quem: str, contato: str, tipo: str, valor: int, empresa_id: int | None = None) -> None:
    dados = _limpa(quem, contato, tipo, valor)
    with db.escrita(con):
        _nao_paga(con, ident)
        _livre(con, empresa_id, ident)
        con.execute("UPDATE indicacoes SET quem=?, contato=?, tipo=?, valor=?, empresa_id=?, devido_centavos=NULL WHERE id=?", (*dados, empresa_id, ident))
        recalcular(con, empresa_id)


def apagar(con, ident: int) -> None:
    with db.escrita(con):
        _nao_paga(con, ident)
        con.execute("DELETE FROM indicacoes WHERE id=?", (ident,))


def listar(con) -> list[dict]:
    return [{**dict(r), "falta_receber": bool(r["falta_receber"])} for r in con.execute(
        f"SELECT i.*, coalesce(e.nome,'') empresa, {_ABERTA} falta_receber FROM indicacoes i LEFT JOIN empresas e ON e.id=i.empresa_id ORDER BY i.pago_em IS NOT NULL, i.criado_em DESC, i.id DESC")]      # noqa: S608


def recalcular(con, empresa_id: int | None) -> None:
    """Dentro da escrita de quem chama. Mensalidade nao conta; comissao ja paga nao muda."""
    if empresa_id is None:
        return
    pago = con.execute("SELECT sum(valor_centavos) FROM cobrancas WHERE empresa_id=? AND contrato_id IS NULL AND situacao='paga'", (empresa_id,)).fetchone()[0]
    con.execute("UPDATE indicacoes SET devido_centavos=CASE WHEN ?1 IS NULL THEN NULL WHEN tipo='fixo' THEN valor ELSE ?1*valor/10000 END WHERE empresa_id=?2 AND pago_em IS NULL", (pago, empresa_id))


def marcar_paga(con, ident: int, dia: str, agora: str) -> None:
    quando = datas.do_dia(dia)
    if quando is None or quando > datas.dia(agora):
        raise ErroApp("falta_dado", "Confira o dia. Ele não pode ser depois de hoje.")
    with db.escrita(con):
        i = _nao_paga(con, ident)
        if not i["devido_centavos"]:
            raise ErroApp("falta_receber", "Ainda não há comissão: o cliente não pagou.")
        if i["falta_receber"]:
            raise ErroApp("falta_receber", "Ainda falta receber uma parte dessa venda.")
        con.execute("UPDATE indicacoes SET pago_em=? WHERE id=?", (dia, ident))


def desfazer_paga(con, ident: int) -> None:
    with db.escrita(con):
        i = _uma(con, ident)
        con.execute("UPDATE indicacoes SET pago_em=NULL WHERE id=?", (ident,))
        recalcular(con, i["empresa_id"])
