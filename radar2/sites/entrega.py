"""Site vendido: a lista a conferir e a pasta pronta, que abre por dois cliques e sem internet (E8, ENT1 a ENT3)."""
import shutil
from copy import deepcopy
from html import escape
from pathlib import Path

from radar2.config import recurso
from radar2.dados import db
from radar2.erros import ErroApp
from radar2.sites import documento, imagens, pacote, projetos, render, versoes

_LEIA = """{nome}

COMO ABRIR
Dê dois cliques em index.html. O site abre no navegador, mesmo sem internet.

O QUE TEM NESTA PASTA
index.html   a página inteira
imagens      as fotos
fontes       os tipos de letra, com a licença de cada um
animar.js    os movimentos da página
{extra}
GUARDE UMA CÓPIA
Copie esta pasta para outro lugar seguro. Com ela, o site pode ir para qualquer hospedagem.

COMO PÔR NO AR, OU MUDAR DE HOSPEDAGEM
1. Contrate uma hospedagem de site comum (estática). Há opções grátis.
2. Envie tudo o que está nesta pasta, sem mudar os nomes nem os lugares.
3. Aponte o seu domínio para a hospedagem. A ajuda da hospedagem mostra o passo a passo.

O DOMÍNIO
O domínio é o endereço do site, como nomedaloja.com.br. Registre no seu nome ou no nome da empresa e renove antes do vencimento, para não perder o endereço.
"""


def conferir(con, site_id: int) -> list[dict]:
    """ok None: so ele pode dizer."""
    s, doc = projetos.ficha(con, site_id), versoes.ler(con, site_id)
    c, quantos = doc["contato"], projetos.exemplos(doc)
    da_empresa = any(imagens.origem(con, sha) == "foto_empresa" for sha in documento.imagens(doc))
    contato = ". ".join(f"{nome}: {c[campo]}" for campo, nome in (("whatsapp", "WhatsApp"), ("telefone", "Telefone"), ("endereco", "Endereço"), ("instagram", "Instagram")) if c.get(campo))
    linhas = (
        ("aprovado", "Textos aprovados", s["situacao"] in ("aprovado", "entregue"), "Marque o site como aprovado no editor."),
        ("exemplo", "Nada marcado como exemplo", quantos == 0, "Confira ou tire os itens de exemplo no editor."),
        ("fotos", "Fotos com o ok do dono", not da_empresa or bool(s["fotos_autorizadas_em"]), "O site usa fotos da empresa. Marque o ok do dono em Enviar."),
        ("contato", "Contato certo", None if c["whatsapp"] or c["telefone"] else False, contato if c["whatsapp"] or c["telefone"] else "Preencha o WhatsApp ou o telefone no editor."),
    )
    return [{"id": i, "texto": t, "ok": ok, "dica": d if ok is not True else ""} for i, t, ok, d in linhas]


def _sem_demonstracao(doc: dict) -> dict:
    copia = deepcopy(doc)
    sairam = {s["id"] for s in copia["secoes"] if documento.TIPOS[s["tipo"]].demonstracao}
    copia["secoes"] = [s for s in copia["secoes"] if s["id"] not in sairam]

    def soltar(no):
        if isinstance(no, dict):
            if no.get("tipo") == "secao" and no.get("valor") in sairam:
                no.update(tipo="whatsapp", valor="")
            for x in no.values():
                soltar(x)
        elif isinstance(no, list):
            for x in no:
                soltar(x)
    soltar(copia["secoes"])
    return copia


def _nome_da_pasta(pasta: Path, nome: str) -> Path:
    base = projetos.apelido(nome)
    n = 1
    while (destino := pasta / (base if n == 1 else f"{base}-{n}")).exists():
        n += 1
    return destino


def _montar(doc: dict, nome: str, destino: Path, assinatura: str) -> None:
    dados = {sha: imagens.ler(sha) for sha in documento.imagens(doc)}
    pacote.tirar_imagens(doc, {sha for sha, x in dados.items() if x is None})
    documento.conferir(doc)
    (destino / "imagens").mkdir(parents=True)
    (destino / "fontes").mkdir()
    for sha, x in dados.items():
        if x is not None:
            (destino / "imagens" / f"{sha[:12]}.webp").write_bytes(x)
    for fonte in {doc["tema"]["fonte_titulo"], doc["tema"]["fonte_texto"]}:
        for arquivo in (f"{fonte}.woff2", f"{fonte}-OFL.txt"):
            shutil.copyfile(recurso("sites", "fontes", arquivo), destino / "fontes" / arquivo)
    shutil.copyfile(recurso("sites", "animar.js"), destino / "animar.js")
    x, medir = doc["extras"], ""
    if x["pixel"] or x["ga4"]:
        shutil.copyfile(recurso("sites", "aceite.js"), destino / "aceite.js")
        medir = f'<script src="aceite.js" defer data-pixel="{escape(x["pixel"], quote=True)}" data-ga4="{escape(x["ga4"], quote=True)}"></script>'
    html = render.renderizar(doc, False, medir, assinatura=assinatura if x["assinatura"] else "", imagem=lambda sha: f"imagens/{sha[:12]}.webp")
    (destino / "index.html").write_text(html, encoding="utf-8", newline="")
    extra = "aceite.js    pergunta sobre cookies antes de medir visitas\n" if medir else ""
    (destino / "LEIA-ME.txt").write_text(_LEIA.format(nome=nome, extra=extra), encoding="utf-8-sig", newline="\r\n")


def fazer(con, site_id: int, pasta: Path, agora: str, *, assinatura: str = "") -> Path:
    """Nunca troca nem apaga uma pasta que ja existe: a proxima sai com outro numero."""
    if falta := next((x for x in conferir(con, site_id) if x["ok"] is False), None):
        raise ErroApp("falta_conferir", falta["dica"])
    s, doc = projetos.ficha(con, site_id), _sem_demonstracao(versoes.ler(con, site_id))
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        destino = _nome_da_pasta(pasta, s["nome"])
        novo = destino.with_name(destino.name + ".novo")
        novo.mkdir()
    except OSError:
        raise ErroApp("entrega_falhou", "Não consegui criar a pasta do site. Confira o espaço no disco e tente de novo.") from None
    try:
        _montar(doc, s["nome"], novo, assinatura)
        novo.rename(destino)
    except (OSError, ErroApp):
        shutil.rmtree(novo, ignore_errors=True)
        raise ErroApp("entrega_falhou", "Não consegui montar a pasta do site. Confira o espaço no disco e tente de novo.") from None
    with db.escrita(con):
        con.execute("UPDATE sites SET situacao='entregue', atualizado_em=? WHERE id=?", (agora, site_id))
        con.execute("INSERT INTO sites_entregues(site_id,entregue_em) VALUES(?,?) ON CONFLICT(site_id) DO UPDATE SET entregue_em=excluded.entregue_em", (site_id, agora))
        con.execute("INSERT OR REPLACE INTO pastas_entregues VALUES(?,?)", (destino.name, site_id))
    return destino
