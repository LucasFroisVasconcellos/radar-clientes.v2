"""Publicação temporária com registro local antes de qualquer envio."""
import re
import secrets
import time
from contextlib import suppress
from datetime import UTC, datetime

from radar2 import rede
from radar2.dados import datas, db
from radar2.erros import ErroApp
from radar2.publicar import kv
from radar2.sites import pacote, projetos, versoes

DURACAO = 86_400
PROVA = 60                  # segundos para a amostra abrir, contando a rede


def endereco(worker, codigo, nome) -> str:
    """O nome da loja e so para quem le (E11): quem abre a pagina e o codigo sorteado."""
    return f"https://{worker}/{projetos.apelido(nome)}/{codigo}"


def atual(con, site_id) -> dict | None:
    linha = con.execute(
        "SELECT * FROM amostras WHERE site_id=? AND retirada_em IS NULL ORDER BY id DESC LIMIT 1", (site_id,),
    ).fetchone()
    return dict(linha) if linha else None


def conferir(con, site_id) -> None:
    site = projetos.ficha(con, site_id)
    if site["empresa_id"] is not None:
        empresa = con.execute("SELECT etapa, excluido_em FROM empresas WHERE id=?", (site["empresa_id"],)).fetchone()
        if empresa is None or empresa["excluido_em"] is not None:
            raise ErroApp("nao_achei", "Essa empresa foi excluída. Escolha outro site.")
        if empresa["etapa"] == "nao_contatar":
            raise ErroApp("nao_contatar", "Essa empresa pediu para não ser contatada.")
    if site["situacao"] == "entregue":
        raise ErroApp("site_entregue", "Esse site já foi entregue. Escolha outro site para a amostra.")


def _evento(con, site_id, para, agora):
    con.execute(
        "INSERT INTO eventos_empresa(empresa_id,tipo,de,para,criado_em) "
        "SELECT empresa_id,'amostra','',?,? FROM sites WHERE id=? AND empresa_id IS NOT NULL",
        (para, agora, site_id),
    )


def estado(a: dict | None, agora: str) -> str:
    """nenhuma, vencida, no_ar ou sem_prova (publicada, mas nao vi o link abrir)."""
    return "nenhuma" if a is None else "vencida" if a["expira_em"] <= agora else "no_ar" if a["conferida_em"] else "sem_prova"


def prazo(expira_em, agora: str) -> str:
    """"no_ar", "venceu" ou vazio, para a lista de sites."""
    return "" if not expira_em else "no_ar" if expira_em > agora else "venceu"


def _restaurar(con, ident, anterior):
    with db.escrita(con):
        if anterior is None:
            con.execute("DELETE FROM amostras WHERE id=?", (ident,))
        else:
            con.execute(
                "UPDATE amostras SET versao=?, publicada_em=?, expira_em=?, renovacoes=?, conferida_em=? WHERE id=?",
                (anterior["versao"], anterior["publicada_em"], anterior["expira_em"],
                 anterior["renovacoes"], anterior["conferida_em"], ident),
            )


def _provar(url, worker, html, pedir, dormir, renovando, relogio=time.monotonic) -> bool:
    """Espera ate 60 s, contando a rede lenta. Ao renovar vale tambem a copia anterior: o KV troca em cerca de 1 minuto e o endereco ja estava no ar."""
    abriu, fim = False, relogio() + PROVA
    for _ in range(20):
        resta = fim - relogio()
        if resta <= 0:
            break
        try:                        # metade para conectar, metade para responder
            resposta = pedir("GET", url + "?eu=1", meu_worker=worker, repetir=0, limite=10_000_000, prazo=min(30, resta / 2))
            if resposta.corpo == html:
                return True
            abriu = True
        except ErroApp as erro:
            if erro.codigo not in {"pedido_recusado", "servico_fora", "sem_internet"}:
                raise
        dormir(min(3, max(0, fim - relogio())))
    return abriu and renovando


def _desistir(con, ident, codigo, anterior, agora, acesso, pedir):
    """O link nao abriu: tira do ar. A renovada guarda o endereco para a proxima tentativa (AMO7)."""
    try:
        for prefixo in ("a:", "i:"):
            kv.apagar(acesso, prefixo + codigo, pedir=pedir)
    except ErroApp:
        raise ErroApp("nao_abriu", "Não consegui conferir o link nem tirar a amostra do ar. Veja a internet e tente de novo. Ela sai sozinha em 24 horas.") from None
    if anterior is None:
        _restaurar(con, ident, None)
    else:
        with db.escrita(con):
            con.execute("UPDATE amostras SET expira_em=? WHERE id=?", (agora, ident))
    raise ErroApp("nao_abriu", "O link não abriu em 60 segundos, então tirei a amostra do ar. Tente publicar de novo.")


