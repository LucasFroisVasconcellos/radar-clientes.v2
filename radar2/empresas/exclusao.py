"""Excluir, lixeira de 30 dias, apagar de vez, dados do titular e a pergunta dos 6 meses (D2, D3, AMO6, LGP3, LGP4, LGP6)."""
import json
import shutil
import sqlite3
from contextlib import closing

from radar2 import chaves, rede
from radar2.agenda import google, retornos, sincronia
from radar2.config import pasta_dados
from radar2.dados import datas, db
from radar2.dados.textos import normal
from radar2.empresas.etapas import ETAPAS
from radar2.erros import ErroApp
from radar2.publicar.kv import Acesso
from radar2.receita import importar
from radar2.sites import amostra, imagens

LIXEIRA = 30
PARADA = 182
_ESPERA = {"sem_internet", "servico_fora", "cota"}


def _acesso() -> Acesso:
    return Acesso(*(chaves.segredo(f"cloudflare_{x}") for x in ("conta", "token", "kv")))


def excluir(con, ident: int, agora: str) -> list[int]:
    """Vai para a lixeira. O relogio tira a amostra do ar. Devolve os compromissos cancelados, para desfazer."""
    with db.escrita(con):
        if con.execute("UPDATE empresas SET excluido_em=?, atualizado_em=?, versao=versao+1 WHERE id=? AND excluido_em IS NULL", (agora, agora, ident)).rowcount != 1:
            raise ErroApp("nao_achei", "Essa empresa não está mais aqui.")
        return retornos.cancelar(con, ident, so_retornos=False)


def voltar(con, ident: int, agora: str, cancelados=()) -> None:
    with db.escrita(con):
        if con.execute("UPDATE empresas SET excluido_em=NULL, atualizado_em=?, versao=versao+1 WHERE id=? AND excluido_em IS NOT NULL", (agora, ident)).rowcount != 1:
            raise ErroApp("nao_achei", "Essa empresa não está na lixeira.")
        con.executemany("UPDATE compromissos SET situacao='aberto', google_situacao=CASE WHEN google_situacao='nao' THEN 'nao' ELSE 'pendente' END WHERE id=? AND situacao='cancelado'", [(c,) for c in cancelados])


def lixeira(con, agora: str) -> list[dict]:
    hoje = datas.dia(agora)
    return [{"id": r["id"], "nome": r["nome"], "cidade": r["cidade"], "google": presos_no_google(con, [r["id"]]), "faltam": max(0, LIXEIRA - (hoje - datas.dia(r["excluido_em"])).days)}
            for r in con.execute("SELECT id, nome, cidade, excluido_em FROM empresas WHERE excluido_em IS NOT NULL ORDER BY excluido_em DESC, id")]


def presos_no_google(con, ids) -> int:
    """Compromissos que continuam na Agenda Google porque a conta foi desligada no app."""
    c = sincronia.conta()
    if c.get("renova") and c.get("agenda"):
        return 0
    return sum(con.execute("SELECT count(*) FROM compromissos WHERE empresa_id=? AND google_id IS NOT NULL AND google_situacao<>'nao'", (i,)).fetchone()[0] for i in ids)


def _tirar_da_internet(con, ident: int, agora: str, pedir) -> None:
    """Primeiro o que esta fora do PC. Se falhar, nada e apagado aqui: sem a ficha, ninguem saberia mais o que tirar."""
    for a in con.execute("SELECT a.id FROM amostras a JOIN sites s ON s.id=a.site_id WHERE s.empresa_id=? AND a.retirada_em IS NULL AND a.expira_em>?", (ident, agora)).fetchall():
        amostra.tirar(con, a["id"], agora, acesso=_acesso(), pedir=pedir)
    eventos = con.execute("SELECT id, google_id FROM compromissos WHERE empresa_id=? AND google_id IS NOT NULL AND google_situacao<>'nao'", (ident,)).fetchall()
    c = sincronia.conta() if eventos else {}
    if c.get("renova") and c.get("agenda"):
        token = google.acesso({k: c[k] for k in ("id", "segredo")}, c["renova"], pedir=pedir)
        for e in eventos:
            google.apagar(token, c["agenda"], e["google_id"], pedir=pedir)
            with db.escrita(con):
                con.execute("UPDATE compromissos SET google_id=NULL, google_situacao='nao' WHERE id=?", (e["id"],))


