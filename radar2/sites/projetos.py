"""Os sites guardados: criar, listar, aprovar e salvar como modelo proprio."""
import json
import re

from radar2.dados import db
from radar2.dados.textos import normal
from radar2.erros import ErroApp
from radar2.sites import documento, geracao, operacoes, versoes
from radar2.sites.documento import MODELOS, TIPOS

SITUACOES = {"rascunho": "Rascunho", "aprovado": "Aprovado", "entregue": "Entregue"}
_PERFIL = re.compile(r"https?://(?:www\.)?instagram\.com/([A-Za-z0-9._]{1,30})/?(?:\?.*)?")


def negocio(e, descricao: str = "") -> geracao.Negocio:
    """So o que ja esta na ficha entra no site. Celular vira WhatsApp; fixo, telefone."""
    fone = (e["telefone_e164"] or "").lstrip("+")
    celular = len(fone) == 13 and fone.startswith("55") and fone[4] == "9"
    perfil = _PERFIL.fullmatch(e["rede_social"] or "")
    contato = {"whatsapp": fone if celular else "", "telefone": "" if celular else fone if re.fullmatch(r"\d{10,13}", fone) else "", "endereco": (e["endereco"] or "")[:200], "instagram": perfil[1] if perfil else ""}
    cidade = documento.limpar(e["cidade"] or "")[:80]
    contato["endereco"] = re.sub(rf",?\s*{re.escape(cidade)}\b.*$", "", documento.limpar(contato["endereco"])) if cidade else documento.limpar(contato["endereco"])
    return geracao.Negocio(documento.limpar(e["nome"])[:160], documento.limpar(e["ramo"] or "")[:80], cidade, documento.limpar(descricao).strip()[:1500], contato)


def criar(con, empresa_id: int, modelo: str, visual: str, provedor: str, agora: str, *, descricao: str = "", proprio: int | None = None) -> int:
    e = con.execute("SELECT * FROM empresas WHERE id=? AND excluido_em IS NULL", (empresa_id,)).fetchone()
    if e is None:
        raise ErroApp("nao_achei", "Essa empresa não existe mais.")
    if e["etapa"] == "nao_contatar":
        raise ErroApp("nao_contatar", "Essa empresa pediu para não ser contatada.")
    if provedor not in ("cloudflare", "gemini"):
        raise ErroApp("modelo_invalido", "Escolha quem faz as imagens.")
    quantos = con.execute("SELECT count(*) FROM sites WHERE empresa_id=?", (empresa_id,)).fetchone()[0]
    desenho = _proprio(con, proprio) if proprio else None
    if desenho:
        modelo, visual = desenho["modelo"], desenho["visual"]
    doc = geracao.gerar(negocio(e, descricao), modelo, visual, empresa_id + quantos * 7919)      # segundo site da mesma empresa sai diferente
    if desenho:
        doc = _vestir(doc, desenho)
    with db.escrita(con):
        ident = con.execute("INSERT INTO sites(empresa_id,nome,modelo,visual,provedor_imagem,criado_em,atualizado_em) VALUES(?,?,?,?,?,?,?)",
                            (empresa_id, e["nome"], modelo, visual, provedor, agora, agora)).lastrowid
        versoes.escrever(con, ident, doc, "geracao", "Site criado", agora)
        con.execute("INSERT INTO eventos_empresa(empresa_id,tipo,de,para,criado_em) VALUES(?,'site','','criado',?)", (empresa_id, agora))
    return ident


def listar(con) -> list[dict]:
    return [dict(r) for r in con.execute("SELECT s.id, s.nome, s.modelo, s.visual, s.situacao, s.atualizado_em, s.empresa_id, coalesce(e.cidade,'') cidade, coalesce(e.ramo,'') ramo, (SELECT max(expira_em) FROM amostras a WHERE a.site_id=s.id AND a.retirada_em IS NULL AND a.conferida_em IS NOT NULL) amostra_ate, (SELECT max(aberturas) FROM amostras a WHERE a.site_id=s.id AND a.retirada_em IS NULL) aberturas FROM sites s LEFT JOIN empresas e ON e.id=s.empresa_id "
                                         "WHERE e.id IS NULL OR (e.excluido_em IS NULL AND e.etapa<>'nao_contatar') ORDER BY s.atualizado_em DESC, s.id DESC")]


def da_empresa(con, empresa_id: int) -> int | None:
    r = con.execute("SELECT id FROM sites WHERE empresa_id=? ORDER BY atualizado_em DESC, id DESC LIMIT 1", (empresa_id,)).fetchone()
    return r[0] if r else None


def ficha(con, site_id: int) -> dict:
    return dict(versoes._site(con, site_id))


def pendentes(doc: dict) -> list[str]:
    """Ids dos itens sugeridos que ele ainda nao conferiu e que aparecem no site, na ordem da pagina."""
    return [i["id"] for s in doc["secoes"] if documento.aparece(s, doc["contato"]) for i in documento.itens_visiveis(s) if i["exemplo"]]


