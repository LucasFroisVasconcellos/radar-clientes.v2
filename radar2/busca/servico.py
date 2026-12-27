"""Busca de empresas (B1, B2): previsao, credito, uma pagina por vez, parar e continuar."""
import json
from math import ceil
from typing import NamedTuple
from urllib.parse import unquote_plus, urlsplit

from radar2 import rede
from radar2.busca import serper
from radar2.busca.cidades import UFS
from radar2.dados import ajustes, datas, db
from radar2.dados.textos import limpar, normal, parecido
from radar2.empresas import analise, funil, marcados, repositorio
from radar2.erros import ErroApp

DIAS_GUARDADA = 30
_CAMPOS = ("nome", "categoria", "endereco", "bairro", "cidade", "uf", "cep", "site", "nota", "avaliacoes", "link_google", "foto_google")


class Pedido(NamedTuple):
    uf: str
    cidade: str
    bairro: str
    ramo: str
    quantidade: int


def conferir(p: Pedido) -> Pedido:
    if p.uf not in UFS:
        raise ErroApp("pedido_invalido", "Escolha o estado.")
    for nome, valor, minimo in (("a cidade", p.cidade, 2), ("o bairro", p.bairro, 0), ("o ramo", p.ramo, 2)):
        if not isinstance(valor, str) or not minimo <= len(valor.strip()) <= 80 or any(ord(c) < 32 for c in valor):
            raise ErroApp("pedido_invalido", f"Confira {nome}.")
    if type(p.quantidade) is not int or not 1 <= p.quantidade <= 200:
        raise ErroApp("pedido_invalido", "A quantidade vai de 1 a 200.")
    return p._replace(cidade=limpar(p.cidade, 80), bairro=limpar(p.bairro, 80), ramo=limpar(p.ramo, 80))


def _assinatura(p: Pedido) -> str:
    return "|".join(normal(str(x)) for x in p)


def prever(con, pedido: Pedido, agora: str) -> dict:
    p = conferir(pedido)
    saldo = ajustes.ler(con, "serper_saldo")
    saldo = None if saldo < 0 else saldo
    igual = con.execute("SELECT id FROM buscas WHERE assinatura=? AND situacao='completa' AND criado_em>? ORDER BY criado_em DESC, id DESC LIMIT 1", (_assinatura(p), datas.mais_dias(agora, -DIAS_GUARDADA))).fetchone()
    if igual:
        return {"paginas": 0, "creditos": 0, "saldo": saldo, "repetida": igual[0], "da": True}
    paginas = ceil(p.quantidade / serper.POR_PAGINA)
    creditos = paginas * ajustes.ler(con, "serper_custo_pagina")
    return {"paginas": paginas, "creditos": creditos, "saldo": saldo, "repetida": None, "da": saldo is None or creditos <= saldo}


def _achar(con, x: dict):
    if x["chave_externa"] and (r := con.execute("SELECT * FROM empresas WHERE chave_externa=?", (x["chave_externa"],)).fetchone()):
        return r
    extra = " AND chave_externa IS NULL" if x["chave_externa"] else ""
    if x["telefone_e164"]:
        igual = con.execute(f"SELECT * FROM empresas WHERE telefone_e164=?{extra} ORDER BY excluido_em IS NOT NULL, id LIMIT 1", (x["telefone_e164"],)).fetchone()  # noqa: S608
        if igual is None:        # veio da Receita e agora apareceu no Google. O telefone pode ser o do contador: o nome tambem tem de parecer
            da_receita = con.execute("SELECT * FROM empresas WHERE telefone_e164=? AND chave_externa LIKE 'r:%' ORDER BY excluido_em IS NOT NULL, id", (x["telefone_e164"],))
            igual = next((r for r in da_receita if parecido(r["nome"], x["nome"]) >= 0.85), None)
        return igual
    return con.execute(f"SELECT * FROM empresas WHERE normal(nome)=? AND normal(endereco)=?{extra} LIMIT 1", (normal(x["nome"]), normal(x["endereco"]))).fetchone()  # noqa: S608


