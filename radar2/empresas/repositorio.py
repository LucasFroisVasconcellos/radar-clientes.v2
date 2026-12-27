"""Ler, filtrar, cadastrar e editar empresas. Lista e funil usam os mesmos filtros."""
import json

from radar2.busca.serper import link
from radar2.dados import datas, db
from radar2.dados.textos import limpar, normal
from radar2.empresas import analise, marcados, telefones
from radar2.empresas.etapas import ETAPAS
from radar2.erros import ErroApp

RUINS = ("sem_site", "so_rede_social", "so_plataforma", "fora_do_ar", "com_problemas")
_ORDENS = {"nota": "e.pontuacao DESC, e.nome_ordem, e.id", "nome": "e.nome_ordem, e.id", "passo": "p.proximo IS NULL, p.proximo, e.pontuacao DESC, e.id", "recente": "e.movimento_em DESC, e.id"}
_PASSOS = "(SELECT empresa_id, min(inicio) proximo FROM compromissos WHERE situacao='aberto' GROUP BY empresa_id)"
DE_ONDE = {"busca": "Google", "link_google": "link do Google", "receita": "base da Receita Federal", "manual": "digitado por você"}
ORIGINAIS = {"nome": "nome", "telefone": "telefone_e164", "endereco": "endereco", "bairro": "bairro", "cidade": "cidade", "ramo": "ramo", "site": "site", "rede_social": "rede_social", "nota": "nota"}
_EDITAVEIS = {"nome": 160, "ramo": 80, "telefone": 40, "endereco": 300, "bairro": 80, "cidade": 80, "uf": 2, "site": 500, "rede_social": 500}


def _onde(filtro: dict, agora: str | None) -> tuple[str, list, str]:
    ruim = ErroApp("filtro_invalido", "Esse filtro não existe.")
    if not filtro.keys() <= {"cidade", "ramo", "situacao", "nota_minima", "etapa", "texto", "lugar", "ordem", "passo", "busca"}:
        raise ruim
    partes, valores, juntar = ["e.excluido_em IS NULL"], [], ""
    if "busca" in filtro:
        juntar = " JOIN busca_resultados r ON r.empresa_id=e.id AND r.busca_id=?"
        valores.append(filtro["busca"])
    else:
        partes.append("e.no_funil=1")
    etapa = filtro.get("etapa")
    if etapa:
        partes.append("e.etapa=?")
        valores.append(etapa)
    else:
        partes.append("e.etapa<>'nao_contatar'")
    for campo in ("cidade", "ramo"):
        if filtro.get(campo):
            partes.append(f"e.{campo}=?")
            valores.append(filtro[campo])
    situacao = filtro.get("situacao")
    if situacao == "sem_site_ou_ruim":
        partes.append(f"e.situacao_site IN ({','.join('?' * len(RUINS))})")
        valores += RUINS
    elif situacao:
        partes.append("e.situacao_site=?")
        valores.append(situacao)
    if "nota_minima" in filtro:
        if type(filtro["nota_minima"]) is not int:
            raise ruim
        partes.append("e.pontuacao>=?")
        valores.append(filtro["nota_minima"])
    for campo, onde in (("texto", "e.nome || ' ' || e.ramo"), ("lugar", "e.cidade || ' ' || e.bairro")):
        if alvo := normal(filtro.get(campo)):
            partes.append(f"instr(normal({onde}), ?) > 0")
            valores.append(alvo)
    if passo := filtro.get("passo"):
        if passo not in ("hoje", "atrasado") or not agora:
            raise ruim
        partes.append("p.proximo < ?")
        valores.append(agora if passo == "atrasado" else datas.no_dia(datas.dia(datas.mais_dias(agora, 1))))
    return juntar, valores, " AND ".join(partes)


def _consultar(con, colunas: str, filtro: dict, agora: str | None):
    ordem = filtro.get("ordem", "nota")
    if ordem not in _ORDENS:
        raise ErroApp("filtro_invalido", "Essa ordem não existe.")
    con.create_function("normal", 1, normal, deterministic=True)
    juntar, valores, onde = _onde(filtro, agora)
    ordenar = _ORDENS[ordem].replace("e.nome_ordem", "normal(e.nome)")
    # Tudo o que entra no texto do SQL vem das listas fixas acima; valor de fora vai por parametro.
    return con.execute(f"SELECT {colunas} FROM empresas e{juntar} LEFT JOIN {_PASSOS} p ON p.empresa_id=e.id WHERE {onde} ORDER BY {ordenar}", valores)  # noqa: S608


