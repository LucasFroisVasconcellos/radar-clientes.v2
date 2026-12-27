"""Ponte da tela Ajustes. Conta quais chaves existem, nunca o valor delas."""
import json
import re
from contextlib import closing
from decimal import Decimal

from PySide6.QtCore import Property, QObject, QUrl, Signal, Slot

from radar2 import chaves, tarefas
from radar2.config import pasta_dados, recurso
from radar2.dados import ajustes, db
from radar2.empresas import funil, importar, marcados
from radar2.erros import ErroApp
from radar2.telas.modelo_lista import ListaViva
from radar2.telas.ponte import arquivo_local

_TETO = re.compile(r"\d{1,3}([.,]\d{1,2})?")


def _teto_em_micros(texto: str) -> int:
    texto = texto.strip()
    if not _TETO.fullmatch(texto) or (valor := Decimal(texto.replace(",", "."))) > 100:
        raise ErroApp("ajuste_invalido", "Teto de gasto: digite um valor de 0,00 a 100,00.")
    return int(valor * 1_000_000)


def _importar(arquivo) -> dict:
    con = db.abrir(pasta_dados() / "dados.db")
    try:
        return importar.do_radar_antigo(con, arquivo, db.agora(), marcados.segredo(con))
    finally:
        con.close()


class PonteAjustes(QObject):
    mudou = Signal()
    aviso = Signal(str)
    falhou = Signal(str, str)

    def __init__(self, pai=None):
        super().__init__(pai)
        self._testando, self._resultados, self._trazendo = set(), {}, False
        self._modelo = ListaViva(lambda: self.bloqueadas, self.mudou, self)

    ocupado = Property(bool, lambda s: bool(s._testando) or s._trazendo, notify=mudou)

    def _abrir(self):
        return closing(db.abrir(pasta_dados() / "dados.db"))

    def _prontos(self) -> tuple[set, str]:
        try:
            return chaves.situacao(), ""
        except ErroApp as erro:
            return set(), erro.mensagem

    @Property("QVariantList", notify=mudou)
    def servicos(self) -> list[dict]:
        prontos, _ = self._prontos()
        return [{"id": ident, **dados, "pronto": ident in prontos, "testando": ident in self._testando, "resultado": self._resultados.get(ident, "")}
                for ident, dados in chaves.SERVICOS.items()]

    @Property(str, notify=mudou)
    def problema(self) -> str:
        return self._prontos()[1]

    @Property("QVariantList", constant=True)
    def tiposPix(self) -> list[dict]:
        return [{"id": k, "nome": v} for k, v in chaves.TIPOS_PIX.items()]

    @Property("QVariantMap", notify=mudou)
    def valores(self) -> dict:
        if not (pasta_dados() / "dados.db").exists():
            valores = dict(ajustes.PADROES)
        else:
            with self._abrir() as con:
                valores = ajustes.todos(con)
        teto = Decimal(valores.pop("teto_microdolar")) / 1_000_000
        return {**valores, "teto": f"{teto:.2f}".replace(".", ",")}

    @Property("QVariantList", constant=True)
    def licencas(self) -> list[dict]:
        return json.loads(recurso("telas", "licencas.json").read_text(encoding="utf-8"))

    @Property(str, constant=True)
    def pasta(self) -> str:
        return str(pasta_dados())

    @Slot(str, "QVariantMap", result=bool)
    def guardar(self, servico: str, campos: dict) -> bool:
        try:
            chaves.guardar(servico, campos)
        except ErroApp as erro:
            self.falhou.emit(erro.codigo, erro.mensagem)
            return False
        self._resultados.pop(servico, None)
        self.mudou.emit()
        self.aviso.emit(f"{chaves.SERVICOS[servico]['nome']}: guardado neste computador.")
        return True

    @Slot(str)
    def testar(self, servico: str) -> None:
        if servico not in chaves.SERVICOS or servico in self._testando:
            return
        self._testando.add(servico)
        self._resultados.pop(servico, None)
        self.mudou.emit()

        def fim(texto):
            self._testando.discard(servico)
            self._resultados[servico] = texto
            self.mudou.emit()
        tarefas.rodar(chaves.testar, servico, pronto=fim, falhou=lambda _codigo, mensagem: fim(mensagem))

    @Slot(str)
    def apagar(self, servico: str) -> None:
        if servico not in chaves.SERVICOS:
            return
        nome = chaves.SERVICOS[servico]["nome"]

        def feito():
            try:
                chaves.apagar(servico)
            except ErroApp as erro:
                self.falhou.emit(erro.codigo, erro.mensagem)
                return
            self._resultados.pop(servico, None)
            self.mudou.emit()
            self.aviso.emit(f"{nome}: chave apagada deste computador.")
        confirmar = getattr(self.parent(), "confirmar", None)
        if confirmar is None:
            feito()
        else:
            confirmar(f"Apagar a chave: {nome}", "Ela sai deste computador. No site do serviço ela continua valendo. Para usar de novo, é só digitar outra vez.", "Apagar chave", feito)

    @Slot(str, "QVariant")
    def ajustar(self, chave: str, valor) -> None:
        try:
            if chave == "teto":
                chave, valor = "teto_microdolar", _teto_em_micros(str(valor))
            elif isinstance(valor, str):
                valor = valor.strip()
            with self._abrir() as con:
                if ajustes.ler(con, chave) == valor:
                    return
                ajustes.gravar(con, chave, valor, db.agora())
        except ErroApp as erro:
            self.falhou.emit(erro.codigo, erro.mensagem)
        else:
            self.aviso.emit("Ajuste guardado.")
        self.mudou.emit()

    # ---- dados: Radar antigo e quem pediu para nao ser contatado
    modeloBloqueadas = Property(QObject, lambda s: s._modelo.ler(), constant=True)

    @property
    def bloqueadas(self) -> list[dict]:
        if not (pasta_dados() / "dados.db").exists():
            return []
        with self._abrir() as con:
            return [dict(r) for r in con.execute("SELECT id, nome, cidade FROM empresas WHERE etapa='nao_contatar' AND excluido_em IS NULL ORDER BY nome")]

    @Slot(QUrl)
    def importarAntigo(self, url: QUrl) -> None:
        try:
            arquivo = arquivo_local(url, ".db")
        except ErroApp as erro:
            self.falhou.emit(erro.codigo, erro.mensagem)
            return

        if self._trazendo:
            return

        def fim(r):
            self._trazendo = False
            self._mexeu()
            self.aviso.emit(f"Trouxe {r['abordados']} já abordados e {r['nao_contatar']} que não querem contato.")

        def errado(codigo, mensagem):
            self._trazendo = False
            self.mudou.emit()
            self.falhou.emit(codigo, mensagem)
        self._trazendo = True
        self.mudou.emit()
        tarefas.rodar(_importar, arquivo, pronto=fim, falhou=errado)

    @Slot(int)
    def voltarAContatar(self, ident: int) -> None:
        def feito():
            try:
                with self._abrir() as con:
                    funil.voltar_a_contatar(con, ident, db.agora(), marcados.segredo(con))
            except ErroApp as erro:
                self.falhou.emit(erro.codigo, erro.mensagem)
                return
            self._mexeu()
            self.aviso.emit("Ela voltou para a Base.")
        confirmar = getattr(self.parent(), "confirmar", None)
        if confirmar is None:
            feito()
        else:
            confirmar("Voltar a contatar", "Só faça isto se a pessoa pediu. Ela volta para a Base e aparece de novo nas buscas.", "Pode contatar", feito)

    def _mexeu(self) -> None:
        self.mudou.emit()
        empresas = getattr(self.parent(), "empresas", None)
        if empresas is not None:
            empresas.atualizar()