def _guardar_lugar(con, x: dict, p: Pedido, agora: str, segredo: bytes) -> int:
    x = {**x, "cidade": x["cidade"] or p.cidade, "uf": x["uf"] or p.uf}
    velha = _achar(con, x)
    if velha is not None and velha["excluido_em"]:
        return velha["id"]
    if velha is None:
        # Busca por um link do Google procura pelo nome: o ramo vem da categoria.
        ramo = (x["categoria"] or "geral") if normal(p.ramo) == normal(x["nome"]) else p.ramo
        bloqueada = marcados.situacao(con, x["telefone_e164"], segredo) == "nao_contatar"
        ident = con.execute("INSERT INTO empresas(origem,chave_externa,nome,ramo,etapa,movimento_em,criado_em,atualizado_em) VALUES('busca',?,?,?,?,?,?,?)",
                            (x["chave_externa"], x["nome"], ramo, "nao_contatar" if bloqueada else "base", agora, agora, agora)).lastrowid
    else:
        ident = velha["id"]
    _atualizar(con, ident, velha, x, agora)
    if velha is not None:                              # a ficha ja existia e o Google trouxe um telefone que pediu para parar
        fone = con.execute("SELECT telefone_e164 FROM empresas WHERE id=?", (ident,)).fetchone()[0]
        if marcados.situacao(con, fone, segredo) == "nao_contatar":
            funil.bloquear_telefone(con, fone, agora)
    return ident


def _atualizar(con, ident: int, velha, x: dict, agora: str) -> None:
    """O que o Google trouxe entra na ficha, menos no que ele mudou a mao."""
    novos = {}
    if velha and x["chave_externa"] and (velha["chave_externa"] or "r:").startswith("r:"):
        novos["chave_externa"] = x["chave_externa"]
    editados = set(json.loads(velha["campos_editados"])) if velha else set()
    novos |= {c: x[c] for c in _CAMPOS if c not in editados and (x[c] or velha is None)}
    if x["telefone_e164"] and "telefone" not in editados:
        novos |= {"telefone_e164": x["telefone_e164"], "tipo_telefone": x["tipo_telefone"]}
    if velha and (mudou := sorted(c for c, coluna in repositorio.ORIGINAIS.items() if coluna in novos and novos[coluna] != velha[coluna])):
        con.execute("INSERT INTO eventos_empresa(empresa_id,tipo,para,criado_em) VALUES(?,'google',?,?)", (ident, ",".join(mudou), agora))
    con.execute(f"UPDATE empresas SET {','.join(c + '=?' for c in novos)}, atualizado_em=? WHERE id=?", (*novos.values(), agora, ident))  # noqa: S608
    site = con.execute("SELECT site, rede_social FROM empresas WHERE id=?", (ident,)).fetchone()
    if velha is None or site["site"] != velha["site"] or (velha["situacao_site"] == "desconhecida" and not site["site"]):
        con.execute("DELETE FROM analises_site WHERE empresa_id=?", (ident,))
        con.execute("UPDATE empresas SET situacao_site=? WHERE id=?", (analise.classificar(*site) or "desconhecida", ident))
    analise.recalcular(con, ident)


def _anotar_gasto(con, creditos: int, agora: str) -> None:
    con.execute("INSERT INTO uso_servicos(servico,dia,unidades) VALUES('serper',?,?) ON CONFLICT(servico,dia) DO UPDATE SET unidades=unidades+excluded.unidades", (datas.dia(agora).isoformat(), creditos))
    saldo = ajustes.ler(con, "serper_saldo")
    if saldo >= 0:
        ajustes.escrever(con, "serper_saldo", max(0, saldo - creditos), agora)


