"""Cotas e custos reservados numa transação curta, por dia e mês UTC."""
from datetime import UTC, datetime

from radar2.dados import db
from radar2.erros import ErroApp

COTA = "A cota grátis de hoje acabou. Volta às 21h."
TETO = "Isso passa do seu teto de gasto deste mês. Mude em Ajustes, Limites e serviços."


def dia_utc(agora) -> str:
    instante = datetime.fromisoformat(agora) if isinstance(agora, str) else agora
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=UTC)
    return instante.astimezone(UTC).strftime("%Y-%m-%d")


def _somar(con, servico, dia, unidades, custo_microdolar):
    con.execute(
        "INSERT INTO uso_servicos(servico, dia, unidades, custo_microdolar) "
        "VALUES (?, ?, MAX(0, ?), MAX(0, ?)) ON CONFLICT(servico, dia) DO UPDATE SET "
        "unidades = MAX(0, uso_servicos.unidades + ?), "
        "custo_microdolar = MAX(0, uso_servicos.custo_microdolar + ?)",
        (servico, dia, unidades, custo_microdolar, unidades, custo_microdolar),
    )


def somar(con, servico, agora, unidades=0.0, custo_microdolar=0):
    with db.escrita(con):
        _somar(con, servico, dia_utc(agora), unidades, custo_microdolar)


def do_dia(con, servico, agora) -> float:
    linha = con.execute("SELECT unidades FROM uso_servicos WHERE servico = ? AND dia = ?", (servico, dia_utc(agora))).fetchone()
    return float(linha[0]) if linha else 0.0


def do_mes(con, agora) -> int:
    linha = con.execute("SELECT COALESCE(SUM(custo_microdolar), 0) FROM uso_servicos WHERE substr(dia, 1, 7) = ?", (dia_utc(agora)[:7],)).fetchone()
    return int(linha[0])


def reservar(con, servico, agora, *, unidades=0.0, custo_microdolar=0, limite_dia=None, teto_mes=None):
    with db.escrita(con):
        if limite_dia is not None and do_dia(con, servico, agora) + unidades > limite_dia:
            raise ErroApp("cota", COTA)
        if custo_microdolar > 0 and (teto_mes is None or teto_mes <= 0):
            raise ErroApp("teto", TETO)
        if teto_mes is not None and do_mes(con, agora) + custo_microdolar > teto_mes:
            raise ErroApp("teto", TETO)
        _somar(con, servico, dia_utc(agora), unidades, custo_microdolar)
