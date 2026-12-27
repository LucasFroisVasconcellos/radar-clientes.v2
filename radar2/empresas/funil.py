"""Mudar de etapa e tudo o que vem junto (V1), desfazer, 'respondeu' e o endereco do WhatsApp (V4)."""
import sqlite3
from contextlib import closing
from urllib.parse import quote

from radar2.agenda import retornos
from radar2.config import pasta_dados
from radar2.dados import datas, db, dinheiro
from radar2.empresas import marcados
from radar2.empresas.etapas import ETAPAS
from radar2.erros import ErroApp

MOTIVOS_PERDIDO = {"preco": "Achou caro", "sem_interesse": "Não quer site", "ja_tem": "Já tem quem faz", "sem_resposta": "Nunca respondeu", "fechou": "A empresa fechou", "outro": "Outro motivo"}
_VOLTAM = ("etapa", "no_funil", "abordado_em", "respondeu_em", "fechado_em", "valor_venda_centavos", "motivo_perdido", "movimento_em", "atualizado_em")


def _ler(con, empresa_id):
    e = con.execute("SELECT * FROM empresas WHERE id=? AND excluido_em IS NULL", (empresa_id,)).fetchone()
    if e is None:
        raise ErroApp("nao_achei", "Essa empresa não está mais aqui.")
    return e


def _gravar(con, e, versao: int, campos: dict) -> None:
    pares = ",".join(f"{c}=?" for c in campos)
    if con.execute(f"UPDATE empresas SET {pares}, versao=versao+1 WHERE id=? AND versao=?", (*campos.values(), e["id"], versao)).rowcount != 1:  # noqa: S608
        raise ErroApp("mudou", "Isso mudou em outro lugar. Já atualizei a tela.")


def _evento(con, empresa_id, tipo, de, para, agora):
    con.execute("INSERT INTO eventos_empresa(empresa_id,tipo,de,para,criado_em) VALUES(?,?,?,?,?)", (empresa_id, tipo, de, para, agora))


def amostras_no_ar(con, empresa_id: int) -> list[str]:
    return [r[0] for r in con.execute("SELECT a.codigo FROM amostras a JOIN sites s ON s.id=a.site_id WHERE s.empresa_id=? AND a.retirada_em IS NULL", (empresa_id,))]


def o_que_pede(atual: str, nova: str) -> str:
    """"nada" (ja esta la), "dado" (dia, valor ou motivo), "confirmar" ou "muda"."""
    if nova == atual:
        return "nada"
    return "dado" if nova in ("agendado", "convertido", "perdido") else "confirmar" if nova == "nao_contatar" else "muda"


def do_formulario(nova: str, dado: dict, agora: str) -> dict:
    """O que foi escrito na janela, pronto para `mudar_etapa`."""
    if nova == "agendado":
        return {"inicio": datas.marcada(dado, agora), "tipo": dado.get("tipo")}
    return {"valor_centavos": dinheiro.ler(str(dado.get("valor", "")))} if nova == "convertido" else {"motivo": dado.get("motivo")}


def segredo_para(con, nova: str) -> bytes:
    return marcados.segredo(con) if nova == "nao_contatar" else b""


def oferece_cobranca(nova: str) -> bool:
    return nova == "convertido"


def pergunta_se_enviou(e: dict) -> bool:
    return e["etapa"] == "base"


def ja_abordada(e: dict, marcas: set, segredo: bytes) -> bool:
    """Ainda na base aqui, mas o telefone foi abordado antes, talvez no Radar antigo (BUS6)."""
    return e["etapa"] == "base" and bool(e["telefone_e164"] and marcas) and marcados.codigo(e["telefone_e164"], segredo) in marcas