def apagar_de_vez(con, ident: int, agora: str, *, pedir=rede.pedir, deixar_no_google: bool = False) -> None:
    e = con.execute("SELECT * FROM empresas WHERE id=?", (ident,)).fetchone()
    if e is None or e["excluido_em"] is None:
        raise ErroApp("nao_achei", "Essa empresa não está na lixeira.")
    if not deixar_no_google and presos_no_google(con, [ident]):
        raise ErroApp("google_saiu", "Há compromisso dela na sua Agenda Google. Entre de novo no Google em Ajustes para apagar lá também, ou apague a empresa pela lixeira.")
    try:
        _tirar_da_internet(con, ident, agora, pedir)
    except ErroApp as erro:
        if erro.codigo not in _ESPERA:
            raise
        with db.escrita(con):                              # vencida: o relogio tenta de novo a cada minuto
            con.execute("UPDATE empresas SET excluido_em=? WHERE id=?", (datas.mais_dias(agora, -LIXEIRA), ident))
        raise ErroApp("apagar_espera", "Preciso de internet para tirar a amostra ou o compromisso do ar. Vou apagar assim que ela voltar.") from None
    sites = [r[0] for r in con.execute("SELECT id FROM sites WHERE empresa_id=?", (ident,))]
    propostas = [r[0] for r in con.execute("SELECT id FROM propostas WHERE empresa_id=?", (ident,))]
    entregues = [r[0] for r in con.execute("SELECT p.nome FROM pastas_entregues p JOIN sites s ON s.id=p.site_id WHERE s.empresa_id=?", (ident,))]
    con.create_function("normal", 1, normal, deterministic=True)
    with db.escrita(con):
        so_dela = [r[0] for r in con.execute("SELECT DISTINCT i.sha256 FROM site_imagens i JOIN sites s ON s.id=i.site_id WHERE s.empresa_id=? "
                                             "AND NOT EXISTS (SELECT 1 FROM site_imagens o JOIN sites t ON t.id=o.site_id WHERE o.sha256=i.sha256 AND t.empresa_id IS NOT ?)", (ident, ident))]
        # A cobranca paga fica, com nome, valor e data, para as contas dele. A que teve recibo tambem: o numero nao pode sumir.
        con.execute("DELETE FROM cobrancas WHERE empresa_id=? AND situacao<>'paga' AND id NOT IN (SELECT cobranca_id FROM recibos)", (ident,))
        con.execute("DELETE FROM contratos_mensais WHERE empresa_id=? AND id NOT IN (SELECT contrato_id FROM cobrancas WHERE contrato_id IS NOT NULL)", (ident,))
        con.execute("UPDATE contratos_mensais SET encerrado_em=coalesce(encerrado_em,?) WHERE empresa_id=?", (datas.dia(agora).isoformat(), ident))
        con.execute("DELETE FROM buscas WHERE normal(ramo)=normal(?)", (e["nome"],))       # a busca feita pelo nome dela, vinda de um link
        con.execute("DELETE FROM trabalhos WHERE estado<>'rodando' AND ?<>'' AND instr(normal(progresso), ?) > 0", (normal(e["nome"]),) * 2)
        con.execute("DELETE FROM avisos WHERE chave_unica=?", (f"parada:{ident}",))
        con.execute("DELETE FROM empresas WHERE id=?", (ident,))
        con.executemany("DELETE FROM imagens WHERE sha256=?", [(s,) for s in so_dela])
    _limpar_arquivos(so_dela, sites, propostas, entregues)
    try:
        _limpar_receita(e)
        con.execute("VACUUM")
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    except sqlite3.OperationalError:
        raise ErroApp("limpeza_depois", "Apaguei a empresa. A limpeza do arquivo termina na próxima exclusão.") from None