def conferir_empresa(con, empresa_id: int, *, chave: str, segredo: bytes, pedir=rede.pedir, agora=db.agora) -> bool:
    """A Receita nao diz se ha site: uma busca pelo nome responde. Falso = o Google nao mostrou esta empresa."""
    e = con.execute("SELECT * FROM empresas WHERE id=? AND excluido_em IS NULL", (empresa_id,)).fetchone()
    if e is None:
        raise ErroApp("nao_achei", "Essa empresa não está mais aqui.")
    custo, saldo = ajustes.ler(con, "serper_custo_pagina"), ajustes.ler(con, "serper_saldo")
    if 0 <= saldo < custo:
        raise ErroApp("sem_saldo", "O saldo do Serper acabou.")
    try:
        lugares, creditos, _ = serper.pagina(f"{e['nome']} em {e['cidade']} - {e['uf']}", chave, 1, None, pedir)
    except ErroApp as erro:
        if erro.codigo == "gasto_incerto":
            with db.escrita(con):
                _anotar_gasto(con, custo, agora())
        raise

    def e_ela(x):
        nome = parecido(x["nome"], e["nome"])
        return nome >= 0.85 and (normal(x["cidade"]) == normal(e["cidade"]) or x["telefone_e164"] == e["telefone_e164"] is not None) or (nome >= 0.6 and x["telefone_e164"] is not None and x["telefone_e164"] == e["telefone_e164"])
    x = next((x for x in lugares if e_ela(x)), None)
    with db.escrita(con):
        _anotar_gasto(con, custo if creditos is None else creditos, agora())
    if x is None:
        return False
    if marcados.situacao(con, x["telefone_e164"], segredo) == "nao_contatar":
        raise ErroApp("nao_contatar", "O telefone desta empresa no Google pediu para não ser contatado.")
    with db.escrita(con):
        velha = con.execute("SELECT * FROM empresas WHERE id=?", (empresa_id,)).fetchone()
        outra = con.execute("SELECT nome FROM empresas WHERE chave_externa=? AND id<>?", (x["chave_externa"], empresa_id)).fetchone()
        if outra is not None:
            raise ErroApp("repetida", f"Esta empresa já está na sua lista como {outra[0]}.")
        # Daqui em diante ela e a do Google: uma busca futura acha esta, sem repetir.
        _atualizar(con, empresa_id, velha, {**x, "nome": velha["nome"]}, agora())
    return True


