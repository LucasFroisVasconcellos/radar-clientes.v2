"""Site inventado, para os testes."""


def _t(ident: str, texto: str, **extra) -> dict:
    return {"id": ident, "texto": texto, "estilo": {}, **extra}


def _s(ident: str, tipo: str, variante: str, campos: dict, itens=(), **extra) -> dict:
    return {"id": ident, "tipo": tipo, "variante": variante, "visivel": True, "fundo": {"tipo": "cor", "valor": "fundo"}, "campos": campos, "itens": list(itens), **extra}


def exemplo() -> dict:
    zap = {"tipo": "whatsapp", "valor": ""}
    return {
        "v": 1, "modelo": "simples", "visual": "geral",
        "tema": {"cores": {"principal": "#1f6f5c", "destaque": "#e2a03f", "fundo": "#ffffff", "texto": "#16201d"}, "fonte_titulo": "bricolage", "fonte_texto": "figtree", "raio": 12, "espaco": "normal", "movimento": "suave", "desenho": 7},
        "contato": {"whatsapp": "5516900000000", "telefone": "", "endereco": "Rua Exemplo, 10", "cidade": "Cidade Modelo", "instagram": "", "horarios": []},
        "secoes": [
            _s("s_capa", "capa", "dividida", {"rotulo": _t("e_rotulo", ""), "titulo": _t("e_titulo", "Barbearia Exemplo"), "texto": _t("e_sub", "Corte e barba no centro da cidade"), "botao": _t("e_bot", "Marcar horário", ligacao=dict(zap)), "botao2": _t("e_bot2", "", ligacao=dict(zap))}, imagem=None),
            _s("s_serv", "servicos", "lista", {"titulo": _t("e_serv", "Serviços"), "texto": _t("e_servt", "")},
               [{"id": f"i_0{n}", "exemplo": True, "nome": _t(f"e_n{n}", nome), "texto": _t(f"e_t{n}", ""), "imagem": None} for n, nome in enumerate(("Corte", "Barba", "Sobrancelha"), 1)]),
            _s("s_cont", "contato", "grande", {"titulo": _t("e_cont", "Fale com a gente"), "texto": _t("e_contt", ""), "botao": _t("e_contb", "Chamar no WhatsApp", ligacao=dict(zap))}),
        ],
        "seo": {"titulo": "", "descricao": ""}, "extras": {"pixel": "", "ga4": "", "assinatura": True},
    }
