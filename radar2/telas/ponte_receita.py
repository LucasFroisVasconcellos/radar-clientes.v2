"""Ponte da Receita: baixar a base, negocios recentes, e o dono na ficha."""
import json
from contextlib import closing

from PySide6.QtCore import Property, QObject, Signal, Slot

from radar2 import chaves, tarefas
from radar2.busca import cidades, servico
from radar2.config import pasta_dados
from radar2.dados import ajustes, datas, db
from radar2.dados.textos import normal
from radar2.empresas import dono, marcados
from radar2.erros import ErroApp
from radar2.receita import baixar, importar, recentes
from radar2.telas.modelo_lista import ListaViva
from radar2.telas.ponte import Ponte, protegido

_PARTES = {"Municipios": "a lista de cidades", "Cnaes": "a lista de ramos", "Estabelecimentos": "as empresas", "Empresas": "os nomes", "Simples": "quem é MEI", "Socios": "os sócios"}


def _gb(n: int) -> str:
    return f"{n / 1_000_000_000:.1f}".replace(".", ",")


def _parte(arquivo: str) -> str:
    nome = arquivo.removesuffix(".zip")
    tipo = nome.rstrip("0123456789")
    return _PARTES[tipo] + (f", parte {int(nome[len(tipo):]) + 1} de 10" if tipo != nome else "")


def _na_base(funcao, *args):
    """Fora da tela, com as duas conexoes abertas. Sem base, a da Receita vai como None."""
    with closing(db.abrir(pasta_dados() / "dados.db")) as con:
        if not importar.arquivo().exists():
            return funcao(con, None, *args)
        with closing(importar.abrir()) as con_r:
            return funcao(con, con_r if importar.base(con_r) else None, *args)


def _listar(_con, con_r, filtro, hoje):
    if con_r is None:
        return {"total": 0, "linhas": [], "ja": set()}
    r = recentes.listar(con_r, *filtro["cidade"].split("|", 1), dias=filtro["dias"], ramo=filtro["ramo"], com_telefone=filtro["telefone"], hoje=hoje)
    return {**r, "ja": recentes.guardadas(_con, r["linhas"])}