def listar(con, filtro: dict, agora: str | None = None) -> dict:
    linhas = [dict(r) for r in _consultar(con, "e.id, e.nome, e.ramo, e.cidade, e.uf, e.situacao_site, e.pontuacao, e.etapa, e.valor_venda_centavos, e.telefone_e164, e.no_funil, e.versao, p.proximo", filtro, agora)]
    return {"total": len(linhas), "linhas": linhas}


def colunas(con, filtro: dict, agora: str | None = None) -> list[dict]:
    filtro = {k: v for k, v in filtro.items() if k != "etapa"}
    quadro = {k: {"etapa": k, "nome": v, "total": 0, "soma_centavos": 0, "linhas": []} for k, v in ETAPAS.items()}
    for linha in listar(con, filtro, agora)["linhas"] + listar(con, {**filtro, "etapa": "nao_contatar"}, agora)["linhas"]:
        c = quadro[linha["etapa"]]
        c["total"] += 1
        c["soma_centavos"] += linha["valor_venda_centavos"] or 0
        c["linhas"].append(linha)
    return list(quadro.values())


def vizinhos(con, filtro: dict, empresa_id: int, agora: str | None = None) -> dict:
    """'2 de 12' segue o filtro, mesmo se a empresa aberta ja saiu dele (FUN3)."""
    ids = [r[0] for r in _consultar(con, "e.id", filtro, agora)]
    if empresa_id not in ids:
        return {"posicao": None, "total": len(ids), "anterior": None, "proxima": ids[0] if ids else None}
    i = ids.index(empresa_id)
    return {"posicao": i + 1, "total": len(ids), "anterior": ids[i - 1] if i else None, "proxima": ids[i + 1] if i + 1 < len(ids) else None}


def opcoes(con) -> dict:
    """Cidades e ramos que existem, para os filtros."""
    return {c: [r[0] for r in con.execute(f"SELECT DISTINCT {c} FROM empresas WHERE excluido_em IS NULL AND {c}<>'' ORDER BY {c}")] for c in ("cidade", "ramo")}  # noqa: S608


def ficha(con, empresa_id: int) -> dict:
    e = con.execute(f"SELECT e.*, p.proximo FROM empresas e LEFT JOIN {_PASSOS} p ON p.empresa_id=e.id WHERE e.id=? AND e.excluido_em IS NULL", (empresa_id,)).fetchone()  # noqa: S608
    if e is None:
        raise ErroApp("nao_achei", "Essa empresa não está mais aqui.")
    eventos = [dict(r) for r in con.execute("SELECT tipo, de, para, criado_em FROM eventos_empresa WHERE empresa_id=? ORDER BY id DESC LIMIT 50", (empresa_id,))]
    return {**dict(e), "eventos": eventos, "porque": analise.explicar(con, empresa_id), "dica": analise.dica(e["situacao_site"])}


def origens(con, empresa_id: int) -> list[dict]:
    """De onde veio cada dado que a ficha tem, e quando. O ultimo que escreveu vale."""
    e = con.execute("SELECT * FROM empresas WHERE id=?", (empresa_id,)).fetchone()
    veio = {}
    for ev in con.execute("SELECT tipo, para, criado_em FROM eventos_empresa WHERE empresa_id=? AND tipo IN ('editou','google') ORDER BY id", (empresa_id,)):
        veio |= dict.fromkeys(ev["para"].split(","), (DE_ONDE["manual" if ev["tipo"] == "editou" else "busca"], ev["criado_em"]))
    return [{"campo": c, "fonte": fonte, "quando": quando} for c, coluna in ORIGINAIS.items() if e[coluna] not in (None, "")
            for fonte, quando in [veio.get(c, (DE_ONDE[e["origem"]], e["criado_em"]))]]


def guardar_no_funil(con, ids: list[int], agora: str) -> int:
    with db.escrita(con):
        return sum(con.execute("UPDATE empresas SET no_funil=1, movimento_em=?, versao=versao+1 WHERE id=? AND no_funil=0 AND excluido_em IS NULL AND etapa<>'nao_contatar'", (agora, i)).rowcount for i in ids)