def publicar(con, site_id, agora, *, acesso, worker, foto=None, assinatura="", pedir=rede.pedir, dormir=time.sleep) -> dict:
    if not worker:
        raise ErroApp("falta_ajuste", "Falta o endereço da página da amostra. Preencha em Ajustes, Limites e serviços.")
    conferir(con, site_id)
    site = projetos.ficha(con, site_id)
    doc, fotos_tiradas = pacote.sem_fotos(con, versoes.ler(con, site_id), bool(site["fotos_autorizadas_em"]), site_id)
    anterior = atual(con, site_id)
    codigo = anterior["codigo"] if anterior else secrets.token_urlsafe(16)
    url = endereco(worker, codigo, site["nome"])
    pronto = pacote.montar(doc, endereco=url, com_previa=foto is not None, assinatura=assinatura)
    expira = int(datas.ler(agora).timestamp()) + DURACAO
    expira_em = datas.escrever(datetime.fromtimestamp(expira, UTC))
    with db.escrita(con):
        if anterior:
            ident = anterior["id"]
            con.execute(
                "UPDATE amostras SET versao=?, publicada_em=?, expira_em=?, renovacoes=renovacoes+1, conferida_em=NULL WHERE id=?",
                (site["versao_atual"], agora, expira_em, ident),
            )
        else:
            ident = con.execute(
                "INSERT INTO amostras(site_id,codigo,versao,publicada_em,expira_em) VALUES(?,?,?,?,?)",
                (site_id, codigo, site["versao_atual"], agora, expira_em),
            ).lastrowid
    try:
        if foto is not None:
            kv.gravar(acesso, "i:" + codigo, pacote.previa(foto), expira=expira, metadata={"expira": expira}, pedir=pedir)
        kv.gravar(acesso, "a:" + codigo, pronto.html, expira=expira, metadata={"expira": expira, "script": pronto.script}, pedir=pedir)
    except Exception:
        # A limpeza da prévia não pode substituir a falha que impediu a publicação.
        with suppress(Exception):
            kv.apagar(acesso, "i:" + codigo, pedir=pedir)
        _restaurar(con, ident, anterior)
        raise
    if not _provar(url, worker, pronto.html, pedir, dormir, anterior is not None):
        _desistir(con, ident, codigo, anterior, agora, acesso, pedir)
    with db.escrita(con):
        con.execute("UPDATE amostras SET conferida_em=? WHERE id=?", (agora, ident))
        _evento(con, site_id, "renovada" if anterior else "publicada", agora)
    return {
        "id": ident, "codigo": codigo, "endereco": url, "expira_em": expira_em,
        "fotos_tiradas": fotos_tiradas, "reduziu": pronto.reduziu, "renovou": anterior is not None,
    }


def tirar(con, amostra_id, agora, *, acesso, pedir=rede.pedir):
    amostra = con.execute("SELECT * FROM amostras WHERE id=?", (amostra_id,)).fetchone()
    if amostra is None:
        raise ErroApp("nao_achei", "Essa amostra não existe mais. Atualize a lista.")
    if amostra["retirada_em"] is not None:
        return
    for prefixo in ("a:", "i:", "c:"):
        kv.apagar(acesso, prefixo + amostra["codigo"], pedir=pedir)
    with db.escrita(con):
        con.execute("UPDATE amostras SET retirada_em=? WHERE id=?", (agora, amostra_id))
        _evento(con, amostra["site_id"], "retirada", agora)


def tirar_bloqueadas(con, agora, *, acesso, pedir=rede.pedir) -> int:
    bloqueadas = con.execute(
        "SELECT a.id FROM amostras a JOIN sites s ON s.id=a.site_id JOIN empresas e ON e.id=s.empresa_id "
        "WHERE a.retirada_em IS NULL AND a.expira_em>? AND (e.etapa='nao_contatar' OR e.excluido_em IS NOT NULL) ORDER BY a.id",
        (agora,),
    ).fetchall()
    primeiro_erro, quantidade = None, 0
    for linha in bloqueadas:
        try:
            tirar(con, linha["id"], agora, acesso=acesso, pedir=pedir)
            quantidade += 1
        except Exception as erro:
            if primeiro_erro is None:
                primeiro_erro = erro
    if primeiro_erro is not None:
        raise primeiro_erro
    return quantidade


def aberturas(con, agora, *, acesso, pedir=rede.pedir) -> None:
    amostras = con.execute(
        "SELECT id, codigo FROM amostras WHERE expira_em>? AND retirada_em IS NULL AND conferida_em IS NOT NULL",
        (agora,),
    ).fetchall()
    for amostra in amostras:
        valor = kv.ler(acesso, "c:" + amostra["codigo"], pedir=pedir)
        if valor is not None and re.fullmatch(r"[0-9]{1,2}", valor):
            with db.escrita(con):
                con.execute("UPDATE amostras SET aberturas=? WHERE id=? AND aberturas<?", (int(valor), amostra["id"], int(valor)))
