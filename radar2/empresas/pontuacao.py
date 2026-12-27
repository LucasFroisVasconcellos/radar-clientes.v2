"""Nota de oportunidade, 0 a 100. Cada parte aparece explicada na ficha."""
from math import log10

SITUACAO = {"sem_site": 40, "fora_do_ar": 36, "so_rede_social": 34, "so_plataforma": 28, "desconhecida": 10, "bom": 0}
CONTATO = {"celular": 25, "fixo": 12, "nenhum": 0}


def pontuar(situacao: str, tipo_telefone: str, avaliacoes: int, nota: float | None, problemas: frozenset[str] = frozenset()) -> dict:
    if situacao == "com_problemas":
        site = min(30, 12 * ("ssl" in problemas) + 14 * ("celular" in problemas) + 8 * ("contato" in problemas))
    else:
        site = SITUACAO[situacao]
    movimento = min(25, round(25 * log10(1 + max(0, avaliacoes)) / log10(201)))
    reputacao = 3 if nota is None else 10 if nota >= 4.5 else 7 if nota >= 4 else 4 if nota >= 3.5 else 0
    partes = {"site": site, "contato": CONTATO[tipo_telefone], "movimento": movimento, "reputacao": reputacao}
    total = sum(partes.values())
    return {"total": total, "faixa": "quente" if total >= 75 else "morno" if total >= 50 else "frio", "partes": partes}
