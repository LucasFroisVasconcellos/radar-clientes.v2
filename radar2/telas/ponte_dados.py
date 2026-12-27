"""Ponte dos dados: copia e volta, lixeira, apagar de vez, exportar o que se sabe de uma empresa e a pergunta dos 6 meses."""
import json
from contextlib import closing
from pathlib import Path

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot

from radar2 import tarefas
from radar2.config import pasta_dados
from radar2.dados import ajustes, copia, db, trabalhos
from radar2.empresas import exclusao
from radar2.erros import ErroApp
from radar2.telas.modelo_lista import ListaViva
from radar2.telas.ponte import Ponte, arquivo_local, protegido

_COPIAS_ANTIGAS = f"As {copia.GUARDAR} cópias mais novas ainda guardam os dados, até serem trocadas."


def _fora(funcao, *args):
    """Roda fora da tela, com a propria conexao."""
    with closing(db.abrir(pasta_dados() / "dados.db")) as con:
        return funcao(con, *args)


def _apagar_varias(con, ids, agora, deixar_no_google):
    """Uma que falha nao segura as outras. Devolve quantas foram e o primeiro aviso."""
    feitas, aviso = 0, None
    for i in ids:
        try:
            if con.execute("SELECT 1 FROM empresas WHERE id=? AND excluido_em IS NULL", (i,)).fetchone():
                exclusao.excluir(con, i, agora)
            exclusao.apagar_de_vez(con, i, agora, deixar_no_google=deixar_no_google)
            feitas += 1
        except ErroApp as erro:
            feitas += erro.codigo == "limpeza_depois"
            aviso = aviso or erro.mensagem
    return feitas, aviso