def executar(controle, con, pedido: Pedido, *, chave: str, segredo: bytes, pedir=rede.pedir, agora=db.agora, forcar=False, retomar: dict | None = None) -> int:
    """Devolve o id da busca. Cada pagina e gravada assim que chega; parar ou cair guarda o que veio."""
    p = conferir(pedido)
    previsao = prever(con, p, agora())
    if previsao["repetida"] and not forcar:
        return previsao["repetida"]
    paginas, custo = ceil(p.quantidade / serper.POR_PAGINA), ajustes.ler(con, "serper_custo_pagina")
    feitas, ponto = (retomar["feitas"], retomar["ponto"]) if retomar else (0, None)
    if previsao["saldo"] is not None and (paginas - feitas) * custo > previsao["saldo"]:
        raise ErroApp("sem_saldo", f"Seu saldo é de {previsao['saldo']} buscas e esta pede {(paginas - feitas) * custo}. Peça menos empresas.")
    con.create_function("normal", 1, normal, deterministic=True)
    if retomar:
        busca = retomar["busca"]
        con.execute("UPDATE buscas SET situacao='rodando' WHERE id=?", (busca,))
    else:
        busca = con.execute("INSERT INTO buscas(assinatura,uf,cidade,bairro,ramo,quantidade,situacao,criado_em) VALUES(?,?,?,?,?,?,'rodando',?)", (_assinatura(p), *p, agora())).lastrowid
    lugar = f"{p.bairro}, {p.cidade}" if p.bairro else p.cidade

    def fechar(situacao):
        con.execute("UPDATE buscas SET situacao=? WHERE id=?", (situacao, busca))

    def gastar(creditos):
        con.execute("UPDATE buscas SET creditos=creditos+? WHERE id=?", (creditos, busca))
        _anotar_gasto(con, creditos, agora())
    for numero in range(feitas + 1, paginas + 1):
        try:
            lugares, creditos, cheia = serper.pagina(f"{p.ramo} em {lugar} - {p.uf}", chave, numero, ponto, pedir)
        except BaseException as erro:
            codigo = getattr(erro, "codigo", "")
            with db.escrita(con):
                if codigo == "gasto_incerto":
                    gastar(custo)       # pode ter gasto: conta como gasto
                fechar("parada" if codigo in ("sem_internet", "servico_fora", "cota") else "falhou")
            raise
        ponto = ponto or serper.ponto_central(lugares)
        acabou = not cheia or numero == paginas or ponto is None
        with db.escrita(con):
            gastar(custo if creditos is None else creditos)
            if creditos and creditos != custo:
                ajustes.escrever(con, "serper_custo_pagina", creditos, agora())
            for i, x in enumerate(lugares[:p.quantidade - (numero - 1) * serper.POR_PAGINA]):
                con.execute("INSERT OR IGNORE INTO busca_resultados VALUES(?,?,?)", (busca, _guardar_lugar(con, x, p, agora(), segredo), (numero - 1) * serper.POR_PAGINA + i))
            if acabou:
                fechar("completa")
        try:
            controle.passo({"busca": busca, "feitas": numero, "paginas": paginas, "ponto": ponto, "pedido": list(p)})
        except BaseException:
            if not acabou:
                fechar("parada")
            raise
        if acabou:
            break
    return busca


def continuavel(con) -> dict | None:
    """A ultima busca, se parou no meio: {'pedido', 'busca', 'feitas', 'ponto', 'paginas'}."""
    linha = con.execute("SELECT progresso FROM trabalhos WHERE tipo='busca' ORDER BY id DESC LIMIT 1").fetchone()
    dados = json.loads(linha[0]) if linha else {}
    if not dados.get("ponto") or not con.execute("SELECT 1 FROM buscas WHERE id=? AND situacao IN ('parada','falhou')", (dados["busca"],)).fetchone():
        return None
    return {**dados, "pedido": Pedido(*dados["pedido"])}


def ao_abrir(con) -> None:
    con.execute("UPDATE buscas SET situacao='parada' WHERE situacao='rodando'")


def resultados(con, busca: int, segredo: bytes) -> list[dict]:
    """Sem quem pediu para nao ser contatado, e com o selo de quem ja foi abordado (BUS6)."""
    linhas = []
    for e in con.execute("SELECT e.* FROM busca_resultados r JOIN empresas e ON e.id=r.empresa_id WHERE r.busca_id=? AND e.excluido_em IS NULL AND e.etapa<>'nao_contatar' ORDER BY r.posicao", (busca,)):
        marca = marcados.situacao(con, e["telefone_e164"], segredo)
        if marca != "nao_contatar":
            linhas.append({**dict(e), "ja_abordado": marca == "ja_abordado"})
    return linhas


def nome_do_link(url: str) -> str:
    """O link do Google e so lido como texto, nunca aberto."""
    try:
        p = urlsplit(url.strip())
        partes = p.path.split("/")
    except (ValueError, AttributeError):
        partes, p = [], None
    if p and p.scheme == "https" and p.netloc in ("www.google.com", "www.google.com.br", "maps.google.com") and partes[1:3] == ["maps", "place"] and len(partes) > 3 and (nome := limpar(unquote_plus(partes[3]), 160)):
        return nome
    raise ErroApp("link_invalido", "Use o link comprido do Google Maps, que começa com https://www.google.com/maps/place/. O link curto não traz o nome.")