def _limpar_arquivos(so_dela, sites, propostas, entregues) -> None:
    base = pasta_dados()
    alvos = [imagens.caminho(s) for s in so_dela] + [base / "propostas" / f"proposta-{p}.pdf" for p in propostas]
    alvos += [a for s in sites for a in (base / "fotos").glob(f"site-{s}-*")]
    alvos += list(base.glob("dados.antes-da-*.db"))        # retratos do banco antes de uma atualizacao: tambem tinham o telefone
    pastas = [base / "entregas" / n for n in entregues] + list(base.glob("antes-da-volta-*")) + [base / "volta-pronta"]
    for a in alvos:
        a.unlink(missing_ok=True)
    for p in pastas:
        shutil.rmtree(p, ignore_errors=True)


def _limpar_receita(e) -> None:
    if not importar.arquivo().exists() or not (e["cnpj"] or e["telefone_e164"]):
        return
    with closing(importar.abrir()) as r:
        with db.escrita(r):
            for parte in ("", "novos_"):
                r.execute(f"DELETE FROM {parte}estabelecimentos WHERE cnpj=? OR telefone=?", (e["cnpj"], e["telefone_e164"]))  # noqa: S608
                r.execute(f"DELETE FROM {parte}socios WHERE raiz=? AND raiz NOT IN (SELECT raiz FROM {parte}estabelecimentos)", ((e["cnpj"] or "")[:8],))  # noqa: S608
        r.execute("VACUUM")                                # o que uma carga antiga deixou para tras tambem some
        r.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def esvaziar_vencidas(con, agora: str, *, pedir=rede.pedir) -> int:
    """Item do relogio: o que esta na lixeira ha 30 dias, e o que esperava a internet."""
    feitas, primeiro = 0, None
    for r in con.execute("SELECT id FROM empresas WHERE excluido_em<=? ORDER BY id", (datas.mais_dias(agora, -LIXEIRA),)).fetchall():
        try:
            apagar_de_vez(con, r["id"], agora, pedir=pedir)
            feitas += 1
        except ErroApp as erro:
            if erro.codigo == "apagar_espera":
                return feitas
            if erro.codigo == "google_saiu":               # a lixeira mostra; quem decide e ele
                continue
            primeiro = primeiro or erro
    if primeiro:
        raise primeiro
    return feitas


