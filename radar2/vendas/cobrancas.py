"""Cobrancas, mensalidades e recibos. O app nunca diz que recebeu: quem marca e ele (C2)."""
import re
from datetime import date, timedelta

from radar2.dados import datas, db, dinheiro
from radar2.dados.textos import limpar
from radar2.erros import ErroApp
from radar2.vendas import indicacoes, propostas

_FILTROS = {"abertas": "situacao='aberta' ORDER BY vencimento, id", "atrasadas": "situacao='aberta' AND vencimento<:hoje ORDER BY vencimento, id",
            "pagas": "situacao='paga' ORDER BY paga_em DESC, recibo_numero DESC", "canceladas": "situacao='cancelada' ORDER BY vencimento DESC, id DESC"}


def _falta(texto: str) -> ErroApp:
    return ErroApp("falta_dado", texto)


def _dia(texto) -> date:
    if (quando := datas.do_dia(texto)) is None:
        raise _falta("Confira o dia. Exemplo: 28/12.")
    return quando


def _hoje(agora: str) -> str:
    return datas.dia(agora).isoformat()


def _cliente(con, empresa_id, nome) -> str:
    if empresa_id is None:
        if not (nome := limpar(nome, 120)):
            raise _falta("Escreva o nome do cliente.")
        return nome
    e = con.execute("SELECT nome FROM empresas WHERE id=? AND excluido_em IS NULL", (empresa_id,)).fetchone()
    if e is None:
        raise ErroApp("nao_achei", "Essa empresa não existe mais.")
    return e["nome"]


def criar(con, agora: str, *, pedido: str, total: int, pagamento: str, vencimentos: list[str], descricao: str, empresa_id: int | None = None, nome_cliente: str = "") -> list[int]:
    """`pedido` e sorteado quando a janela abre: dois cliques nele criam uma vez so."""
    if not isinstance(pedido, str) or not re.fullmatch(r"[0-9a-f]{32}", pedido):
        raise _falta("Abra a cobrança de novo.")
    valores = propostas.partes(total, pagamento)
    if not isinstance(vencimentos, list) or len(vencimentos) != len(valores):
        raise _falta("Escolha o dia de cada parte.")
    dias = [_dia(d) for d in vencimentos]
    if dias != sorted(dias) or dias[0] < datas.dia(agora) or not all(valores):
        raise _falta("Os dias precisam ser de hoje em diante, em ordem, e o valor maior que zero.")
    if not (descricao := limpar(descricao, 140)):
        raise _falta("Escreva o que está sendo cobrado.")
    txids = [f"R{pedido[:20].upper()}{n}" for n in range(1, len(valores) + 1)]
    with db.escrita(con):
        feitas = [r[0] for r in con.execute("SELECT id FROM cobrancas WHERE txid IN (?,?) ORDER BY txid", (txids[0], txids[0][:-1] + "2"))]
        if feitas:
            return feitas
        nome = _cliente(con, empresa_id, nome_cliente)
        nomes = [descricao] if len(valores) == 1 else [f"{descricao}, entrada", f"{descricao}, entrega"]
        ids = [con.execute("INSERT INTO cobrancas(empresa_id,nome_cliente,descricao,valor_centavos,vencimento,txid,criado_em) VALUES(?,?,?,?,?,?,?)", (empresa_id, nome, *parte, agora)).lastrowid
               for parte in zip(nomes, valores, vencimentos, txids, strict=True)]
        if empresa_id is not None:
            con.execute("INSERT INTO eventos_empresa(empresa_id,tipo,para,criado_em) VALUES(?,'cobranca','criada',?)", (empresa_id, agora))
        return ids


# ---- mensalidade
def inicio_mensal(con, empresa_id: int | None, agora: str) -> date:
    """30 dias depois da entrega do site; ainda nao entregue, 30 dias a partir de hoje (precos, parte 5)."""
    hoje = datas.dia(agora)
    r = con.execute("SELECT max(e.entregue_em) FROM sites_entregues e JOIN sites s ON s.id=e.site_id WHERE s.empresa_id=?", (empresa_id,)).fetchone()[0]
    return max(hoje, (datas.dia(r) if r else hoje) + timedelta(days=30))


