"""Ponte dos roteiros e das objecoes: na ficha, com os dados da empresa; em Modelos, o texto de todas."""
from PySide6.QtCore import Property, Signal, Slot

from radar2 import chaves, tarefas
from radar2.dados import ajustes, db
from radar2.empresas import repositorio
from radar2.erros import ErroApp
from radar2.sites import projetos
from radar2.telas.ponte import Ponte, protegido
from radar2.vendas import objecoes, precos, roteiros

_ORIGENS = {"pronto": "Texto pronto", "ia": "Ajustado pela IA", "usuario": "Escrito por você"}


class PonteConversa(Ponte):
    mudou = Signal()

    def __init__(self, pai=None):
        super().__init__(pai)
        self._ocupado = False

    def trabalhando(self) -> bool:
        return self._ocupado

    tipos = Property("QVariantList", lambda _s: [{"id": k, "nome": v} for k, v in roteiros.TIPOS.items()], constant=True)

    def _preco(self, empresa: int) -> int:
        site = projetos.da_empresa(self.con, empresa)
        return precos.tabela(self.con)[projetos.ficha(self.con, site)["modelo"] if site else "completo"]["preco"]

    # ---- roteiros
    @Slot(int, str, result="QVariantMap")
    def roteiro(self, empresa: int, tipo: str) -> dict:
        """empresa 0: o molde que vale para todas."""
        try:
            if not empresa:
                texto, dele = roteiros.molde(self.con, tipo, "")
                return {"texto": texto, "origem": "usuario" if dele else "pronto", "nomeOrigem": _ORIGENS["usuario" if dele else "pronto"]}
            r = roteiros.ler(self.con, empresa, tipo, self._preco(empresa))
        except ErroApp:
            return {"texto": "", "origem": "pronto", "nomeOrigem": ""}
        return {**r, "nomeOrigem": _ORIGENS[r["origem"]]}

    @Slot(int, str, str, result=bool)
    @protegido
    def guardarRoteiro(self, empresa: int, tipo: str, texto: str):
        roteiros.gravar(self.con, empresa or None, tipo, texto, db.agora())
        self.mudou.emit()
        self.avisar("Roteiro guardado.")

    @Slot(int, str)
    def voltarAoPronto(self, empresa: int, tipo: str) -> None:
        def ja():
            roteiros.apagar(self.con, empresa or None, tipo)
            self.mudou.emit()
        self.confirmar("Voltar ao texto pronto", "O que você escreveu neste roteiro some.", "Voltar ao pronto", ja)

    @Slot(int, str, bool)
    @protegido
    def ajustarComIA(self, empresa: int, tipo: str, mexido: bool = False) -> None:
        """A IA ve o molde, o ramo e a situacao; nunca nome, telefone ou preco. O app preenche o resto."""
        if self._ocupado:
            raise ErroApp("ja_rodando")
        e = repositorio.ficha(self.con, empresa)
        opc = {"ramo": e["ramo"] or "", "situacao": e["situacao_site"], "modelo": ajustes.ler(self.con, "gemini_texto"), "chave": chaves.segredo("gemini")}
        molde, preco = roteiros.molde(self.con, tipo, e["ramo"] or "")[0], self._preco(empresa)

        def fim(novo=None, codigo="", mensagem=""):
            self._ocupado = False
            if codigo:
                self.falhou.emit(codigo, mensagem)
            else:
                try:
                    roteiros.gravar(self.con, empresa, tipo, roteiros.preencher(novo, e, preco), db.agora(), origem="ia")
                    self.avisar("Roteiro ajustado. Leia antes de usar.")
                except ErroApp as erro:
                    self.falhou.emit(erro.codigo, erro.mensagem)
            self.mudou.emit()

        def ja():
            self._ocupado = True
            self.mudou.emit()
            tarefas.rodar(lambda: roteiros.ajustar(molde, tipo, **opc), pronto=fim, falhou=lambda c, m: fim(None, c, m))
        if mexido or roteiros.ler(self.con, empresa, tipo, preco)["origem"] == "usuario":
            self.confirmar("Trocar o que você escreveu?", "A IA vai escrever por cima do seu texto deste roteiro.", "Trocar pelo da IA", ja)
        else:
            ja()

    # ---- objecoes
    @Slot(int, result="QVariantList")
    def objecoes(self, empresa: int) -> list[dict]:
        lista = [{**o, "id": o["id"] or 0, "chave": o["chave"] or ""} for o in objecoes.listar(self.con)]
        if not empresa:
            return lista
        fato = objecoes.fato(self.con, empresa, db.agora())
        return [objecoes.preencher(o, fato) for o in lista]

    @Slot("QVariantMap", result=bool)
    @protegido
    def guardarObjecao(self, d: dict):
        limpa = {k: str(d.get(k, "")) for k in ("titulo", "entender", "responder", "provar", "perguntar")}
        if d.get("chave"):
            limpa["chave"] = str(d["chave"])
        elif d.get("id"):
            limpa["id"] = int(d["id"])
        objecoes.gravar(self.con, limpa)
        self.mudou.emit()
        self.avisar("Objeção guardada.")

    @Slot("QVariantMap")
    def apagarObjecao(self, d: dict) -> None:
        pronta = bool(d.get("chave"))

        def ja():
            objecoes.apagar(self.con, chave=str(d["chave"])) if pronta else objecoes.apagar(self.con, ident=int(d["id"]))
            self.mudou.emit()
        self.confirmar("Voltar ao texto pronto" if pronta else "Apagar a objeção", "O que você escreveu nela some.", "Voltar ao pronto" if pronta else "Apagar", ja)
