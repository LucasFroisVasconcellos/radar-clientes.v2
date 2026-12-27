"""Datas: guardadas em UTC com Z, mostradas e contadas no dia de Brasilia (UTC-3, sem horario de verao desde 2019)."""
import re
from datetime import UTC, date, datetime, time, timedelta, timezone

from radar2.erros import ErroApp

BRASILIA = timezone(timedelta(hours=-3))
SEMANA = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")


def ler(iso: str) -> datetime:
    return datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)


def escrever(momento: datetime) -> str:
    return momento.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def valida(iso) -> bool:
    try:
        return isinstance(iso, str) and escrever(ler(iso)) == iso
    except ValueError:
        return False


def dia(iso: str) -> date:
    return ler(iso).astimezone(BRASILIA).date()


def no_dia(quando: date, hora: int = 0, minuto: int = 0) -> str:
    return escrever(datetime.combine(quando, time(hora, minuto), BRASILIA))


def mais_dias(iso: str, dias: int) -> str:
    return escrever(ler(iso) + timedelta(days=dias))


def do_dia(texto) -> date | None:
    """'2026-12-28' -> data. So a forma exata; o resto vira None."""
    try:
        quando = date.fromisoformat(texto)
    except (TypeError, ValueError):
        return None
    return quando if quando.isoformat() == texto else None


def do_texto(texto: str, hoje: date, passado: bool = False) -> date | None:
    """'28/12' ou '28/12/2027' -> data. Sem ano, vale a proxima vez que o dia chega; com `passado`, a ultima."""
    d = re.fullmatch(r"\s*(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\s*", texto or "")
    try:
        quando = date(int(d[3] or hoje.year), int(d[2]), int(d[1])) if d else None
        if quando and not d[3]:
            if passado and quando > hoje:
                quando = quando.replace(year=hoje.year - 1)
            elif not passado and quando < hoje:
                quando = quando.replace(year=hoje.year + 1)
    except ValueError:
        return None
    return quando


def mes(iso: str) -> tuple[date, date]:
    """Primeiro dia do mes e primeiro dia do mes seguinte."""
    primeiro = dia(iso).replace(day=1)
    return primeiro, (primeiro + timedelta(days=32)).replace(day=1)


def passou(iso: str | None, agora: str) -> bool:
    return bool(iso) and iso < agora


def dia_curto(quando: date, hoje: date) -> str:
    diferenca = (quando - hoje).days
    if diferenca in (-1, 0, 1):
        return ("ontem", "hoje", "amanhã")[diferenca + 1]
    return quando.strftime("%d/%m" if quando.year == hoje.year else "%d/%m/%Y")


def falada(iso: str, agora: str) -> str:
    """'hoje, 14h' ou '28/12, 10h30'."""
    momento = ler(iso).astimezone(BRASILIA)
    hora = f"{momento.hour}h" + (f"{momento.minute:02d}" if momento.minute else "")
    return f"{dia_curto(momento.date(), dia(agora))}, {hora}"


def marcada(dado: dict, agora: str) -> str:
    """O dia e a hora de uma janela. Sem os dois certos, nao marca."""
    if (momento := digitada(str(dado.get("dia", "")), str(dado.get("hora", "")), agora)) is None:
        raise ErroApp("falta_dado", "Confira o dia e a hora. Exemplo: 28/12 e 14h30.")
    return momento


def digitada(dia_texto: str, hora_texto: str, agora: str) -> str | None:
    """'28/12' e '14h30' -> UTC. Sem ano, vale a proxima vez que esse dia chega. Duvida ou passado vira None."""
    h = re.fullmatch(r"\s*(\d{1,2})(?:[:hH](\d{2})?)?\s*", hora_texto or "")
    hoje = dia(agora)
    quando = do_texto(dia_texto, hoje)
    if not quando or not h:
        return None
    try:
        momento = no_dia(quando, int(h[1]), int(h[2] or 0))
    except ValueError:
        return None
    return momento if momento > agora and (quando - hoje).days <= 730 else None