def criar_mensal(con, agora: str, *, valor: int, dia: int, inicio: str, empresa_id: int | None = None, nome_cliente: str = "") -> int:
    if type(valor) is not int or not 1 <= valor <= 10_000_000:
        raise ErroApp("preco_invalido", "Informe um valor entre R$ 0,01 e R$ 100.000,00.")
    if type(dia) is not int or not 1 <= dia <= 28:
        raise _falta("O dia do vencimento vai de 1 a 28.")
    if _dia(inicio) < datas.dia(agora):
        raise _falta("A mensalidade começa de hoje em diante.")
    with db.escrita(con):
        nome = _cliente(con, empresa_id, nome_cliente)
        igual = con.execute("SELECT id FROM contratos_mensais WHERE encerrado_em IS NULL AND empresa_id IS ? AND nome_cliente=? AND valor_centavos=? AND dia=?", (empresa_id, nome, valor, dia)).fetchone()
        if igual:
            return igual["id"]
        return con.execute("INSERT INTO contratos_mensais(empresa_id,nome_cliente,valor_centavos,dia,inicio) VALUES(?,?,?,?,?)", (empresa_id, nome, valor, dia, inicio)).lastrowid


def encerrar_mensal(con, contrato_id: int, agora: str) -> None:
    with db.escrita(con):
        con.execute("UPDATE contratos_mensais SET encerrado_em=? WHERE id=? AND encerrado_em IS NULL", (agora, contrato_id))


def mensais(con) -> list[dict]:
    return [dict(r) for r in con.execute("SELECT * FROM contratos_mensais WHERE encerrado_em IS NULL ORDER BY nome_cliente, id")]


