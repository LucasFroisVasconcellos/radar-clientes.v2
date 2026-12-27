"""Ponte do painel de busca: previsao, saldo, buscar, parar e continuar."""
from PySide6.QtCore import Property, Signal, Slot

from radar2 import chaves, tarefas
from radar2.busca import cidades, serper, servico
from radar2.config import pasta_dados
from radar2.dados import ajustes, datas, db
from radar2.empresas import analise, marcados
from radar2.erros import ErroApp
from radar2.telas.ponte import Ponte, protegido


def _saldo() -> int:
    valor = serper.saldo(chaves.segredo("serper"))
    con = db.abrir(pasta_dados() / "dados.db")
    try:
        ajustes.gravar(con, "serper_saldo", valor, db.agora())
    finally:
        con.close()
    return valor


def _cidades() -> int:
    con = db.abrir(pasta_dados() / "dados.db")
    try:
        return cidades.garantir(con)
    finally:
        con.close()


def _numero(n: int) -> str:
    return f"{n:,}".replace(",", ".")


class PonteBuscar(Ponte):
    mudou = Signal()
    cidadesMudou = Signal()
    comecou = Signal()

    def __init__(self, pai=None):
        super().__init__(pai)
        self._vivo, self._andamento, self._previsao, self._pedido, self._texto, self._baixando = None, None, {}, None, "", False

    def trabalhando(self) -> bool:
        return self._vivo is not None

    @Property("QVariantList", constant=True)
    def ufs(self) -> list[dict]:
        return [{"id": u, "nome": u} for u in cidades.UFS]

    progresso = Property(str, lambda s: s._texto, notify=mudou)
    previsao = Property("QVariantMap", lambda s: s._previsao, notify=mudou)

    @Property(bool, notify=mudou)
    def temChave(self) -> bool:
        try:
            return "serper" in chaves.situacao()
        except ErroApp:
            return False

    @Property("QVariantMap", notify=mudou)
    def ultimo(self) -> dict:
        r = self.con.execute("SELECT uf, cidade, bairro, ramo, quantidade FROM buscas ORDER BY id DESC LIMIT 1").fetchone()
        return dict(r) if r else {"uf": "SP", "cidade": "", "bairro": "", "ramo": "", "quantidade": 40}

    @Property(str, notify=mudou)
    def parada(self) -> str:
        """Texto da busca que parou no meio, ou vazio."""
        p = servico.continuavel(self.con) if self._vivo is None else None
        if p:
            return f"{p['pedido'].ramo} em {p['pedido'].cidade} parou na página {p['feitas']} de {p['paginas']}."
        faltam = len(analise.continuavel(self.con)) if self._vivo is None else 0
        return "" if not faltam else "Falta conferir 1 site." if faltam == 1 else f"Falta conferir {faltam} sites."

    @Slot()
    def abrir(self) -> None:
        """Ao abrir o painel: cidades do IBGE e saldo, os dois de graca e fora da tela."""
        self._previsao = {}
        self.mudou.emit()
        self.listaDeCidades()
        recente = self.con.execute("SELECT 1 FROM buscas WHERE criado_em>? LIMIT 1", (datas.mais_dias(db.agora(), -1),)).fetchone()
        if self.temChave and (not recente or ajustes.ler(self.con, "serper_saldo") < 0):       # o Serper demora a atualizar o saldo
            tarefas.rodar(_saldo, pronto=lambda _n: self._reprever(), falhou=lambda _c, m: self.avisar(m))

    @Slot()
    def listaDeCidades(self) -> None:
        if not self._baixando and not self.con.execute("SELECT 1 FROM municipios LIMIT 1").fetchone():
            self._baixando = True

            def fim(*_):
                self._baixando = False
                self.cidadesMudou.emit()
            tarefas.rodar(_cidades, pronto=fim, falhou=fim)       # sem a lista, ele digita a cidade

    @Slot(str, str, result="QVariantList")
    def sugerir(self, uf: str, texto: str) -> list[dict]:
        return [{"id": c["codigo_ibge"], "nome": c["nome"]} for c in cidades.sugerir(self.con, uf, texto[:80])]

    @Slot(str, result=str)
    def nomeDoLink(self, link: str) -> str:
        try:
            return servico.nome_do_link(link[:2000])
        except ErroApp as erro:
            self.falhou.emit(erro.codigo, erro.mensagem)
            return ""

    @Slot("QVariantMap")
    def prever(self, dados: dict) -> None:
        """Conta o gasto antes de qualquer pedido (BUS1)."""
        quantidade = dados.get("quantidade")
        try:
            self._pedido = servico.conferir(servico.Pedido(*(str(dados.get(c, "")) for c in ("uf", "cidade", "bairro", "ramo")), int(quantidade) if quantidade else 0))
        except ErroApp as erro:
            self._pedido, self._previsao = None, {"texto": erro.mensagem, "da": False, "repetida": False, "botao": ""}
            self.mudou.emit()
            return
        self._reprever()

    def _reprever(self) -> None:
        if self._pedido is None:
            self.mudou.emit()
            return
        p = servico.prever(self.con, self._pedido, db.agora())
        saldo = "Ainda não sei o seu saldo." if p["saldo"] is None else f"Você tem {_numero(p['saldo'])}."
        if p["repetida"]:
            quando = self.con.execute("SELECT criado_em FROM buscas WHERE id=?", (p["repetida"],)).fetchone()[0]
            texto = f"Você já fez esta busca ({datas.falada(quando, db.agora())}). Ver o resultado guardado não gasta nada."
        elif p["da"]:
            texto = f"Vai gastar até {_numero(p['creditos'])} buscas do Serper. {saldo}"
        else:
            texto = f"Esta busca pede {_numero(p['creditos'])} e o saldo não dá. {saldo} Peça menos empresas."
        self._previsao = {"texto": texto, "da": p["da"], "repetida": bool(p["repetida"]), "botao": "Ver resultado guardado" if p["repetida"] else f"Buscar e gastar até {_numero(p['creditos'])}"}
        self.mudou.emit()

    @Slot(bool, result=bool)
    @protegido
    def buscar(self, forcar: bool):
        if self._pedido is None:
            raise ErroApp("pedido_invalido", "Preencha a cidade e o ramo.")
        p = servico.prever(self.con, self._pedido, db.agora())
        if p["repetida"] and not forcar:
            self._mostrar(p["repetida"], self._pedido)
            return
        self._comecar(self._pedido, forcar, None)

    @Slot(result=bool)
    @protegido
    def continuar(self):
        p = servico.continuavel(self.con)
        if p is None and self._vivo is None and (ids := analise.continuavel(self.con)):
            self._conferir_sites(ids)
            self.mudou.emit()
            return
        if p is None:
            raise ErroApp("nada_parado", "Não há busca parada.")
        self._comecar(p["pedido"], True, {k: p[k] for k in ("busca", "feitas", "ponto")})

    def _comecar(self, pedido, forcar, retomar):
        if self._vivo is not None:
            raise ErroApp("ja_rodando")
        chave, segredo = chaves.segredo("serper"), marcados.segredo(self.con)

        def funcao(controle):
            return servico.executar(controle, controle.con, pedido, chave=chave, segredo=segredo, forcar=forcar, retomar=retomar)
        self._texto = f"Buscando {pedido.ramo} em {pedido.cidade}"
        self._andamento = pedido
        self._vivo = tarefas.rodar_longo("busca", funcao, progresso=self._passou, pronto=lambda busca: self._acabou(busca), falhou=lambda _c, m: self._acabou(None, m), parou=lambda p: self._acabou(p.get("busca"), "Busca parada. O que já veio está guardado."))
        self.comecou.emit()
        self.mudou.emit()

    def _mostrar(self, busca, pedido):
        if self._app:
            self._app.empresas.mostrar_busca(busca, f"{pedido.ramo} em {pedido.cidade}")

    def _passou(self, p):
        self._texto = f"Página {p['feitas']} de {p['paginas']}" if "paginas" in p else f"Conferindo sites, {p['feitos']} de {p['total']}"
        if "busca" in p:
            self._mostrar(p["busca"], self._andamento)
        elif self._app:
            self._app.empresas.atualizar()
        self.mudou.emit()

    def _conferir_sites(self, ids):
        self._texto = f"Conferindo sites, 0 de {len(ids)}"
        self._vivo = tarefas.rodar_longo("analise", lambda controle: analise.varias(controle, controle.con, ids), progresso=self._passou, pronto=lambda _n: self._acabou(None), falhou=lambda _c, m: self._acabou(None, m), parou=lambda _p: self._acabou(None, "Parei de conferir os sites."))

    def _acabou(self, busca, mensagem=""):
        self._vivo, self._texto = None, ""
        if busca:
            self._mostrar(busca, self._andamento)
            n = self.con.execute("SELECT count(*) FROM busca_resultados WHERE busca_id=?", (busca,)).fetchone()[0]
            mensagem = mensagem or ("Nenhuma empresa encontrada. Tente outro ramo ou cidade." if not n else "1 empresa encontrada." if n == 1 else f"{n} empresas encontradas.")
            ids = [r[0] for r in self.con.execute("SELECT e.id FROM busca_resultados r JOIN empresas e ON e.id=r.empresa_id WHERE r.busca_id=? AND e.site IS NOT NULL AND e.situacao_site='desconhecida' AND e.excluido_em IS NULL "
                                                  "AND NOT EXISTS (SELECT 1 FROM analises_site a WHERE a.empresa_id=e.id)", (busca,))]
            if ids:
                self._conferir_sites(ids)
        if self._app:
            self._app.empresas.atualizar()
        self.mudou.emit()
        if mensagem:
            self.avisar(mensagem)

    @Slot()
    def parar(self) -> None:
        if self._vivo is not None:
            self._texto = "Parando"
            self._vivo.parar()
            self.mudou.emit()