def mudar_etapa(con, empresa_id: int, versao: int, nova: str, agora: str, *, segredo: bytes, inicio=None, tipo="reuniao", valor_centavos=None, motivo=None) -> dict:
    if nova not in ETAPAS:
        raise ErroApp("etapa_invalida", "Essa etapa não existe.")
    with db.escrita(con):
        e = _ler(con, empresa_id)
        if e["etapa"] == "nao_contatar":
            raise ErroApp("nao_contatar", "Essa pessoa pediu para não ser contatada. Para voltar atrás, use Ajustes.")
        campos = {"etapa": nova, "movimento_em": agora, "atualizado_em": agora}
        if nova != "nao_contatar":
            campos["no_funil"] = 1       # mexeu na etapa: quer acompanhar
        if nova != "convertido":
            campos["fechado_em"] = None
        if nova != "perdido":
            campos["motivo_perdido"] = None
        criados, cancelados, amostras = [], [], []
        if nova == "agendado":
            if not datas.valida(inicio) or tipo not in ("reuniao", "ligacao"):
                raise ErroApp("falta_dado", "Escolha o dia e a hora.")
        elif nova == "convertido":
            if type(valor_centavos) is not int or not 0 < valor_centavos <= 99_999_999:
                raise ErroApp("falta_dado", "Digite o valor da venda.")
            campos |= {"valor_venda_centavos": valor_centavos, "fechado_em": agora}
        elif nova == "perdido":
            if motivo not in MOTIVOS_PERDIDO:
                raise ErroApp("falta_dado", "Escolha o motivo.")
            campos["motivo_perdido"] = motivo
        elif nova == "abordado":
            campos |= {"abordado_em": agora, "respondeu_em": None}
        _gravar(con, e, versao, campos)
        if nova in ("abordado", "agendado", "convertido", "perdido", "nao_contatar"):
            cancelados = retornos.cancelar(con, empresa_id, so_retornos=nova != "nao_contatar")
        if nova == "abordado":
            vez = con.execute("SELECT count(*) FROM eventos_empresa WHERE empresa_id=? AND tipo='etapa' AND para='abordado'", (empresa_id,)).fetchone()[0] + 1
            criados = retornos.criar(con, empresa_id, vez, agora)
        elif nova == "agendado":
            titulo = f"{'Reunião' if tipo == 'reuniao' else 'Ligação'}: {e['nome']}"
            criados = [con.execute("INSERT INTO compromissos(empresa_id,tipo,titulo,inicio,criado_em) VALUES(?,?,?,?,?)", (empresa_id, tipo, titulo, inicio, agora)).lastrowid]
        elif nova == "nao_contatar":
            amostras = amostras_no_ar(con, empresa_id)
            if e["telefone_e164"]:
                marcados.marcar(con, e["telefone_e164"], "nao_contatar", "radar2", agora, segredo)
                bloquear_telefone(con, e["telefone_e164"], agora)
        _evento(con, empresa_id, "etapa", e["etapa"], nova, agora)
    volta = None if nova == "nao_contatar" else {"empresa": empresa_id, "versao": versao + 1, "de": nova, "campos": {c: e[c] for c in _VOLTAM}, "criados": criados, "cancelados": cancelados}
    return {"desfazer": volta, "amostras_para_tirar": amostras}


def bloquear_telefone(con, e164: str, agora: str) -> None:
    """O pedido vale para o telefone: outras fichas com o mesmo numero tambem ficam fora."""
    for outra in con.execute("SELECT id, etapa FROM empresas WHERE telefone_e164=? AND etapa<>'nao_contatar'", (e164,)).fetchall():
        con.execute("UPDATE empresas SET etapa='nao_contatar', movimento_em=?, versao=versao+1 WHERE id=?", (agora, outra["id"]))
        retornos.cancelar(con, outra["id"], so_retornos=False)
        _evento(con, outra["id"], "etapa", outra["etapa"], "nao_contatar", agora)


def herdar_da_volta(con, agora: str) -> int:
    """Voltar uma copia antiga nao solta quem pediu para parar depois dela. Uma vez por volta. Devolve quantas fichas bloqueou."""
    presas = 0
    for guarda in sorted(pasta_dados().glob("antes-da-volta-*")):
        feito, velho = guarda / "bloqueios-herdados.txt", guarda / "dados.db"
        if feito.exists() or not velho.exists():
            continue
        with closing(sqlite3.connect(velho)) as antes:
            marcas = antes.execute("SELECT * FROM telefones_marcados WHERE motivo='nao_contatar'").fetchall()
            fones = [r[0] for r in antes.execute("SELECT DISTINCT telefone_e164 FROM empresas WHERE etapa='nao_contatar' AND telefone_e164 IS NOT NULL")]
        if marcas or fones:
            segredo = marcados.segredo(con)
            with db.escrita(con):
                con.executemany("INSERT OR IGNORE INTO telefones_marcados VALUES(?,?,?,?)", marcas)
                for fone in fones:                     # a copia de outro PC traz outro segredo: o codigo e refeito pelo telefone
                    marcados.marcar(con, fone, "nao_contatar", "radar2", agora, segredo)
                for (fone,) in con.execute("SELECT DISTINCT telefone_e164 FROM empresas WHERE telefone_e164 IS NOT NULL AND etapa<>'nao_contatar'").fetchall():
                    if marcados.situacao(con, fone, segredo) == "nao_contatar":
                        bloquear_telefone(con, fone, agora)
                        presas += 1
        feito.write_text(agora, encoding="utf-8")
    return presas