# ---- pedido do titular
def dados_da_empresa(con, ident: int) -> dict:
    e = con.execute("SELECT * FROM empresas WHERE id=?", (ident,)).fetchone()
    if e is None:
        raise ErroApp("nao_achei", "Essa empresa não está mais aqui.")

    def lista(sql):
        return [dict(r) for r in con.execute(sql, (ident,))]
    origem = {"busca": "busca no Google", "link_google": "link do Google", "receita": "base pública da Receita Federal", "manual": "digitado"}[e["origem"]]
    return {"empresa": {**{k: v for k, v in dict(e).items() if v not in (None, "") and k not in ("versao", "campos_editados", "no_funil")}, "de_onde_veio": origem, "etapa": ETAPAS[e["etapa"]]},
            "notas": lista("SELECT texto, criado_em FROM notas WHERE empresa_id=? ORDER BY id"), "historico": lista("SELECT tipo, de, para, criado_em FROM eventos_empresa WHERE empresa_id=? ORDER BY id"),
            "compromissos": lista("SELECT tipo, titulo, detalhe, inicio, situacao FROM compromissos WHERE empresa_id=? ORDER BY inicio"), "sites": lista("SELECT nome, modelo, situacao, criado_em FROM sites WHERE empresa_id=? ORDER BY id"),
            "roteiros": lista("SELECT tipo, texto, atualizado_em FROM roteiros WHERE empresa_id=? ORDER BY id"),
            "propostas": [{**r, "dados": json.loads(r["dados"])} for r in lista("SELECT dados, total_centavos, validade, criado_em FROM propostas WHERE empresa_id=? ORDER BY id")],
            "cobrancas": lista("SELECT nome_cliente, descricao, valor_centavos, vencimento, situacao, paga_em FROM cobrancas WHERE empresa_id=? ORDER BY vencimento"),
            "recibos": lista("SELECT r.numero, r.emitido_em, r.cancelado_em, r.motivo FROM recibos r JOIN cobrancas c ON c.id=r.cobranca_id WHERE c.empresa_id=? ORDER BY r.numero"),
            "mensalidades": lista("SELECT nome_cliente, valor_centavos, dia, inicio, encerrado_em FROM contratos_mensais WHERE empresa_id=? ORDER BY id"),
            "analise_do_site": lista("SELECT * FROM analises_site WHERE empresa_id=?"),
            "amostras": lista("SELECT a.publicada_em, a.expira_em, a.retirada_em, a.renovacoes FROM amostras a JOIN sites s ON s.id=a.site_id WHERE s.empresa_id=? ORDER BY a.id"),
            "conversas": lista("SELECT s.nome AS site, c.autor, c.texto FROM conversa_site c JOIN sites s ON s.id=c.site_id WHERE s.empresa_id=? ORDER BY c.id"),
            "indicacoes": lista("SELECT quem, contato, criado_em FROM indicacoes WHERE empresa_id=? ORDER BY id")}


def em_texto(dados: dict) -> str:
    def itens(valor, recuo):
        if isinstance(valor, dict):
            return "\n".join(f"{recuo}{k.replace('_', ' ')}: " + (("\n" + itens(v, recuo + "  ")) if isinstance(v, dict | list) and v else str("" if v in (None, [], {}) else v)) for k, v in valor.items())
        if isinstance(valor, list):
            return "\n".join(itens(v, recuo) if isinstance(v, dict | list) else f"{recuo}{v}" for v in valor)
        return f"{recuo}{valor}"
    return "\n\n".join(f"{nome.upper()}\n{itens(valor, '  ') if valor else '  nada'}" for nome, valor in dados.items()) + "\n"


# ---- parada ha 6 meses
def paradas(con, agora: str) -> list[dict]:
    limite = datas.mais_dias(agora, -PARADA)
    return [{"id": r["id"], "nome": r["nome"], "cidade": r["cidade"], "etapa": ETAPAS[r["etapa"]], "desde": datas.dia_curto(datas.dia(r["movimento_em"]), datas.dia(agora))}
            for r in con.execute("SELECT e.* FROM empresas e LEFT JOIN avisos a ON a.chave_unica='parada:'||e.id WHERE e.excluido_em IS NULL AND e.etapa NOT IN ('convertido','nao_contatar') AND e.movimento_em<=? "
                                 "AND (a.visto_em IS NULL OR a.visto_em<=?) AND NOT EXISTS (SELECT 1 FROM compromissos c WHERE c.empresa_id=e.id AND c.situacao='aberto' AND c.inicio>?) "
                                 "AND NOT EXISTS (SELECT 1 FROM cobrancas c WHERE c.empresa_id=e.id) ORDER BY e.movimento_em, e.id", (limite, limite, agora))]


def manter(con, ids: list[int], agora: str) -> None:
    """Ele disse que fica. A pergunta volta daqui a 6 meses."""
    with db.escrita(con):
        con.executemany("INSERT INTO avisos(chave_unica,texto,criado_em,visto_em) VALUES(?,'Parada há 6 meses',?,?) ON CONFLICT(chave_unica) DO UPDATE SET visto_em=excluded.visto_em", [(f"parada:{i}", agora, agora) for i in ids])
