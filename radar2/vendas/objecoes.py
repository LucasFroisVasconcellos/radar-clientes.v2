"""Objeções prontas, versões de quem usa e provas tiradas da ficha."""
import json
from functools import lru_cache

from radar2.config import recurso
from radar2.dados import db
from radar2.dados.textos import limpar
from radar2.erros import ErroApp
from radar2.vendas.roteiros import frase_da_situacao

_PARTES = ("entender", "responder", "provar", "perguntar")


@lru_cache(maxsize=1)
def _prontas():
    return json.loads(recurso("ia", "reserva", "conversa", "objecoes.json").read_text(encoding="utf-8"))


def listar(con) -> list[dict]:
    linhas = con.execute("SELECT id,chave,titulo,entender,responder,provar,perguntar,propria FROM objecoes ORDER BY ordem,id").fetchall()
    mudadas = {o["chave"]: dict(o) for o in linhas if not o["propria"]}
    lista = [{**mudadas[o["chave"]], "mudada": True} if o["chave"] in mudadas
             else {**o, "id": None, "propria": False, "mudada": False} for o in _prontas()]
    return lista + [{**dict(o), "mudada": True} for o in linhas if o["propria"]]


def gravar(con, d) -> int:
    if not isinstance(d, dict):
        raise ErroApp("falta_dado", "Preencha o título e as quatro partes.")
    valores = []
    for campo in ("titulo", *_PARTES):
        limite = 80 if campo == "titulo" else 1000
        valor = d.get(campo)
        if not isinstance(valor, str) or not 1 <= len(valor) <= limite or not (valor := limpar(valor, limite)):
            raise ErroApp("falta_dado", "Confira o título e as quatro partes da objeção.")
        valores.append(valor)
    chave, ident = d.get("chave"), d.get("id")
    if chave is not None and (not isinstance(chave, str) or chave not in {o["chave"] for o in _prontas()}):
        raise ErroApp("falta_dado", "Escolha uma objeção pronta.")
    with db.escrita(con):
        if chave is not None:
            linha = con.execute("SELECT id FROM objecoes WHERE chave=?", (chave,)).fetchone()
            ident = linha["id"] if linha else None
        elif ident is not None:
            if type(ident) is not int or not con.execute("SELECT id FROM objecoes WHERE id=? AND propria=1", (ident,)).fetchone():
                raise ErroApp("falta_dado", "Essa objeção não existe mais. Crie de novo em Nova objeção.")
        if ident is not None:
            con.execute("UPDATE objecoes SET titulo=?,entender=?,responder=?,provar=?,perguntar=? WHERE id=?", (*valores, ident))
            return ident
        ordem = con.execute("SELECT COALESCE(MAX(ordem),-1)+1 FROM objecoes WHERE propria=1").fetchone()[0] if chave is None else 0
        return con.execute(
            "INSERT INTO objecoes(chave,titulo,entender,responder,provar,perguntar,propria,ordem) VALUES(?,?,?,?,?,?,?,?)",
            (chave, *valores, int(chave is None), ordem),
        ).lastrowid


def apagar(con, *, ident=None, chave=None):
    with db.escrita(con):
        if chave is not None:
            con.execute("DELETE FROM objecoes WHERE chave=? AND propria=0", (chave,))
        elif ident is not None:
            con.execute("DELETE FROM objecoes WHERE id=? AND propria=1", (ident,))


def fato(con, empresa_id, agora) -> str:
    e = con.execute("SELECT nome,situacao_site FROM empresas WHERE id=? AND excluido_em IS NULL", (empresa_id,)).fetchone()
    if e is None:
        raise ErroApp("nao_achei", "Essa empresa não existe mais. Escolha outra na lista.")
    amostra = con.execute(
        "SELECT a.id FROM amostras a JOIN sites s ON s.id=a.site_id WHERE s.empresa_id=? "
        "AND a.retirada_em IS NULL AND a.conferida_em IS NOT NULL AND a.publicada_em<=? AND a.expira_em>? LIMIT 1",
        (empresa_id, agora, agora),
    ).fetchone()
    if amostra:
        return f"A amostra de {e['nome']} já está no ar para vocês verem."
    if con.execute("SELECT id FROM sites WHERE empresa_id=? LIMIT 1", (empresa_id,)).fetchone():
        return "Já montei uma amostra com o nome de vocês."
    return frase_da_situacao(e["situacao_site"])


def preencher(o, fato) -> dict:
    return {**o, "provar": o["provar"].replace("{fato}", fato)}