def apelido(nome: str) -> str:
    """O nome para endereco e pasta: "Barbearia do Zé" vira "barbearia-do-ze"."""
    return re.sub(r"[^a-z0-9]+", "-", normal(nome)).strip("-")[:60].strip("-") or "site"


def exemplos(doc: dict) -> int:
    return len(pendentes(doc))


def aprovar(con, site_id: int, agora: str, sim: bool = True) -> None:
    """Aprovado tira a faixa de amostra. So com tudo o que e exemplo conferido (I5)."""
    if sim and (n := exemplos(versoes.ler(con, site_id))):
        raise ErroApp("tem_exemplo", "Ainda há 1 item de exemplo. Confira ou remova antes de aprovar." if n == 1 else f"Ainda há {n} itens de exemplo. Confira ou remova antes de aprovar.")
    with db.escrita(con):
        con.execute("UPDATE sites SET situacao=?, atualizado_em=? WHERE id=? AND situacao<>'entregue'", ("aprovado" if sim else "rascunho", agora, site_id))


def autorizar_fotos(con, site_id: int, agora: str, sim: bool) -> None:
    """O dono da empresa deu o ok para usar as fotos dela na internet (E5)."""
    versoes._site(con, site_id)
    with db.escrita(con):
        con.execute("UPDATE sites SET fotos_autorizadas_em=? WHERE id=?", (agora if sim else None, site_id))


def trocar_provedor(con, site_id: int, provedor: str) -> None:
    if provedor not in ("cloudflare", "gemini"):
        raise ErroApp("modelo_invalido", "Escolha quem faz as imagens.")
    with db.escrita(con):
        con.execute("UPDATE sites SET provedor_imagem=? WHERE id=?", (provedor, site_id))


# ---- modelo proprio (S7): leva desenho e secoes, nunca texto, contato, nome ou foto
def salvar_modelo(con, site_id: int, nome: str, agora: str) -> int:
    nome = documento.limpar(nome).strip()[:60]
    if not nome:
        raise ErroApp("falta_dado", "Dê um nome ao modelo.")
    doc = versoes.ler(con, site_id)
    fundo = lambda s: s["fundo"] if s["fundo"]["tipo"] != "imagem" else {"tipo": "cor", "valor": "suave"}      # noqa: E731
    conteudo = {"modelo": doc["modelo"], "visual": doc["visual"], "tema": doc["tema"],
                "secoes": [{"tipo": s["tipo"], "variante": s["variante"], "visivel": s["visivel"], "fundo": fundo(s), "estilos": {k: c["estilo"] for k, c in s["campos"].items() if c["estilo"]}} for s in doc["secoes"]]}
    with db.escrita(con):
        if con.execute("SELECT 1 FROM modelos_proprios WHERE nome=?", (nome,)).fetchone():
            raise ErroApp("nome_repetido", "Já existe um modelo com esse nome. Escolha outro.")
        return con.execute("INSERT INTO modelos_proprios(nome,modelo_base,conteudo,criado_em) VALUES(?,?,?,?)", (nome, doc["modelo"], json.dumps(conteudo, ensure_ascii=False), agora)).lastrowid


def modelos_proprios(con) -> list[dict]:
    return [{"id": r["id"], "nome": r["nome"], "base": MODELOS[r["modelo_base"]], "criado_em": r["criado_em"]} for r in con.execute("SELECT id, nome, modelo_base, criado_em FROM modelos_proprios ORDER BY nome")]


def apagar_modelo(con, ident: int) -> None:
    with db.escrita(con):
        con.execute("DELETE FROM modelos_proprios WHERE id=?", (ident,))


def _proprio(con, ident: int) -> dict:
    r = con.execute("SELECT conteudo FROM modelos_proprios WHERE id=?", (ident,)).fetchone()
    if r is None:
        raise ErroApp("nao_achei", "Esse modelo não existe mais.")
    return json.loads(r[0])


def _vestir(doc: dict, desenho: dict) -> dict:
    """Poe o desenho guardado no site novo. Os textos continuam sendo os da empresa nova."""
    prontas, novas = {}, []
    for s in doc["secoes"]:
        prontas.setdefault(s["tipo"], []).append(s)
    for d in desenho["secoes"]:
        fila = prontas.get(d["tipo"])
        s = fila.pop(0) if fila else documento.secao(d["tipo"], d["variante"], {"titulo": TIPOS[d["tipo"]].nome})
        s.update(variante=d["variante"], visivel=d["visivel"], fundo=d["fundo"])
        for campo, estilo in d["estilos"].items():
            s["campos"][campo]["estilo"] = dict(estilo)
        novas.append(s)
    doc = {**doc, "tema": desenho["tema"], "secoes": novas}
    operacoes._soltar(doc)
    return documento.conferir(doc)