def completar(con, agora: str) -> int:
    """Cria os meses que faltam, uma vez cada, ate hoje (COB4). Cancelada continua contando como criada."""
    hoje, novas = datas.dia(agora), []
    for c in mensais(con):
        tem = {r[0] for r in con.execute("SELECT competencia FROM cobrancas WHERE contrato_id=?", (c["id"],))}
        inicio = date.fromisoformat(c["inicio"])
        vence = inicio.replace(day=c["dia"])
        while vence <= hoje:
            mes = f"{vence:%Y-%m}"
            if vence >= inicio and mes not in tem:
                novas.append((c["empresa_id"], c["id"], c["nome_cliente"], f"Mensalidade {vence:%m/%Y}", c["valor_centavos"], vence.isoformat(), mes, f"M{c['id']:08d}{vence:%Y%m}", agora))
            vence = vence.replace(year=vence.year + vence.month // 12, month=vence.month % 12 + 1)
    if novas:
        with db.escrita(con):
            con.executemany("INSERT OR IGNORE INTO cobrancas(empresa_id,contrato_id,nome_cliente,descricao,valor_centavos,vencimento,competencia,txid,criado_em) VALUES(?,?,?,?,?,?,?,?,?)", novas)
    return len(novas)


# ---- pago, desmarcado, cancelado
def _mesma(c: dict, versao: int | None) -> None:
    if versao is not None and c["versao"] != versao:
        raise ErroApp("mudou", "Isso mudou em outro lugar. Já atualizei a tela.")


def _uma(con, ident: int) -> dict:
    c = con.execute("SELECT * FROM cobrancas WHERE id=?", (ident,)).fetchone()
    if c is None:
        raise ErroApp("nao_achei", "Essa cobrança não existe mais.")
    return dict(c)


def pagar(con, ident: int, dia: str, agora: str, versao: int | None = None) -> int:
    """Devolve o numero do recibo. Marcar de novo devolve o mesmo (COB3)."""
    if _dia(dia) > datas.dia(agora):
        raise _falta("O dia do pagamento não pode ser depois de hoje.")
    with db.escrita(con):
        c = _uma(con, ident)
        if c["situacao"] == "paga":
            return c["recibo_numero"]
        if c["situacao"] == "cancelada":
            raise ErroApp("cobranca_cancelada", "Essa cobrança foi cancelada. Reabra antes de marcar como paga.")
        _mesma(c, versao)
        numero = con.execute("SELECT coalesce(max(numero),0)+1 FROM recibos").fetchone()[0]
        con.execute("INSERT INTO recibos(numero,cobranca_id,emitido_em) VALUES(?,?,?)", (numero, ident, agora))
        con.execute("UPDATE cobrancas SET situacao='paga', paga_em=?, recibo_numero=?, versao=versao+1 WHERE id=?", (dia, numero, ident))
        indicacoes.recalcular(con, c["empresa_id"])
        return numero


def desmarcar(con, ident: int, motivo: str, agora: str, versao: int | None = None) -> None:
    if len(motivo := limpar(motivo, 200)) < 3:
        raise _falta("Escreva o motivo.")
    with db.escrita(con):
        c = _uma(con, ident)
        if c["situacao"] != "paga":
            raise _falta("Essa cobrança não está marcada como paga.")
        _mesma(c, versao)
        con.execute("UPDATE recibos SET cancelado_em=?, motivo=? WHERE cobranca_id=? AND cancelado_em IS NULL", (agora, motivo, ident))
        con.execute("UPDATE cobrancas SET situacao='aberta', paga_em=NULL, recibo_numero=NULL, versao=versao+1 WHERE id=?", (ident,))
        indicacoes.recalcular(con, c["empresa_id"])


def _trocar(con, ident: int, de: str, para: str, erro: str, versao: int | None) -> None:
    with db.escrita(con):
        c = _uma(con, ident)
        if c["situacao"] != de:
            raise _falta(erro)
        _mesma(c, versao)
        con.execute("UPDATE cobrancas SET situacao=?, versao=versao+1 WHERE id=?", (para, ident))


def cancelar(con, ident: int, versao: int | None = None) -> None:
    _trocar(con, ident, "aberta", "cancelada", "Só dá para cancelar cobrança em aberto.", versao)


def reabrir(con, ident: int, versao: int | None = None) -> None:
    _trocar(con, ident, "cancelada", "aberta", "Essa cobrança não está cancelada.", versao)


# ---- ler
def _com_atraso(c, hoje: str) -> dict:
    return {**dict(c), "atrasada": c["situacao"] == "aberta" and c["vencimento"] < hoje}


def ler(con, ident: int, agora: str) -> dict:
    return _com_atraso(_uma(con, ident), _hoje(agora))


def listar(con, filtro: str, agora: str) -> list[dict]:
    if filtro not in _FILTROS:
        raise ErroApp("filtro_invalido", "Essa lista não existe.")
    hoje = _hoje(agora)
    return [_com_atraso(c, hoje) for c in con.execute("SELECT * FROM cobrancas WHERE " + _FILTROS[filtro], {"hoje": hoje})]      # noqa: S608


def da_empresa(con, empresa_id: int, agora: str) -> list[dict]:
    hoje = _hoje(agora)
    return [_com_atraso(c, hoje) for c in con.execute("SELECT * FROM cobrancas WHERE empresa_id=? ORDER BY vencimento, id", (empresa_id,))]


def mensagem(c: dict, meu_nome: str, hoje: date) -> str:
    valor, dia = dinheiro.escrever(c["valor_centavos"]), datas.dia_curto(date.fromisoformat(c["vencimento"]), hoje)
    quem = f" Aqui é o {meu_nome}." if meu_nome else ""
    if c["atrasada"]:
        quando = dia if dia == "ontem" else f"em {dia}"
        return (f"Oi, {c['nome_cliente']}, tudo bem?{quem}\n\nO pagamento de {c['descricao']}, de {valor}, venceu {quando} e ainda não apareceu na minha conta. "
                "Se já pagou, me manda o comprovante que eu confiro.\n\nSe ainda não, o código do Pix vai na próxima mensagem. Dá para pagar hoje ou prefere combinar outra data?")
    quando = dia if dia in ("hoje", "amanhã") else f"em {dia}"
    return (f"Oi, {c['nome_cliente']}, tudo bem?{quem}\n\nEste é o pagamento de {c['descricao']}: {valor}, com vencimento {quando}.\n\n"
            "O código do Pix vai na próxima mensagem: é só copiar e colar no aplicativo do banco. Quando pagar, me avisa que eu mando o recibo.")