def _conferir(dados: dict) -> dict:
    if not dados or not dados.keys() <= _EDITAVEIS.keys():
        raise ErroApp("campo_invalido", "Esse campo não pode ser mudado aqui.")
    novos = {c: limpar(v, _EDITAVEIS[c]) for c, v in dados.items()}
    if "nome" in novos and not novos["nome"]:
        raise ErroApp("campo_invalido", "A empresa precisa de um nome.")
    if "uf" in novos:
        novos["uf"] = novos["uf"].upper()
    for c in ("site", "rede_social"):
        if c in novos:
            texto = novos[c]
            if texto and "://" not in texto and ":" not in texto:
                texto = "https://" + texto
            novos[c] = link(texto) if texto else None
            if texto and not novos[c]:
                raise ErroApp("campo_invalido", "Esse endereço de site não vale. Exemplo: https://padaria.com.br")
    if "telefone" in novos:
        texto = novos.pop("telefone")
        fone = telefones.normalizar(texto) if texto else (None, "nenhum")
        if fone is None:
            raise ErroApp("campo_invalido", "Esse telefone não vale. Use o DDD e o número.")
        novos |= {"telefone_e164": fone[0], "tipo_telefone": fone[1]}
    return novos


def _reavaliar(con, empresa_id: int, mudou_site: bool) -> None:
    if mudou_site:
        site = con.execute("SELECT site, rede_social FROM empresas WHERE id=?", (empresa_id,)).fetchone()
        con.execute("DELETE FROM analises_site WHERE empresa_id=?", (empresa_id,))
        con.execute("UPDATE empresas SET situacao_site=? WHERE id=?", (analise.classificar(*site) or "desconhecida", empresa_id))
    analise.recalcular(con, empresa_id)


def editar(con, empresa_id: int, versao: int, dados: dict, agora: str, segredo: bytes) -> None:
    novos = _conferir(dados)
    with db.escrita(con):
        e = con.execute("SELECT campos_editados, etapa FROM empresas WHERE id=? AND excluido_em IS NULL", (empresa_id,)).fetchone()
        if e is None:
            raise ErroApp("nao_achei", "Essa empresa não está mais aqui.")
        if e["etapa"] != "nao_contatar" and marcados.situacao(con, novos.get("telefone_e164"), segredo) == "nao_contatar":
            raise ErroApp("nao_contatar", "Esse telefone pediu para não ser contatado.")
        editados = sorted(set(json.loads(e[0])) | dados.keys())
        pares = ",".join(f"{c}=?" for c in novos)
        if con.execute(f"UPDATE empresas SET {pares}, campos_editados=?, atualizado_em=?, versao=versao+1 WHERE id=? AND versao=?", (*novos.values(), json.dumps(editados), agora, empresa_id, versao)).rowcount != 1:  # noqa: S608
            raise ErroApp("mudou", "Isso mudou em outro lugar. Já atualizei a tela.")
        con.execute("INSERT INTO eventos_empresa(empresa_id,tipo,para,criado_em) VALUES(?,'editou',?,?)", (empresa_id, ",".join(sorted(dados)), agora))
        _reavaliar(con, empresa_id, bool(novos.keys() & {"site", "rede_social"}))


def cadastrar(con, dados: dict, agora: str, segredo: bytes) -> int:
    novos = _conferir({"nome": "", **dados})
    fone = novos.get("telefone_e164")
    with db.escrita(con):
        if fone:
            if marcados.situacao(con, fone, segredo) == "nao_contatar":
                raise ErroApp("nao_contatar", "Esse telefone pediu para não ser contatado.")
            igual = con.execute("SELECT nome FROM empresas WHERE telefone_e164=? AND excluido_em IS NULL", (fone,)).fetchone()
            if igual:
                raise ErroApp("repetida", f"Esse telefone já é de {igual[0]}.")
        novos = {c: v for c, v in novos.items() if v}
        nomes, marcas = ",".join(novos), ",".join("?" * len(novos))
        ident = con.execute(f"INSERT INTO empresas(origem,no_funil,campos_editados,movimento_em,criado_em,atualizado_em,{nomes}) VALUES('manual',1,?,?,?,?,{marcas})",  # noqa: S608
                            (json.dumps(sorted(k for k, v in dados.items() if v)), agora, agora, agora, *novos.values())).lastrowid
        _reavaliar(con, ident, True)
        con.execute("INSERT INTO eventos_empresa(empresa_id,tipo,criado_em) VALUES(?,'cadastro',?)", (ident, agora))
    return ident