def voltar_a_contatar(con, empresa_id: int, agora: str, segredo: bytes) -> None:
    with db.escrita(con):
        e = _ler(con, empresa_id)
        if e["etapa"] != "nao_contatar":
            raise ErroApp("etapa_invalida", "Essa empresa não está em Não contatar.")
        iguais = [empresa_id]
        if e["telefone_e164"]:
            marcados.desmarcar(con, e["telefone_e164"], "nao_contatar", segredo)
            iguais = [r[0] for r in con.execute("SELECT id FROM empresas WHERE telefone_e164=? AND etapa='nao_contatar'", (e["telefone_e164"],))]
        for ident in iguais:
            con.execute("UPDATE empresas SET etapa='base', movimento_em=?, versao=versao+1 WHERE id=?", (agora, ident))
            _evento(con, ident, "etapa", "nao_contatar", "base", agora)


def desfazer(con, volta: dict, agora: str) -> None:
    with db.escrita(con):
        e = _ler(con, volta["empresa"])
        _gravar(con, e, volta["versao"], volta["campos"])
        con.executemany("DELETE FROM compromissos WHERE id=? AND google_id IS NULL", [(i,) for i in volta["criados"]])
        con.executemany("UPDATE compromissos SET situacao='cancelado' WHERE id=?", [(i,) for i in volta["criados"]])
        con.executemany("UPDATE compromissos SET situacao='aberto' WHERE id=?", [(i,) for i in volta["cancelados"]])
        _evento(con, volta["empresa"], "desfeito", volta["de"], volta["campos"]["etapa"], agora)


def respondeu(con, empresa_id: int, versao: int, agora: str) -> dict:
    """Marca, nao etapa. Cancela os retornos abertos."""
    with db.escrita(con):
        e = _ler(con, empresa_id)
        if e["etapa"] == "nao_contatar":
            raise ErroApp("nao_contatar", "Essa pessoa pediu para não ser contatada.")
        _gravar(con, e, versao, {"respondeu_em": agora, "movimento_em": agora, "atualizado_em": agora})
        cancelados = retornos.cancelar(con, empresa_id)
        _evento(con, empresa_id, "respondeu", None, None, agora)
    return {"desfazer": {"empresa": empresa_id, "versao": versao + 1, "de": "respondeu", "campos": {c: e[c] for c in _VOLTAM}, "criados": [], "cancelados": cancelados}}


def whatsapp(con, empresa_id: int, texto: str) -> str:
    """So monta o endereco. Quem abre e a tela, com um clique dele; quem envia e ele; a etapa nao muda (FUN4)."""
    e = _ler(con, empresa_id)
    if e["etapa"] == "nao_contatar":
        raise ErroApp("nao_contatar", "Essa pessoa pediu para não ser contatada.")
    if not e["telefone_e164"]:
        raise ErroApp("sem_telefone", "Essa empresa não tem telefone. Edite a ficha para pôr um.")
    return f"https://wa.me/{e['telefone_e164'][1:]}?text={quote(texto[:2000], safe='')}"


_ABERTURAS = {
    "sem_site": "Não vi um site próprio de vocês.",
    "so_rede_social": "Vi a rede social de vocês e não achei um site próprio.",
    "so_plataforma": "Vi que a página de vocês fica dentro de outra plataforma.",
    "fora_do_ar": "Tentei abrir o site de vocês e ele não carregou.",
}


def mensagem_inicial(e, meu_nome: str = "", minha_cidade: str = "") -> str:
    """So oferece a amostra: ela pode ainda nao existir, entao o texto nao diz que esta pronta."""
    nome, cidade = meu_nome.strip(), minha_cidade.strip()
    quem = f"Sou o {nome}{f', de {cidade}' if cidade else ''}. " if nome else ""
    google = "Achei vocês no Google. " if e["origem"] in ("busca", "link_google") else ""
    visto = f"{google}{_ABERTURAS.get(e['situacao_site'], '')}".strip()
    return (f"Oi, tudo bem? Aí é {e['nome']}?\n\n{quem}Faço sites. {visto}".strip() +
            "\n\nSe preferirem não receber mensagens, é só avisar. Posso mandar uma amostra de site?")


def mensagem(e, meu_nome: str = "", minha_cidade: str = "") -> str:
    """Texto pronto para a etapa. Reuniao marcada e cliente fechado: quem usa escreve."""
    if e["etapa"] == "base":
        return mensagem_inicial(e, meu_nome, minha_cidade)
    if e["etapa"] in ("abordado", "follow_up") and not e["respondeu_em"]:
        quem = f"Aqui é o {meu_nome.strip()}, falei" if meu_nome.strip() else "Falei"
        return (f"Oi, aí é {e['nome']}? {quem} com vocês sobre um site.\n\n"
                "Posso mandar um link com a amostra? Se preferirem não receber mensagens, é só avisar.")
    return ""