class PonteDados(Ponte):
    mudou = Signal()
    apagou = Signal()

    def __init__(self, pai=None):
        super().__init__(pai)
        self.diaria, self._ocupado, self._copiando = copia.Diaria(), "", None
        self._modelo = ListaViva(lambda: self.lixeira, self.mudou, self)

    def trabalhando(self) -> bool:
        return bool(self._ocupado)

    andamento = Property(str, lambda s: s._ocupado, notify=mudou)
    podeParar = Property(bool, lambda s: s._copiando is not None, notify=mudou)
    modeloLixeira = Property(QObject, lambda s: s._modelo.ler(), constant=True)

    @Property(str, notify=mudou)
    def copiaParada(self) -> str:
        return "A última cópia parou no meio." if not self._ocupado and trabalhos.parado(self.con, "copia") else ""

    @Property("QVariantMap", notify=mudou)
    def copia(self) -> dict:
        pasta = ajustes.ler(self.con, "pasta_copia")
        feitas = copia.existentes(pasta)
        ultima = ""
        if feitas:
            dia = feitas[0].name[12:22]
            ultima = f"Última cópia: {dia[8:]}/{dia[5:7]}/{dia[:4]}. " + (f"{len(feitas)} guardadas." if len(feitas) > 1 else "1 guardada.")
        vazio = self.con.execute("SELECT 1 FROM empresas LIMIT 1").fetchone() is None
        aviso = self.diaria.erro or ("" if pasta or vazio else "Seus dados ainda não têm cópia. Escolha uma pasta em Ajustes, Dados.")
        return {"pasta": pasta, "ultima": ultima or "Nenhuma cópia ainda.", "aviso": aviso, "volta": copia.volta_pendente()}

    primeirasParadas = Property("QVariantList", lambda s: s.paradas[:20], notify=mudou)
    totalParadas = Property(int, lambda s: len(s.paradas), notify=mudou)

    @property
    def lixeira(self) -> list[dict]:
        return exclusao.lixeira(self.con, db.agora())

    @property
    def paradas(self) -> list[dict]:
        return exclusao.paradas(self.con, db.agora())

    @Slot()
    def manterParadas(self) -> None:
        self.manter([p["id"] for p in self.paradas])

    @Slot()
    def apagarParadas(self) -> None:
        self.apagar([p["id"] for p in self.paradas])

    def _trabalhar(self, nome: str, funcao, *args, pronto) -> None:
        if self._ocupado:
            raise ErroApp("ocupado", "Espere terminar o que está em andamento.")
        self._ocupado = nome

        def fim(depois, *r):
            self._ocupado = ""
            depois(*r)
            self.mudou.emit()
        self.mudou.emit()
        tarefas.rodar(funcao, *args, pronto=lambda r: fim(pronto, r), falhou=lambda c, m: fim(self.falhou.emit, c, m))

    def _mudou_empresas(self) -> None:
        self.apagou.emit()
        self.mudou.emit()

    # ---- copia
    @Slot(QUrl)
    @protegido
    def escolherPasta(self, url) -> None:
        url = QUrl(url)
        if not url.isLocalFile():
            raise ErroApp("ajuste_invalido", "Escolha uma pasta deste computador.")
        ajustes.gravar(self.con, "pasta_copia", copia.conferir_pasta(Path(url.toLocalFile())), db.agora())
        self.copiar()

    @Slot()
    @protegido
    def copiar(self) -> None:
        if self._ocupado:
            raise ErroApp("ocupado", "Espere terminar o que está em andamento.")
        pasta, agora = ajustes.ler(self.con, "pasta_copia"), db.agora()

        def passou(p):
            self._ocupado = f"Fazendo a cópia, {p['feitos']} de {p['total']} arquivos"
            self.mudou.emit()

        def fim(recado="", codigo="", mensagem=""):
            self._ocupado, self._copiando = "", None
            self.mudou.emit()
            if codigo:
                self.falhou.emit(codigo, mensagem)
            else:
                self.avisar(recado)

        def pronto(_r):
            self.diaria.erro = ""
            fim("Cópia feita.")
        self._ocupado = "Fazendo a cópia"
        self._copiando = tarefas.rodar_longo("copia", lambda controle: str(copia.gravar(controle.con, pasta, agora, controle.passo)), progresso=passou, pronto=pronto, falhou=lambda c, m: fim("", c, m), parou=lambda _p: fim("Parei. A cópia de antes continua lá."))
        self.mudou.emit()

    @Slot()
    def parar(self) -> None:
        if self._copiando is not None:
            self._copiando.parar()

    @Slot(QUrl)
    @protegido
    def voltarCopia(self, url) -> None:
        arquivo = arquivo_local(url, ".zip")
        self._trabalhar("Conferindo a cópia...", copia.preparar_volta, arquivo, db.agora(), pronto=lambda dia: self.avisar(f"A cópia de {dia} está pronta. Feche e abra o app para trocar."))

    @Slot()
    @protegido
    def desistirDaVolta(self) -> None:
        copia.cancelar_volta()
        self.mudou.emit()

    # ---- excluir, voltar, apagar de vez
    @Slot(int)
    @protegido
    def excluir(self, ident: int) -> None:
        nome = exclusao.dados_da_empresa(self.con, ident)["empresa"]["nome"]
        cancelados = exclusao.excluir(self.con, ident, db.agora())

        def desfazer():
            exclusao.voltar(self.con, ident, db.agora(), cancelados)
            self._mudou_empresas()
        self._mudou_empresas()
        if self._app:
            self._app.cutucar()
        self.avisar(f"{nome} foi para a lixeira. Some de vez em 30 dias.", desfazer)

    @Slot(int)
    @protegido
    def voltar(self, ident: int) -> None:
        exclusao.voltar(self.con, ident, db.agora())
        self._mudou_empresas()
        self.avisar("A empresa voltou para a lista.")

    @Slot("QVariantList")
    @protegido
    def apagar(self, ids) -> None:
        ids = [int(i) for i in ids]
        if not ids:
            return
        um = self.con.execute("SELECT nome FROM empresas WHERE id=?", (ids[0],)).fetchone()
        if um is None:
            raise ErroApp("nao_achei", "Essa empresa não está mais aqui.")
        titulo = f"Apagar {um['nome']} de vez?" if len(ids) == 1 else f"Apagar {len(ids)} empresas de vez?"

        def pronto(r):
            feitas, aviso = r
            self._mudou_empresas()
            self.avisar(aviso or ("Apagada de vez." if feitas == 1 else f"{feitas} apagadas de vez."))

        @protegido
        def ir(eu):
            eu._trabalhar("Apagando...", _fora, _apagar_varias, ids, db.agora(), presos > 0, pronto=pronto)
        presos = exclusao.presos_no_google(self.con, ids)
        google = f"Atenção: {presos} compromisso{'s' if presos > 1 else ''} continua{'m' if presos > 1 else ''} na sua Agenda Google, porque você saiu da conta. Para apagar lá também, desista, entre de novo em Ajustes e apague depois. " if presos else ""
        self.confirmar(titulo, google + "Somem a ficha, as notas, os sites, as propostas e a amostra no ar. Cobrança paga fica nas suas contas. Não dá para desfazer. " + _COPIAS_ANTIGAS, "Apagar de vez", lambda: ir(self))

    @Slot("QVariantList")
    @protegido
    def manter(self, ids) -> None:
        exclusao.manter(self.con, [int(i) for i in ids], db.agora())
        self.mudou.emit()

    # ---- pedido do titular
    @Slot(int, QUrl)
    @protegido
    def exportar(self, ident: int, url) -> None:
        arquivo = arquivo_local(url, (".json", ".txt"))
        dados = exclusao.dados_da_empresa(self.con, ident)
        texto = json.dumps(dados, ensure_ascii=False, indent=2) if arquivo.suffix.lower() == ".json" else exclusao.em_texto(dados)
        try:
            arquivo.write_text(texto, encoding="utf-8")
        except OSError:
            raise ErroApp("arquivo_preso", "Não consegui gravar esse arquivo. Escolha outro lugar.") from None
        self.avisar("Dados da empresa guardados no arquivo.")
