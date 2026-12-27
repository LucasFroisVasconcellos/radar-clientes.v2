"""Tabela editável em centavos; consultar nunca grava os padrões. Os valores abaixo são de exemplo: cada pessoa põe os seus em Ajustes."""
import json
from copy import deepcopy

from radar2.dados import db
from radar2.erros import ErroApp

PADRAO = {
    "simples": {
        "nome": "Simples", "preco": 100000, "piso": 90000, "prazo_dias": 2, "ajustes": 1,
        "incluso": ["1 página para celular e computador", "Capa, serviços, endereço e horário",
                    "Botão de WhatsApp", "Cópia completa do site para você guardar", "Colocar o site no ar uma vez"],
    },
    "completo": {
        "nome": "Completo", "preco": 200000, "piso": 180000, "prazo_dias": 3, "ajustes": 2,
        "incluso": ["Tudo do Simples", "Galeria com até 10 fotos", "Parte com os diferenciais do seu negócio", "Botão que abre o seu endereço no mapa", "Link para as suas redes sociais", "Textos revisados"],
    },
    "animado": {
        "nome": "Animado", "preco": 300000, "piso": 270000, "prazo_dias": 4, "ajustes": 2,
        "incluso": ["Tudo do Completo", "As partes da página aparecem com movimento", "Capa com movimento"],
    },
    "sistema": {
        "nome": "Sistema, 1ª etapa", "preco": 400000, "piso": 360000, "prazo_dias": 10, "ajustes": 2,
        "incluso": ["Tudo do Simples", "Uma função: agendar ou pedir, combinada antes de fechar",
                    "Para um profissional ou uma loja", "Lista dos pedidos ou horários para você ver"],
    },
}

NAO_INCLUSO = (
    "Domínio (o endereço .com.br do site): cerca de R$ 40 por ano, pago por você, no seu nome",
    "Foto feita no local", "Criação de logo", "Anúncios", "Loja com pagamento online",
    "Cadastro do negócio no Google", "Página extra", "Mudança depois da entrega: combinada à parte",
)


def validar(modelo, *, preco, piso, incluso, prazo_dias, ajustes):
    limites = ((preco, 1, 10_000_000), (piso, 0, preco), (prazo_dias, 1, 90), (ajustes, 0, 10))
    if (not isinstance(modelo, str) or modelo not in PADRAO
            or any(type(valor) is not int for valor, _, _ in limites)
            or any(not minimo <= valor <= maximo for valor, minimo, maximo in limites)
            or not isinstance(incluso, (list, tuple)) or not 1 <= len(incluso) <= 12
            or any(not isinstance(item, str) or not item.strip() or not 1 <= len(item) <= 160 for item in incluso)):
        raise ErroApp("preco_invalido", "Confira os números: o seu mínimo não pode passar do preço, o prazo vai de 1 a 90 dias e os ajustes, de 0 a 10. A lista do que entra tem de 1 a 12 itens.")


def tabela(con) -> dict[str, dict]:
    resultado = deepcopy(PADRAO)
    for linha in con.execute("SELECT * FROM tabela_precos"):
        if linha["modelo"] in resultado:
            resultado[linha["modelo"]] = {
                "nome": linha["nome"], "preco": linha["preco_centavos"], "piso": linha["piso_centavos"],
                "incluso": json.loads(linha["incluso"]), "prazo_dias": linha["prazo_dias"], "ajustes": linha["ajustes"],
            }
    return resultado


def abaixo_do_piso(con, modelo: str, valor: int) -> int:
    """O minimo dele para o modelo, se o valor ficou abaixo. Zero: pode seguir sem perguntar."""
    piso = tabela(con).get(modelo, {}).get("piso", 0)
    return piso if valor < piso else 0


def gravar(con, modelo, *, preco, piso, incluso, prazo_dias, ajustes):
    validar(modelo, preco=preco, piso=piso, incluso=incluso, prazo_dias=prazo_dias, ajustes=ajustes)
    with db.escrita(con):
        con.execute(
            "INSERT INTO tabela_precos(modelo,nome,preco_centavos,piso_centavos,incluso,prazo_dias,ajustes) VALUES(?,?,?,?,?,?,?) "
            "ON CONFLICT(modelo) DO UPDATE SET preco_centavos=excluded.preco_centavos, piso_centavos=excluded.piso_centavos, "
            "incluso=excluded.incluso, prazo_dias=excluded.prazo_dias, ajustes=excluded.ajustes",
            (modelo, PADRAO[modelo]["nome"], preco, piso, json.dumps(incluso, ensure_ascii=False), prazo_dias, ajustes),
        )