class PonteReceita(Ponte):
    mudou = Signal()
    donoMudou = Signal()
    escolherDono = Signal(int, "QVariantList", str)

    def __init__(self, pai=None):
        super().__init__(pai)
        self._vivo, self._texto, self._fracao, self._perguntas, self._previsao, self._achado = None, "", 0.0, [], {}, None
        self._filtro = {"cidade": "", "dias": 90, "ramo": "", "telefone": True}
        self._linhas, self._total, self._pedido, self._procurando, self._base, self._parada = [], 0, 0, False, {}, ""
        self._lido, self._modelo = False, ListaViva(lambda: self._linhas, self.mudou, self)

    def trabalhando(self) -> bool:
        return self._vivo is not None

    # ---- o que ha guardado
    def _reler(self) -> None:
        self._lido, self._base, self._parada = True, {}, ""
        if not importar.arquivo().exists():
            return
        with closing(importar.abrir()) as r:
            b, p = importar.base(r), importar.pedido(r)
            visto = r.execute("SELECT mes FROM conferencia").fetchone()
        if b:
            novo = visto["mes"] if visto and visto["mes"] > b["mes"] else ""
            self._base = {"ate": f"Dados até {recentes.ate(b['mes'])}", "cidades": [{"id": f"{c['uf']}|{c['nome']}", "nome": f"{c['nome']}, {c['uf']}"} for c in b["cidades"]], "dono": bool(b["dono"]),
                          "novo": f"Saiu a base de {recentes.ate(novo)}." if novo else "", "puladas": b["rejeitadas"]}
            if self._filtro["cidade"] not in [c["id"] for c in self._base["cidades"]]:
                self._filtro["cidade"] = self._base["cidades"][0]["id"]
        if p and self._vivo is None:
            self._parada = f"A base de {recentes.ate(p['mes'])} parou no meio. O que já baixou está guardado."

    def _guardado(self, nome):
        if not self._lido:
            self._reler()
        return getattr(self, nome)

    base = Property("QVariantMap", lambda s: s._guardado("_base"), notify=mudou)
    parada = Property(str, lambda s: s._guardado("_parada"), notify=mudou)
    progresso = Property(str, lambda s: s._texto, notify=mudou)
    fracao = Property(float, lambda s: s._fracao, notify=mudou)
    perguntas = Property("QVariantList", lambda s: s._perguntas, notify=mudou)
    previsao = Property("QVariantMap", lambda s: s._previsao, notify=mudou)
    modeloNovos = Property(QObject, lambda s: s._modelo.ler(), constant=True)
    filtro = Property("QVariantMap", lambda s: dict(s._filtro), notify=mudou)
    procurando = Property(bool, lambda s: s._procurando, notify=donoMudou)

    @property
    def linhas(self) -> list[dict]:
        return self._linhas

    @Property(str, notify=mudou)
    def total(self) -> str:
        n = f"{self._total:,}".replace(",", ".")
        if not self._total:
            return "Nenhuma empresa com esses filtros. A base é mensal: tente um período maior."
        return "1 empresa" if self._total == 1 else f"{n} empresas" + (f". Mostrando as {recentes.LIMITE} mais novas" if self._total > recentes.LIMITE else "")

    @Property(str, notify=mudou)
    def custo(self) -> str:
        n = ajustes.ler(self.con, "serper_custo_pagina")
        return "1 busca" if n == 1 else f"{n} buscas"

    # ---- a lista
    @Slot()
    def atualizar(self) -> None:
        self._reler()
        self.mudou.emit()
        if self._base:
            self._pedir_lista()

    @Slot(str, "QVariant")
    def filtrar(self, campo: str, valor) -> None:
        if isinstance(valor, float):
            valor = int(valor)
        if campo not in self._filtro or type(valor) is not type(self._filtro[campo]):
            return
        self._filtro[campo] = valor[:80] if isinstance(valor, str) else valor
        self.mudou.emit()
        self._pedir_lista()

    def _pedir_lista(self) -> None:
        self._pedido += 1
        vez = self._pedido

        def veio(r):
            if vez != self._pedido:            # ele ja mudou o filtro de novo
                return
            hoje = datas.dia(db.agora())
            self._total = r["total"]
            self._linhas = [{"id": x["cnpj"], "cnpj": x["cnpj"], "nome": recentes.nome(x), "detalhe": ". ".join(t for t in (x["ramo"], recentes.endereco(x)) if t), "abriu": "Abriu " + datas.dia_curto(datas.do_dia(x["abertura"]), hoje),
                             "guardada": x["cnpj"] in r["ja"]} for x in r["linhas"]]
            self.mudou.emit()
        tarefas.rodar(_na_base, _listar, dict(self._filtro), datas.dia(db.agora()), pronto=veio, falhou=lambda _c, m: self.avisar(m))

    @Slot(str, result=bool)
    @protegido
    def guardar(self, cnpj: str):
        with closing(importar.abrir()) as r:
            _, nova = recentes.guardar(self.con, r, cnpj, db.agora(), marcados.segredo(self.con))
        self._linhas = [{**x, "guardada": x["guardada"] or x["cnpj"] == cnpj} for x in self._linhas]
        self.mudou.emit()
        if self._app:
            self._app.empresas.atualizar()
        self.avisar("Guardada no funil." if nova else "Ela já estava na sua lista. Está no funil.")

    @Slot(str, result=bool)
    @protegido
    def ver(self, cnpj: str):
        r = self.con.execute("SELECT id FROM empresas WHERE cnpj=? AND excluido_em IS NULL", (cnpj,)).fetchone()
        if r is None:
            raise ErroApp("nao_achei", "Essa empresa não está mais na sua lista.")
        self._app.empresas.verTodas()
        self._app.empresas.escolher(r["id"])

    # ---- baixar a base
    @Slot(bool)
    def prever(self, com_dono: bool) -> None:
        """Pergunta a Receita o mes e o tamanho. So a lista, sem baixar."""
        self._achado, self._previsao = None, {"texto": "Perguntando o tamanho para a Receita", "da": False}
        self.mudou.emit()

        def veio(r):
            self._achado = (com_dono, *r)
            total, livre = sum(t for t, _ in r[1].values()), importar.livre()
            da = livre >= importar.LIVRES
            self._previsao = {"da": da, "texto": f"Vai baixar {_gb(total)} GB da base de {recentes.ate(r[0])}, uma parte por vez. O servidor da Receita é lento: pode levar horas. Dá para parar e continuar depois."
                              if da else f"Preciso de 5 GB livres no disco e você tem {_gb(livre)}. Libere espaço e tente de novo."}
            self.mudou.emit()

        def falhou(_codigo, mensagem):
            self._previsao = {"texto": mensagem, "da": False}
            self.mudou.emit()
        tarefas.rodar(baixar.mais_novo, ajustes.ler(self.con, "receita_endereco"), com_dono, pronto=veio, falhou=falhou)

    @Slot(str, str, result=str)
    def cidade(self, uf: str, nome: str) -> str:
        """O nome oficial, ou vazio se nao existe. Sem a lista do IBGE, vale o que ele digitou."""
        if uf not in cidades.UFS or len(nome.strip()) < 2:
            return ""
        if not self.con.execute("SELECT 1 FROM municipios LIMIT 1").fetchone():
            return nome.strip()[:80]
        r = self.con.execute("SELECT nome FROM municipios WHERE uf=? AND nome_norm=?", (uf, normal(nome))).fetchone()
        return r["nome"] if r else ""

    @Slot("QVariantList", bool, result=bool)
    @protegido
    def baixar(self, escolhidas: list, com_dono: bool):
        if self._vivo is not None:
            raise ErroApp("ja_rodando")
        if self._achado is None or self._achado[0] != com_dono:
            raise ErroApp("pedido_invalido", "Espere o tamanho da base aparecer.")
        limpas = [{"uf": str(c["uf"]), "nome": self.cidade(str(c["uf"]), str(c["nome"]))} for c in escolhidas]
        if not all(c["nome"] for c in limpas):
            raise ErroApp("pedido_invalido", "Uma das cidades não existe. Confira a lista.")
        with closing(importar.abrir()) as r:
            importar.pedir_carga(r, limpas, com_dono, *self._achado[1:], db.agora())
        self._rodar()

    def _rodar(self) -> None:
        if self._vivo is not None:
            raise ErroApp("ja_rodando")
        self._texto, self._fracao, self._perguntas = "Começando", 0.0, []
        self._vivo = tarefas.rodar_longo("receita", importar.executar, progresso=self._passou, pronto=self._pronto, falhou=lambda _c, m: self._acabou(m), parou=lambda _p: self._acabou("Parei. O que já baixou está guardado."))
        self._reler()
        self.mudou.emit()

    def _passou(self, p) -> None:
        self._fracao = p["feito"] / p["total"] if p["total"] else 0.0
        self._texto = f"{'Baixando' if p['fase'] == 'baixando' else 'Lendo'} {_parte(p['arquivo'])}. {_gb(p['feito'])} de {_gb(p['total'])} GB"
        self.mudou.emit()

    def _pronto(self, r) -> None:
        self._perguntas = [{**d, "opcoes": [*d["opcoes"], {"id": "", "nome": "Tirar esta cidade"}]} for d in r.get("perguntar", [])]
        n = r.get("pronta", 0)
        self._acabou("Falta você dizer qual é a cidade na lista da Receita." if self._perguntas else f"Base pronta. {n} empresas ativas nas suas cidades.")

    def _acabou(self, mensagem) -> None:
        self._vivo, self._texto = None, ""
        self.atualizar()
        self.avisar(mensagem)

    @Slot()
    def parar(self) -> None:
        if self._vivo is not None:
            self._texto = "Parando no fim deste pedaço"
            self._vivo.parar()
            self.mudou.emit()

    @Slot(result=bool)
    @protegido
    def continuar(self):
        self._rodar()

    @Slot()
    def desistir(self) -> None:
        def feito():
            if self._vivo is None:
                with closing(importar.abrir()) as r:
                    importar.desistir(r)
                self._perguntas = []
                self.atualizar()
        self.confirmar("Desistir de baixar", "O que já baixou desta base é jogado fora. A base que você já usa continua.", "Jogar fora", feito)

    @Slot(str, str, str, result=bool)
    @protegido
    def responder(self, uf: str, nome: str, codigo: str):
        with closing(importar.abrir()) as r:
            importar.responder(r, uf, nome, codigo)
            falta = importar.pedido(r) is not None
        self._perguntas = [d for d in self._perguntas if (d["uf"], d["nome"]) != (uf, nome)]
        if not self._perguntas and falta:
            self._rodar()
        else:
            self.atualizar()

    @Slot()
    def apagar(self) -> None:
        def feito():
            try:
                if self._vivo is not None:
                    raise ErroApp("ja_rodando", "A base está sendo baixada. Pare primeiro.")
                importar.apagar()
            except ErroApp as erro:
                self.falhou.emit(erro.codigo, erro.mensagem)
                return
            self._pedido += 1
            self._linhas, self._total, self._perguntas, self._filtro["cidade"] = [], 0, [], ""
            self.atualizar()
            self.avisar("Base da Receita apagada.")
        self.confirmar("Apagar a base da Receita", "Ela sai deste computador. As empresas que você guardou continuam na sua lista.", "Apagar a base", feito)

    # ---- a ficha
    def _na_ficha(self, funcao, *args, pronto) -> None:
        if self._procurando:
            raise ErroApp("ja_rodando")
        self._procurando = True
        self.donoMudou.emit()

        def fim():
            self._procurando = False
            self.donoMudou.emit()
            if self._app:
                self._app.empresas.atualizar()

        def certo(r):
            fim()
            pronto(r)

        def errado(codigo, mensagem):
            fim()
            self.falhou.emit(codigo, mensagem)
        tarefas.rodar(_na_base, funcao, *args, pronto=certo, falhou=errado)

    @Slot(int)
    @protegido
    def conferirGoogle(self, ident: int) -> None:
        chave, segredo = chaves.segredo("serper"), marcados.segredo(self.con)
        self._na_ficha(lambda con, _r: servico.conferir_empresa(con, ident, chave=chave, segredo=segredo),
                       pronto=lambda achou: self.avisar("Conferida no Google." if achou else "O Google não mostrou esta empresa. Não dá para dizer se ela tem site."))

    @Slot(int)
    @protegido
    def procurarDono(self, ident: int) -> None:
        def veio(r):
            if r["situacao"] == "achou":
                self.avisar("Dono encontrado. Confira o selo na ficha.")
            else:
                texto = {"empate": "Mais de uma empresa bate igual. Qual é a certa?", "sem_nome": "Achei a empresa na Receita, mas a base não traz o nome do dono.",
                         "nada": "Não encontrei o dono." if self._guardado("_base") else "Você ainda não baixou a base da Receita, em Negócios recentes."}[r["situacao"]]
                self.escolherDono.emit(ident, json.loads(json.dumps(r["candidatas"] if r["situacao"] == "empate" else [])), texto)
        self._na_ficha(lambda con, r: dono.procurar(con, r, ident, db.agora()), pronto=veio)

    def _resultado(self, situacao) -> None:
        self.avisar("Dono guardado na ficha." if situacao == "achou" else "Achei a empresa, mas sem o nome do dono.")

    @Slot(int, str, result=bool)
    @protegido
    def ficarCom(self, ident: int, cnpj: str):
        self._na_ficha(lambda con, r: dono.escolher(con, r, ident, cnpj, db.agora()), pronto=self._resultado)

    @Slot(int, str, result=bool)
    @protegido
    def pelaInternet(self, ident: int, cnpj: str):
        certo = dono.cnpj_valido(cnpj)
        if certo is None:
            raise ErroApp("campo_invalido", "Esse CNPJ não vale. Confira os 14 números ou letras.")
        self._na_ficha(lambda con, _r: dono.pela_cnpja(con, ident, certo, db.agora()), pronto=self._resultado)

    @Slot(int, str, result=bool)
    @protegido
    def informarDono(self, ident: int, nome: str):
        dono.informar(self.con, ident, nome, db.agora())
        if self._app:
            self._app.empresas.atualizar()
