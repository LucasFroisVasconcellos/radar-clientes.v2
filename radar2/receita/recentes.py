"""Negocios abertos ha pouco, tirados da base mensal, e o caminho deles ate o funil."""
from datetime import timedelta

from radar2.dados import datas, db
from radar2.dados.textos import limpar, normal, parecido
from radar2.empresas import analise, marcados, telefones
from radar2.erros import ErroApp
from radar2.receita import importar

DIAS = (30, 60, 90, 180)
LIMITE = 300


def endereco(e) -> str:
    rua = ", ".join(x for x in (e["logradouro"], e["numero"]) if x)
    return limpar(" - ".join(x for x in (rua, e["bairro"]) if x), 300)


def nome(e) -> str:
    return limpar(e["fantasia"] or e["razao"], 160) or f"CNPJ {e['cnpj']}"


def _cidade(con_r, municipio: str, uf: str) -> str:
    base = importar.base(con_r) or {"cidades": []}
    return next((c["nome"] for c in base["cidades"] if municipio in c["codigos"] and c["uf"] == uf), "")


def listar(con_r, uf: str, cidade: str, *, dias: int = 90, ramo: str = "", com_telefone: bool = True, hoje) -> dict:
    base = importar.base(con_r)
    codigos = next((c["codigos"] for c in base["cidades"] if (c["uf"], c["nome"]) == (uf, cidade)), None) if base else None
    if codigos is None or dias not in DIAS:
        raise ErroApp("filtro_invalido", "Esse filtro não existe.")
    con_r.create_function("normal", 1, normal, deterministic=True)
    onde = [f"e.uf=? AND e.municipio IN ({','.join('?' * len(codigos))}) AND e.abertura>=?"]
    valores = [uf, *codigos, (hoje - timedelta(days=dias)).isoformat()]
    if com_telefone:
        onde.append("e.telefone IS NOT NULL")
    if alvo := normal(limpar(ramo, 80)):
        if alvo.isdecimal():
            onde.append("substr(e.cnae,1,?)=?")
            valores += [len(alvo), alvo]
        else:                                    # o nome tambem conta: para a Receita, barbearia e "Cabeleireiros, manicure e pedicure"
            onde.append("instr(normal(coalesce(c.nome,'') || ' ' || e.fantasia || ' ' || e.razao), ?) > 0")
            valores.append(alvo)
    de = f"FROM estabelecimentos e LEFT JOIN cnaes c ON c.codigo=e.cnae WHERE {' AND '.join(onde)}"
    total = con_r.execute(f"SELECT count(*) {de}", valores).fetchone()[0]  # noqa: S608
    linhas = con_r.execute(f"SELECT e.*, coalesce(c.nome,'') ramo {de} ORDER BY e.abertura DESC, e.cnpj LIMIT {LIMITE}", valores)  # noqa: S608
    return {"total": total, "linhas": [dict(r) for r in linhas]}


def guardadas(con, linhas: list[dict]) -> set[str]:
    """CNPJ das que ja estao na lista dele, por CNPJ."""
    tem = {r[0] for r in con.execute("SELECT cnpj FROM empresas WHERE cnpj IS NOT NULL AND excluido_em IS NULL")}
    return {x["cnpj"] for x in linhas} & tem


def guardar(con, con_r, cnpj: str, agora: str, segredo: bytes) -> tuple[int, bool]:
    """(empresa, se e nova). Leva para o funil sem repetir a que ja existe."""
    r = con_r.execute("SELECT e.*, coalesce(c.nome,'') ramo FROM estabelecimentos e LEFT JOIN cnaes c ON c.codigo=e.cnae WHERE e.cnpj=?", (cnpj,)).fetchone()
    if r is None:
        raise ErroApp("nao_achei", "Essa empresa não está mais na base.")
    fone = telefones.normalizar(r["telefone"]) or (None, "nenhum")
    chave = "r:" + cnpj
    with db.escrita(con):
        velha = con.execute("SELECT id, excluido_em, etapa FROM empresas WHERE chave_externa=? OR cnpj=? ORDER BY excluido_em IS NOT NULL LIMIT 1", (chave, cnpj)).fetchone()
        if velha is None and fone[0]:
            # So o telefone nao basta: o do contador se repete. O nome tem de parecer.
            for x in con.execute("SELECT id, excluido_em, etapa, nome FROM empresas WHERE telefone_e164=? AND cnpj IS NULL ORDER BY excluido_em IS NOT NULL, id", (fone[0],)):
                if max(parecido(x["nome"], r["fantasia"]), parecido(x["nome"], r["razao"])) >= 0.85:
                    velha = x
                    break
        if velha is not None and velha["excluido_em"]:
            raise ErroApp("na_lixeira", "Você já apagou essa empresa.")
        if (velha is not None and velha["etapa"] == "nao_contatar") or marcados.situacao(con, fone[0], segredo) == "nao_contatar":
            raise ErroApp("nao_contatar", "Esse telefone pediu para não ser contatado.")
        if velha is not None:
            con.execute("UPDATE empresas SET no_funil=1, cnpj=coalesce(cnpj,?), movimento_em=?, atualizado_em=?, versao=versao+1 WHERE id=?", (cnpj, agora, agora, velha["id"]))
            return velha["id"], False
        ident = con.execute("INSERT INTO empresas(origem,chave_externa,cnpj,nome,ramo,categoria,telefone_e164,tipo_telefone,endereco,bairro,cidade,uf,cep,no_funil,situacao_site,movimento_em,criado_em,atualizado_em) "
                            "VALUES('receita',?,?,?,?,?,?,?,?,?,?,?,?,1,'desconhecida',?,?,?)",
                            (chave, cnpj, nome(r), limpar(r["ramo"], 80) or "geral", limpar(r["ramo"], 100), *fone, endereco(r), limpar(r["bairro"], 80), _cidade(con_r, r["municipio"], r["uf"]), r["uf"], r["cep"], agora, agora, agora)).lastrowid
        analise.recalcular(con, ident)
        con.execute("INSERT INTO eventos_empresa(empresa_id,tipo,criado_em) VALUES(?,'da_receita',?)", (ident, agora))
    return ident, True


def ate(mes: str) -> str:
    """'2026-10' vira 'outubro de 2026'."""
    return f"{datas.MESES[int(mes[5:]) - 1]} de {mes[:4]}"
