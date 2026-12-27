"""Ponte da Agenda: dia, semana e retornos, e o login do Google."""
from datetime import date, timedelta

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot

from radar2 import tarefas
from radar2.agenda import compromissos, google, sincronia
from radar2.config import pasta_dados
from radar2.dados import datas, db
from radar2.erros import ErroApp
from radar2.telas.modelo_lista import ListaViva
from radar2.telas.ponte import Ponte, arquivo_local, protegido

_VISOES = ("dia", "semana", "retornos")
_NUVEM = {"ok": "No Google", "falhou": "O Google recusou"}


def _com_banco(funcao, *args):
    con = db.abrir(pasta_dados() / "dados.db")
    try:
        return funcao(con, *args)
    finally:
        con.close()


def _titulo_do_dia(quando: date, hoje: date) -> str:
    curto = datas.dia_curto(quando, hoje)
    semana = datas.SEMANA[quando.weekday()]
    return f"{curto.capitalize()}, {semana} {quando:%d/%m}" if curto in ("ontem", "hoje", "amanhã") else f"{semana.capitalize()}, {curto}"


class PonteAgenda(Ponte):
    mudou = Signal()
    pedir = Signal("QVariantMap")       # janela de compromisso novo ou de adiar

    def __init__(self, pai=None):
        super().__init__(pai)
        self.sincronia = sincronia.Sincronia()
        self._visao, self._base, self._login, self._saindo = "dia", datas.dia(db.agora()), None, False
        self._modelo = ListaViva(self._corridos, self.mudou, self)

    def trabalhando(self) -> bool:
        return self._login is not None or self._saindo

    def atualizar(self) -> None:
        self.mudou.emit()
        if self._app:
            self._app.inicio.atualizar()

    # ---- o que a tela mostra
    visao = Property(str, lambda s: s._visao, notify=mudou)

    @Property(str, notify=mudou)
    def periodo(self) -> str:
        hoje = datas.dia(db.agora())
        if self._visao == "retornos":
            return "Quem ainda não respondeu"
        return _titulo_do_dia(self._base, hoje) if self._visao == "dia" else f"{self._base:%d/%m} a {self._base + timedelta(days=6):%d/%m}"

    def _linha(self, c: dict, agora: str) -> dict:
        ligado = self.google["situacao"] == "ligado"
        return {"id": c["id"], "hora": datas.falada(c["inicio"], agora).split(", ")[1], "quando": datas.falada(c["inicio"], agora), "titulo": c["titulo"], "detalhe": c["detalhe"], "tipo": compromissos.TIPOS.get(c["tipo"], "Lembrete"),
                "empresa": c["empresa_id"] or 0, "feito": c["situacao"] == "feito", "atrasado": c["situacao"] == "aberto" and datas.passou(c["inicio"], agora), "nuvem": _NUVEM.get(c["google_situacao"], "" if datas.passou(c["inicio"], agora) else "Falta enviar") if ligado and c["situacao"] == "aberto" else ""}

    modeloGrupos = Property(QObject, lambda s: s._modelo.ler(), constant=True)

    def _corridos(self) -> list[dict]:
        """Os compromissos em fila; a lista escreve o nome do grupo quando ele muda."""
        return [{**c, "grupo": g["nome"]} for g in self.grupos for c in g["linhas"]]

    @property
    def grupos(self) -> list[dict]:
        agora = db.agora()
        hoje = datas.dia(agora)
        linhas = lambda lista: [self._linha(c, agora) for c in lista]      # noqa: E731
        if self._visao == "retornos":
            todos = compromissos.retornos(self.con)
            return [g for g in ({"nome": "Atrasados", "linhas": linhas([c for c in todos if datas.passou(c["inicio"], agora)])}, {"nome": "Próximos", "linhas": linhas([c for c in todos if not datas.passou(c["inicio"], agora)])}) if g["linhas"]]
        dias = 1 if self._visao == "dia" else 7
        saida = []
        if self._base <= hoje < self._base + timedelta(days=dias) and (velhos := compromissos.atrasados(self.con, agora)):
            saida.append({"nome": "Atrasados", "linhas": linhas(velhos)})
        return saida + [{"nome": _titulo_do_dia(quando, hoje), "linhas": linhas(do_dia)} for quando, do_dia in compromissos.por_dia(self.con, self._base, dias, hoje)]

    @Slot(int, result="QVariantList")
    def daEmpresa(self, empresa: int) -> list[dict]:
        agora = db.agora()
        return [self._linha(c, agora) for c in compromissos.da_empresa(self.con, empresa)]

    @Slot(str)
    def ver(self, visao: str) -> None:
        if visao in _VISOES:
            self._visao = visao
            self.mudou.emit()

    @Slot(int)
    def andar(self, passo: int) -> None:
        """0 volta para hoje."""
        self._base = datas.dia(db.agora()) if passo == 0 else self._base + timedelta(days=passo * (7 if self._visao == "semana" else 1))
        self.mudou.emit()

    # ---- mudar
    tipos = Property("QVariantList", lambda _s: [{"id": k, "nome": v} for k, v in compromissos.TIPOS.items() if k != "retorno"], constant=True)

    @Slot(int)
    @protegido
    def novo(self, empresa: int) -> None:
        e = self.con.execute("SELECT nome FROM empresas WHERE id=?", (empresa,)).fetchone() if empresa else None
        dia = self._base if self._visao == "dia" and self._base > datas.dia(db.agora()) else datas.dia(db.agora()) + timedelta(days=1)
        self.pedir.emit({"id": 0, "empresa": empresa if e else 0, "nome": e["nome"] if e else "", "dia": f"{dia:%d/%m}", "hora": "14h"})

    @Slot(int)
    @protegido
    def mudarHora(self, ident: int) -> None:
        c = compromissos.ler(self.con, ident)
        dia = max(datas.dia(c["inicio"]), datas.dia(db.agora()) + timedelta(days=1))
        self.pedir.emit({"id": ident, "empresa": 0, "nome": c["titulo"], "dia": f"{dia:%d/%m}", "hora": datas.falada(c["inicio"], db.agora()).split(", ")[1]})

    @Slot("QVariantMap", result=bool)
    @protegido
    def guardar(self, d: dict):
        agora, ident = db.agora(), int(d.get("id") or 0)
        inicio = datas.marcada(d, agora)
        if ident:
            self._adiar(ident, inicio)
            return
        compromissos.criar(self.con, str(d.get("tipo", "")), str(d.get("titulo", "")), inicio, agora, empresa_id=int(d.get("empresa") or 0) or None, detalhe=str(d.get("detalhe", "")))
        self._mudou_tudo()
        self.avisar(f"Marcado para {datas.falada(inicio, agora)}.")

    def _adiar(self, ident: int, inicio: str) -> None:
        antes = compromissos.adiar(self.con, ident, inicio, db.agora())
        self._mudou_tudo()
        self.avisar(f"Ficou para {datas.falada(inicio, db.agora())}.", lambda: (compromissos.mover(self.con, ident, antes), self._mudou_tudo()))

    @Slot(int)
    @protegido
    def adiarUmDia(self, ident: int) -> None:
        """Para amanha, na mesma hora; o que ja e de amanha em diante anda um dia."""
        c, hoje = compromissos.ler(self.con, ident), datas.dia(db.agora())
        momento = datas.ler(c["inicio"]).astimezone(datas.BRASILIA)
        self._adiar(ident, datas.no_dia(max(hoje, momento.date()) + timedelta(days=1), momento.hour, momento.minute))

    @Slot(int, str)
    @protegido
    def concluir(self, ident: int, situacao: str) -> None:
        compromissos.concluir(self.con, ident, situacao)
        self._mudou_tudo()
        self.avisar("Feito." if situacao == "feito" else "Cancelado.", lambda: (compromissos.reabrir(self.con, ident), self._mudou_tudo()))

    def _mudou_tudo(self) -> None:
        self.atualizar()
        if self._app:
            self._app.empresas.atualizar()
            self._app.cutucar()

    @Slot(int)
    @protegido
    def abrirNoGoogle(self, ident: int) -> None:
        """Sem login: o Google Agenda abre ja preenchido, e ele salva la."""
        self.abrir_fora(compromissos.link_google(compromissos.ler(self.con, ident)))

    # ---- conta do Google
    @Property("QVariantMap", notify=mudou)
    def google(self) -> dict:
        try:
            c = sincronia.conta()
        except ErroApp as erro:
            return {"situacao": "sem_arquivo", "erro": erro.mensagem}
        situacao = "entrando" if self._login else "ligado" if c.get("renova") else "sem_login" if c.get("id") else "sem_arquivo"
        return {"situacao": situacao, "erro": self.sincronia.erro[1] if situacao == "ligado" else "", "vencido": self.sincronia.erro[0] == "login_vencido"}

    @Slot(QUrl)
    @protegido
    def escolherArquivo(self, url: QUrl) -> None:
        """O arquivo do cliente OAuth fica cifrado; o original continua onde esta."""
        try:
            with arquivo_local(url, ".json").open("rb") as f:
                dados = f.read(10_001)
        except OSError:
            raise ErroApp("arquivo_invalido", "Não consegui ler esse arquivo.") from None
        sincronia.guardar_conta(google.ler_cliente(dados))
        self.mudou.emit()
        self.avisar("Arquivo guardado. Agora entre no Google.")

    @Slot()
    @protegido
    def entrar(self) -> None:
        if self._login:
            return
        c = sincronia.conta()
        if not c.get("id"):
            raise ErroApp("falta_chave", "Escolha antes o arquivo do Google.")
        login = google.Login({k: c[k] for k in ("id", "segredo")}, pedir=self.sincronia.pedir)
        self._login = login
        tarefas.rodar(_com_banco, lambda con: sincronia.conectar(con, login, db.agora(), pedir=self.sincronia.pedir), pronto=lambda _r: self._entrou(), falhou=self._entrou)
        self.mudou.emit()
        try:
            self.abrir_fora(login.endereco)
        except ErroApp:
            login.cancelar()
            raise

    def _entrou(self, codigo: str = "", mensagem: str = "") -> None:
        self._login = None
        if codigo:
            self.falhou.emit(codigo, mensagem)
        else:
            self.sincronia.zerar()
            self.avisar("Google Agenda ligado. Os compromissos vão em até 1 minuto.")
            if self._app:
                self._app.cutucar()
        self.mudou.emit()

    @Slot()
    def cancelarLogin(self) -> None:
        if self._login:
            self._login.cancelar()

    @Slot()
    def tentarDeNovo(self) -> None:
        self.sincronia.zerar()
        self.sincronia.abriu = False
        self.mudou.emit()
        if self._app:
            self._app.cutucar()

    @Slot()
    def sair(self) -> None:
        def fim(recado, codigo="", mensagem=""):
            self._saindo = False
            self.mudou.emit()
            if codigo:
                self.falhou.emit(codigo, mensagem)
            else:
                self.avisar(recado)

        def ja():
            self._saindo = True
            self.mudou.emit()
            tarefas.rodar(_com_banco, lambda con: sincronia.sair(con, db.agora(), pedir=self.sincronia.pedir), pronto=lambda _r: fim("Google Agenda desligado."), falhou=lambda c, m: fim("", c, m))
        self.confirmar("Sair do Google Agenda", "O que já foi enviado continua lá. Os compromissos seguem aqui no app.", "Sair do Google", ja)
