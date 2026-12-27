"""Ponte do editor. Mostra o site em pedacos simples ao QML e devolve operacoes: a mudanca passa sempre por `operacoes.aplicar`."""
from contextlib import suppress

from PySide6.QtCore import Property, QObject, QTimer, QUrl, Signal, Slot

from radar2 import chaves, tarefas
from radar2.config import pasta_dados
from radar2.dados import ajustes, datas, db, trabalhos
from radar2.empresas import telefones
from radar2.erros import ErroApp
from radar2.ia import cenas, textos, uso
from radar2.ia import imagens as ia_imagens
from radar2.previa import navegador
from radar2.previa.servidor import Previa
from radar2.sites import cores, documento, fotos, imagens, operacoes, projetos, versoes
from radar2.sites.documento import NOMES_CAMPOS, TIPOS
from radar2.sites.render import renderizar
from radar2.telas.modelo_lista import ListaViva
from radar2.telas.ponte import arquivo_local, protegido
from radar2.telas.ponte_sites import PROVEDORES, PonteSites, pares

MAX_FOTOS = 26            # capa, Sobre e a Galeria cheia

JUNTAR_MS = 3000
_RESUMOS = {"estilo": "Estilo", "remover": "Removido", "duplicar": "Duplicado", "mover": "Movido", "visivel": "Mostrar ou esconder", "tema": "Visual", "inserir": "Seção nova", "inserir_item": "Item novo", "variante": "Desenho da seção",
            "fundo": "Fundo", "imagem": "Imagem", "ligacao": "Ligação do botão", "contato": "Contato", "seo": "Busca do Google", "extra": "Extras", "conferido": "Item conferido"}
_FOTOS = (".jpg", ".jpeg", ".png", ".webp")


def _inteiros(no):
    """O QML manda todo numero como decimal; o documento so aceita inteiro."""
    if isinstance(no, float) and no.is_integer():
        return int(no)
    if isinstance(no, dict):
        return {k: _inteiros(v) for k, v in no.items()}
    return [_inteiros(v) for v in no] if isinstance(no, list) else no


def dolar(micros: int) -> str:
    return f"US$ {micros / 1_000_000:.2f}".replace(".", ",")


def _uso_da_imagem(s: dict, item: dict | None) -> str:
    return "item" if item else {"topo": "logo", "capa": "fundo" if s["variante"] == "cheia" else "capa"}.get(s["tipo"], "capa")


def _assunto(s: dict, ident: str) -> str:
    """O "Sobre" e a secao livre mostram outro canto: nao podem repetir a capa."""
    return s["tipo"] if ident == s["id"] and s["tipo"] in ("sobre", "livre") else ""


def _pintar(controle, site: int, pedidos: list, ramo: str, provedor: str, modelo: str, acesso: dict, teto: int, autorizacoes: list, gemini: dict | None = None, origem_agora=db.agora) -> dict:
    """Uma imagem por vez. Cada uma que chega ja fica guardada; parar ou falhar nao perde as anteriores."""
    con, prontas, erro, ditas = controle.con, [], "", {}
    base = {"site": site, "provedor": provedor, "lugares": [p[0] for p in pedidos], "total": len(pedidos)}
    controle.passo({**base, "feitas": 0, "prontas": []})
    if gemini:                # sem chave, sem cota ou resposta ruim: vale a descricao pronta do ramo (I6)
        with suppress(ErroApp):
            ditas = cenas.escrever(pedidos, ramo, **gemini)
    sem_cena = len(pedidos) > 1 and any(p[0] not in ditas for p in pedidos)
    for n, (ident, usar, assunto) in enumerate(pedidos):
        agora = origem_agora()
        descricao = ia_imagens.descrever(ramo, usar, assunto, ditas.get(ident, ""))
        try:
            if provedor == "gemini":
                dados = ia_imagens.do_gemini(con, descricao, usar, agora, autorizacao=autorizacoes[n], teto=teto, modelo=modelo, **acesso)
            else:
                dados = ia_imagens.da_cloudflare(con, descricao, usar, agora, modelo=modelo, **acesso)
        except ErroApp as falha:
            erro = falha.mensagem
            break
        prontas.append([ident, imagens.guardar(con, dados, provedor, agora)])
        controle.passo({**base, "feitas": n + 1, "prontas": prontas})
    return {"prontas": prontas, "erro": erro, "feitas": len(prontas), "total": len(pedidos), "sem_cena": sem_cena}


class PonteEditor(PonteSites):
    mudou = Signal()
    escolhaMudou = Signal()
    conversaMudou = Signal()
    escolhido = Signal(str)            # emitido na thread da previa; o Qt entrega na thread da tela

    def __init__(self, pai=None):
        super().__init__(pai)
        self._id, self._site, self._doc, self._previa, self._alvo = 0, {}, None, None, ""
        self._perfil, self.limpo = None, None       # limpo: o site sem as fotos que o dono nao autorizou
        self._pendente, self._resumo = None, ""
        self._ocupado, self._pintando, self._postas, self._ao_pintar = "", None, 0, None
        self._modelo_versoes = ListaViva(lambda: self.versoes, self.mudou, self)
        self._relogio = QTimer(self, singleShot=True, interval=JUNTAR_MS)
        self._relogio.timeout.connect(self._guardar_no_tempo)
        self.escolhido.connect(self.escolher)

    def trabalhando(self) -> bool:
        return bool(self._ocupado)

    # ---- abrir e fechar
    @Slot(int, result=bool)
    @protegido
    def abrirSite(self, ident: int):
        self.guardar_ja()
        doc = versoes.ler(self.con, ident)
        self._id, self._doc, self._site, self._ao_pintar = ident, doc, projetos.ficha(self.con, ident), None
        self._alvo = next((s["id"] for s in doc["secoes"] if s["tipo"] == "capa"), "")
        self._mostrar()
        self.conversaMudou.emit()
        self.abriu.emit()

    aberto = Property(bool, lambda s: s._doc is not None, notify=mudou)
    nome = Property(str, lambda s: s._site.get("nome", ""), notify=mudou)
    andamento = Property(str, lambda s: s._ocupado, notify=mudou)
    podeParar = Property(bool, lambda s: s._pintando is not None, notify=mudou)

    def _mostrar(self, digitando: bool = False) -> None:
        if self._alvo and operacoes.dono(self._doc, self._alvo)[0] is None:
            self._alvo = ""
        self.mudou.emit()
        if not digitando:       # o campo em uso nao pode ser refeito embaixo do cursor
            self.escolhaMudou.emit()
        if self._previa:
            self._previa.atualizar()

    # ---- mudar
    def mudar(self, ops: list, origem: str = "clique", resumo: str = "") -> int:
        """Aplica e guarda na hora, numa versao nova."""
        if self._doc is None:
            raise ErroApp("nao_achei", "Abra um site antes.")
        novo = operacoes.aplicar(self._doc, ops)
        self.guardar_ja()
        numero = versoes.gravar(self.con, self._id, novo, origem, resumo or _RESUMOS.get(ops[0]["op"], "Mudança"), db.agora())
        self._doc = novo
        self._mostrar()
        return numero

    @Slot("QVariantMap", result=bool)
    @protegido
    def fazer(self, op: dict):
        self.mudar([_inteiros(dict(op))])

    def _ordem(self) -> list[str]:
        return [i["id"] for s in self._doc["secoes"] for i in s["itens"]]

    def _proximo_exemplo(self, ordem: list[str], ident: str) -> bool:
        """Leva ao proximo item a conferir, contando do que acabou de sair da lista."""
        faltam = projetos.pendentes(self._doc)
        if not faltam:
            return False
        lugar = ordem.index(ident)
        self.escolher(next((i for i in faltam if ordem.index(i) > lugar), faltam[0]))
        return True

    @Slot(str)
    @protegido
    def conferir(self, ident: str) -> None:
        """A empresa faz isto: tira a marca de exemplo (I5) e abre o proximo."""
        self.mudar([{"op": "conferido", "id": ident}])
        if not self._proximo_exemplo(self._ordem(), ident):
            self.avisar("Tudo conferido. Já pode aprovar o site.")

    @Slot(str)
    @protegido
    def porSecao(self, tipo: str) -> None:
        """Entra depois da escolhida e ja fica escolhida."""
        antes = {s["id"] for s in self._doc["secoes"]}
        s, _ = operacoes.dono(self._doc, self._alvo) if self._alvo else (None, None)
        self.mudar([{"op": "inserir", "tipo": tipo, "variante": None, "depois_de": s["id"] if s and s["tipo"] != "rodape" else next((x["id"] for x in reversed(self._doc["secoes"]) if x["tipo"] != "rodape"), None)}])
        self.escolher(next(x["id"] for x in self._doc["secoes"] if x["id"] not in antes))

    @Slot(str)
    @protegido
    def porItem(self, secao: str) -> None:
        s, _ = operacoes.dono(self._doc, secao)
        antes = {i["id"] for i in s["itens"]}
        self.mudar([{"op": "inserir_item", "secao": secao, "depois_de": s["itens"][-1]["id"] if s["itens"] else None}])
        self.escolher(next(i["id"] for i in operacoes.dono(self._doc, secao)[0]["itens"] if i["id"] not in antes))

    @Slot(str)
    @protegido
    def remover(self, ident: str) -> None:
        s, item = operacoes.dono(self._doc, ident)
        nome = (item["nome"]["texto"] or "Item") if item else TIPOS[s["tipo"]].nome
        ordem = self._ordem()
        self.mudar([{"op": "remover", "id": ident}], resumo=f"Removido: {nome}"[:120])
        if item and not (item["exemplo"] and self._proximo_exemplo(ordem, ident)):
            self.escolher(s["id"])
        self.avisar(f"{nome} saiu do site.", self.desfazer)

    @Slot(str, str, str, result=bool)
    @protegido
    def dado(self, grupo: str, campo: str, valor: str):
        """Contato, busca do Google e extras, com o jeito de escrever dele: '(16) 90000-0000', '@perfil'."""
        valor = documento.limpar(valor).strip()
        if campo in ("whatsapp", "telefone") and valor:
            fone = telefones.normalizar(valor)
            if not fone:
                raise ErroApp("telefone_invalido", "Escreva o telefone com o DDD.")
            valor = fone[0].lstrip("+")
        elif campo == "instagram":
            valor = valor.removeprefix("@")
        elif campo == "ga4":
            valor = valor.upper()
        self.mudar([{"op": grupo, "campo": campo.removeprefix("seo_"), "valor": valor}])

    @Slot("QVariantMap", result=bool)
    @protegido
    def digitar(self, op: dict):
        """Mostra na hora e guarda em ate 3 s. O mesmo campo em seguida vira uma versao so (SIT11)."""
        op = _inteiros(dict(op))
        chave = tuple(sorted((k, str(v)) for k, v in op.items() if k != "valor"))
        if self._doc is None:
            return False
        novo = operacoes.aplicar(self._doc, [op])
        if self._pendente != chave:
            self.guardar_ja()
        self._doc, self._pendente, self._resumo = novo, chave, self._nome_do_campo(op)
        if not self._relogio.isActive():
            self._relogio.start()
        self._mostrar(digitando=True)

    def _nome_do_campo(self, op: dict) -> str:
        if op.get("op") != "definir":
            return _RESUMOS.get(op.get("op"), "Mudança")
        s, i = operacoes.dono(self._doc, op["id"])
        return f"Texto em {TIPOS[s['tipo']].nome}" if s else "Texto"

    @Slot()
    def guardar_ja(self) -> None:
        self._relogio.stop()
        if self._pendente is not None and self._doc is not None:
            versoes.gravar(self.con, self._id, self._doc, "clique", self._resumo, db.agora())
            self._pendente = None           # so depois de gravar: com o disco cheio, o texto digitado tenta de novo
            self.mudou.emit()

    @protegido
    def _guardar_no_tempo(self) -> None:
        self.guardar_ja()

    @Slot(str, str)
    def definirTexto(self, ident: str, texto: str) -> None:
        self.digitar({"op": "definir", "id": ident, "valor": texto})

    def _andar(self, funcao) -> None:
        self.guardar_ja()
        if self._doc is not None and funcao(self.con, self._id, db.agora()):
            self._doc = versoes.ler(self.con, self._id)
            self._mostrar()

    @Slot()
    @protegido
    def desfazer(self) -> None:
        self._andar(versoes.desfazer)

    @Slot()
    @protegido
    def refazer(self) -> None:
        self._andar(versoes.refazer)

    @Property("QVariantMap", notify=mudou)
    def pode(self) -> dict:
        antes, depois = versoes.pode(self.con, self._id) if self._id else (False, False)
        return {"desfazer": antes or self._pendente is not None, "refazer": depois and self._pendente is None}

    modeloVersoes = Property(QObject, lambda s: s._modelo_versoes.ler(), constant=True)

    @property
    def versoes(self) -> list[dict]:
        if not self._id:
            return []
        agora, fotos = db.agora(), imagens.miniaturas(self._id)
        return [{"id": v["numero"], "numero": v["numero"], "quando": datas.falada(v["criado_em"], agora), "resumo": v["resumo"] or "Mudança", "atual": v["atual"],
                 "miniatura": QUrl.fromLocalFile(str(fotos[v["numero"]])).toString() if v["numero"] in fotos else ""} for v in versoes.listar(self.con, self._id)]

    @Slot(int)
    @protegido
    def voltarPara(self, numero: int) -> None:
        self.guardar_ja()
        versoes.voltar_para(self.con, self._id, numero, db.agora())
        self._doc = versoes.ler(self.con, self._id)
        self._mostrar()
        self.avisar(f"Voltou para a versão {numero}.", self.desfazer)

    # ---- o que a tela mostra
    @Property("QVariantList", notify=mudou)
    def secoes(self) -> list[dict]:
        if self._doc is None:
            return []
        lista = self._doc["secoes"]
        movem = [s["id"] for s in lista if s["tipo"] not in ("topo", "rodape")]
        saida, faltam = [], set(projetos.pendentes(self._doc))
        for s in lista:
            t, lugar = TIPOS[s["tipo"]], movem.index(s["id"]) if s["id"] in movem else -1
            aparece = documento.aparece(s, self._doc["contato"])
            titulo = s["campos"].get("titulo", s["campos"].get("nome", {})).get("texto", "")
            motivo = "" if aparece else "Escondida" if not s["visivel"] else "Vazia: não aparece no site"
            saida.append({"id": s["id"], "nome": t.nome, "titulo": titulo, "visivel": s["visivel"], "motivo": motivo, "exemplos": sum(i["id"] in faltam for i in s["itens"]), "move": lugar >= 0, "sobe": lugar > 0, "desce": 0 <= lugar < len(movem) - 1})
        return saida

    @Slot(str, int)
    @protegido
    def moverSecao(self, ident: str, para: int) -> None:
        """`para` e a posicao entre as secoes que se movem: topo e rodape ficam parados."""
        movem = [s["id"] for s in self._doc["secoes"] if s["tipo"] not in ("topo", "rodape")]
        if ident not in movem or movem.index(ident) == (para := max(0, min(para, len(movem) - 1))):
            return
        movem.remove(ident)
        self.mudar([{"op": "mover", "id": ident, "depois_de": movem[para - 1] if para else None}])

    @Slot(str, int)
    @protegido
    def andarSecao(self, ident: str, passo: int) -> None:
        movem = [s["id"] for s in self._doc["secoes"] if s["tipo"] not in ("topo", "rodape")]
        if ident in movem:
            self.moverSecao(ident, movem.index(ident) + passo)

    @Slot(str, int)
    @protegido
    def andarItem(self, ident: str, passo: int) -> None:
        s, _ = operacoes.dono(self._doc, ident)
        ids = [i["id"] for i in s["itens"]] if s else []
        if ident not in ids or not 0 <= (para := ids.index(ident) + passo) < len(ids):
            return
        ids.remove(ident)
        self.mudar([{"op": "mover", "id": ident, "depois_de": ids[para - 1] if para else None}])

    @Slot(str)
    def escolher(self, ident: str) -> None:
        """Id que nao existe no site e ignorado (ataque A3)."""
        if self._doc is not None and operacoes.dono(self._doc, ident)[0] is not None and ident != self._alvo:
            self._alvo = ident
            self.escolhaMudou.emit()

    def _campo(self, nome: str, c: dict, t) -> dict:
        lig = c.get("ligacao")
        return {"id": c["id"], "chave": nome, "nome": t.nomes.get(nome) or NOMES_CAMPOS.get(nome, nome), "texto": c["texto"], "longo": nome in ("texto", "titulo") or len(c["texto"]) > 60, "botao": lig is not None, "ligacao": dict(lig) if lig else {},
                "cor": c["estilo"].get("cor", ""), "tamanho": c["estilo"].get("tamanho", 0), "peso": c["estilo"].get("peso", 0), "alinhar": c["estilo"].get("alinhar", ""), "escolhido": c["id"] == self._alvo}

    def _da_imagem(self, sha: str | None) -> dict:
        return {"tem": bool(sha), "url": QUrl.fromLocalFile(str(imagens.caminho(sha))).toString() if sha else "", "origem": imagens.ORIGENS.get(imagens.origem(self.con, sha), "") if sha else ""}

    @Property("QVariantMap", notify=escolhaMudou)
    def alvo(self) -> dict:
        """A secao do que esta escolhido, e o item, quando ha um."""
        s, item = operacoes.dono(self._doc, self._alvo) if self._doc and self._alvo else (None, None)
        if s is None:
            return {}
        t = TIPOS[s["tipo"]]
        campos = [self._campo(k, i, t) for k, i in ((k, item[k]) for k in t.itens)] if item else [self._campo(k, s["campos"][k], t) for k in (*t.campos, *t.botoes)]
        dono = item or s
        return {"id": self._alvo, "secao": s["id"], "tipo": s["tipo"], "nome": t.nome, "unica": t.unica, "variante": s["variante"], "variantes": pares(t.variantes), "fundo": dict(s["fundo"]), "visivel": s["visivel"], "campos": campos,
                "item": item["id"] if item else "", "nomeItem": t.item, "exemplo": bool(item and item["exemplo"]), "temItens": bool(t.itens), "soDigitado": t.so_digitado, "usaContato": s["tipo"] in ("local", "contato", "rodape"),
                "itens": [{"id": i["id"], "nome": i["nome"]["texto"] or "Sem nome", "exemplo": i["exemplo"], "sobe": n > 0, "desce": n < len(s["itens"]) - 1} for n, i in enumerate(s["itens"])],
                "aceitaImagem": "imagem" in dono, "imagem": self._da_imagem(dono.get("imagem")), "donoDaImagem": dono["id"], "logo": s["tipo"] == "topo", "imagemFundo": self._da_imagem(s["fundo"]["valor"] if s["fundo"]["tipo"] == "imagem" else None)}

    @Property("QVariantList", notify=mudou)
    def campos(self) -> list[dict]:
        """Todos os textos do site, na ordem em que aparecem."""
        saida = []
        for s in (self._doc or {"secoes": []})["secoes"]:
            t = TIPOS[s["tipo"]]
            for c in [*s["campos"].values(), *(i[k] for i in s["itens"] for k in t.itens)]:
                saida.append({"id": c["id"], "texto": c["texto"], "secao": t.nome})
        return saida

    @Property("QVariantMap", notify=mudou)
    def tema(self) -> dict:
        if self._doc is None:
            return {}
        t = self._doc["tema"]
        fraco = cores.contraste(t["cores"]["texto"], t["cores"]["fundo"]) < cores.MINIMO
        return {**{k: v for k, v in t.items() if k != "cores"}, **t["cores"], "aviso": "O texto está difícil de ler sobre este fundo. O site ajusta a cor sozinho." if fraco else ""}

    @Property("QVariantMap", constant=True)
    def opcoes(self) -> dict:
        return {"fontes": pares(documento.FONTES), "cores": pares(documento.CORES), "fundos": pares(documento.FUNDOS), "espacos": pares(documento.ESPACOS), "movimentos": pares(documento.MOVIMENTOS), "ligacoes": pares(documento.LIGACOES),
                "secoes": [{"id": k, "nome": t.nome} for k, t in TIPOS.items() if not t.unica]}

    @Property("QVariantMap", notify=mudou)
    def dados(self) -> dict:
        """Contato, busca do Google, extras e situacao."""
        if self._doc is None:
            return {}
        c, x = self._doc["contato"], self._doc["extras"]
        n = projetos.exemplos(self._doc)
        return {**{k: v for k, v in c.items() if k != "horarios"}, **{k: telefones.mostrar("+" + c[k]) if c[k].startswith("55") else c[k] for k in ("whatsapp", "telefone")}, "horarios": "\n".join(f"{h['dias']}: {h['horas']}" for h in c["horarios"]), "seo_titulo": self._doc["seo"]["titulo"], "seo_descricao": self._doc["seo"]["descricao"], **x,
                "exemplos": n, "situacao": self._site["situacao"], "situacaoNome": projetos.SITUACOES[self._site["situacao"]], "provedor": self._site["provedor_imagem"], "autorizadas": bool(self._site["fotos_autorizadas_em"])}

    @Slot(str, result=bool)
    @protegido
    def horarios(self, texto: str):
        """Uma linha por horario: 'Segunda a sexta: 8h as 18h'."""
        lista = []
        for linha in texto.splitlines():
            dias, dois, horas = linha.partition(":")
            if not linha.strip():
                continue
            if not dois or not dias.strip() or not horas.strip():
                raise ErroApp("falta_dado", "Escreva um horário por linha. Exemplo: Segunda a sexta: 8h às 18h")
            lista.append({"dias": dias.strip(), "horas": horas.strip()})
        self.mudar([{"op": "contato", "campo": "horarios", "valor": lista}])

    @Slot(bool)
    @protegido
    def aprovar(self, sim: bool) -> None:
        self.guardar_ja()
        if sim and (faltam := projetos.pendentes(self._doc)):
            s, item = operacoes.dono(self._doc, faltam[0])
            self.escolher(faltam[0])
            self.escolhido.emit(faltam[0])      # abre a aba Secoes, como o clique no site
            raise ErroApp("tem_exemplo", f"{'Falta 1 item' if len(faltam) == 1 else f'Faltam {len(faltam)} itens'} de exemplo. Abri {item['nome']['texto']}, em {TIPOS[s['tipo']].nome}: clique em Conferido ou em Remover.")
        projetos.aprovar(self.con, self._id, db.agora(), sim)
        self._site = projetos.ficha(self.con, self._id)
        self._mostrar()
        self.sitesMudou.emit()
        self.avisar("Site aprovado. A faixa de amostra saiu." if sim else "O site voltou a rascunho.")

    def reler_ficha(self) -> None:
        """A entrega mudou a situacao do site por fora."""
        if self._doc is not None:
            self._site = projetos.ficha(self.con, self._id)
            self._mostrar()
        self.sitesMudou.emit()

    @Slot(str)
    @protegido
    def trocarProvedor(self, provedor: str) -> None:
        projetos.trocar_provedor(self.con, self._id, provedor)
        self._site = projetos.ficha(self.con, self._id)
        self.mudou.emit()

    # ---- imagens
    @Slot(str, QUrl, bool)
    @protegido
    def porImagem(self, ident: str, url: QUrl, da_empresa: bool) -> None:
        arquivo = arquivo_local(url, _FOTOS)
        site = self._id

        def ler():
            con = db.abrir(pasta_dados() / "dados.db")
            try:
                return imagens.do_arquivo(con, arquivo, "foto_empresa" if da_empresa else "arquivo", db.agora())
            finally:
                con.close()
        tarefas.rodar(ler, pronto=lambda sha: self._por(site, [[ident, sha]], "Imagem do computador"), falhou=self.falhou.emit)

    @Slot("QVariantList")
    @protegido
    def porFotos(self, urls: list) -> None:
        """Varias fotos da empresa de uma vez (S11)."""
        if self._ocupado:
            raise ErroApp("ja_rodando")
        arquivos = [arquivo_local(QUrl(u), _FOTOS) for u in urls[:MAX_FOTOS]]
        if not arquivos or self._doc is None:
            return

        def ler(con):
            boas = []
            for a in arquivos:
                try:
                    boas.append(imagens.do_arquivo(con, a, "foto_empresa", db.agora()))
                except ErroApp as erro:
                    if erro.codigo == "sem_espaco":
                        raise
            return boas
        self._receber_fotos("Preparando as fotos", ler, len(urls))

    def _foto_google(self) -> str:
        e = self.con.execute("SELECT foto_google FROM empresas WHERE id=?", (self._site.get("empresa_id"),)).fetchone() if self._site.get("empresa_id") else None
        return (e["foto_google"] if e else "") or ""

    temFotoGoogle = Property(bool, lambda s: bool(s._foto_google()), notify=mudou)

    @Slot()
    @protegido
    def buscarFoto(self) -> None:
        """A foto principal da empresa no Google, que veio na busca (B9)."""
        if self._ocupado:
            raise ErroApp("ja_rodando")
        if self._doc is None or not (url := self._foto_google()):
            raise ErroApp("nao_achei", "A busca não trouxe foto desta empresa.")
        self._receber_fotos("Baixando a foto do Google", lambda con: [fotos.do_google(con, url, db.agora())], 1)

    def _receber_fotos(self, rotulo: str, funcao, pedidas: int) -> None:
        site = self._id

        def ler():
            con = db.abrir(pasta_dados() / "dados.db")
            try:
                return funcao(con)
            finally:
                con.close()

        def fim(boas=(), codigo="", mensagem=""):
            self._ocupado = ""
            self.mudou.emit()
            if codigo:
                self.falhou.emit(codigo, mensagem)
            elif site == self._id:
                self._por_fotos(boas, pedidas)
        self._ocupado = rotulo
        self.mudou.emit()
        tarefas.rodar(ler, pronto=fim, falhou=lambda c, m: fim((), c, m))

    @protegido
    def _por_fotos(self, boas: list, pedidas: int) -> None:
        self.guardar_ja()
        novo, postas = fotos.distribuir(self.con, self._doc, boas)
        if postas:
            versoes.gravar(self.con, self._id, novo, "clique", "Fotos da empresa", db.agora())
            self._doc = novo
            self._mostrar()
        fora = f" De fora: {pedidas - postas}. Repetida, sem espaço na Galeria ou arquivo que não abre." if postas < pedidas else ""
        self.avisar(({0: "Nenhuma foto nova.", 1: "1 foto da empresa no site."}.get(postas) or f"{postas} fotos da empresa no site.") + fora + (" Elas só vão no link depois que você marcar o ok do dono, em Enviar." if postas else ""), self.desfazer if postas else None)

    @protegido
    def _por(self, site: int, prontas: list, resumo: str) -> None:
        """Poe imagens que chegaram depois. O site pode ter mudado ou sido fechado enquanto isso."""
        doc = self._doc if site == self._id else versoes.ler(self.con, site)
        ops = []
        for ident, sha in prontas:
            s, i = operacoes.dono(doc, ident.removeprefix("fundo:"))
            if s is not None:
                ops.append({"op": "fundo", "id": s["id"], "tipo": "imagem", "valor": sha} if ident.startswith("fundo:") else {"op": "imagem", "id": ident, "sha256": sha})
        if not ops:
            return
        if site == self._id:
            self.mudar(ops, resumo=resumo)
        else:
            versoes.gravar(self.con, site, operacoes.aplicar(doc, ops), "clique", resumo, db.agora())

    def _pedidos_de_imagem(self, ident: str) -> list:
        """Um lugar so, ou todos os que ainda estao sem imagem."""
        if ident:
            s, i = operacoes.dono(self._doc, ident.removeprefix("fundo:"))
            return [(ident, "fundo" if ident.startswith("fundo:") else _uso_da_imagem(s, i), i["nome"]["texto"] if i else _assunto(s, ident))] if s else []
        lista = []
        for s in self._doc["secoes"]:
            if s["tipo"] in ("capa", "sobre", "livre") and not s["imagem"] and documento.aparece(s, self._doc["contato"]) and s["variante"] not in ("centro", "texto"):
                lista.append((s["id"], _uso_da_imagem(s, None), _assunto(s, s["id"])))
            if s["tipo"] == "servicos" and documento.aparece(s, self._doc["contato"]):
                lista += [(i["id"], "item", i["nome"]["texto"]) for i in documento.itens_visiveis(s) if not i["imagem"]]
        return lista

    @Property(int, notify=mudou)
    def faltamImagens(self) -> int:
        return len(self._pedidos_de_imagem("")) if self._doc else 0

    @Property(str, notify=mudou)
    def cotaImagens(self) -> str:
        if self._site.get("provedor_imagem") == "gemini":
            return f"Gemini cobra {dolar(ia_imagens.CUSTO_GEMINI)} por imagem. Neste mês: {dolar(uso.do_mes(self.con, db.agora()))} de {dolar(ajustes.ler(self.con, 'teto_microdolar'))}."
        return f"Cloudflare: cabem cerca de {ia_imagens.restam_gratis(self.con, db.agora())} imagens grátis hoje."

    @Slot(str, str)
    @protegido
    def gerarImagens(self, ident: str, provedor: str) -> None:
        """`ident` vazio: todas as que faltam. Com Gemini, o valor e confirmado antes (I3)."""
        if self._ocupado:
            raise ErroApp("ja_rodando")
        provedor = provedor if provedor in PROVEDORES else self._site["provedor_imagem"]
        pedidos = self._pedidos_de_imagem(ident)
        if not pedidos:
            self.avisar("Não falta imagem neste site.")
            return
        self._gerar(pedidos, provedor)

    @Property(str, notify=mudou)
    def imagensParadas(self) -> str:
        """As imagens deste site que pararam no meio, ou vazio."""
        p = self._parado()
        return f"As imagens pararam em {p['feitas']} de {p['total']}." if p else ""

    def _parado(self) -> dict | None:
        t = trabalhos.parado(self.con, "imagens") if self._id and not self._ocupado else None
        return {**t["progresso"], "trabalho": t["id"]} if t and t["progresso"].get("site") == self._id else None

    @Slot()
    @protegido
    def continuarImagens(self) -> None:
        """Poe as que chegaram e o app nao teve tempo de por, e pede so as que faltam. Paga pergunta de novo (I3)."""
        p = self._parado()
        if p is None:
            raise ErroApp("nada_parado", "Não há imagem parada.")
        vazios, chegaram = {x[0] for x in self._pedidos_de_imagem("")}, {x[0] for x in p["prontas"]}
        if soltas := [x for x in p["prontas"] if x[0] in vazios]:
            self._por(self._id, soltas, "Imagem ilustrativa")
        pedidos = [x for lugar in p["lugares"] if lugar not in chegaram for x in self._pedidos_de_imagem(lugar)]
        if pedidos:
            self._gerar(pedidos, p["provedor"])
            return
        trabalhos.terminar(self.con, p["trabalho"], "feito", "", db.agora())
        self.mudou.emit()
        self.avisar("As imagens já estão no site.")

    def _gerar(self, pedidos: list, provedor: str) -> None:
        ramo = self._negocio().categoria
        if provedor == "cloudflare":
            acesso = {"conta": chaves.segredo("cloudflare_conta"), "token": chaves.segredo("cloudflare_token")}
            self._comecar_imagens(pedidos, ramo, provedor, ajustes.ler(self.con, "cloudflare_imagem"), acesso, 0, [])
            return
        acesso, teto = {"chave": chaves.segredo("gemini")}, ajustes.ler(self.con, "teto_microdolar")
        total = ia_imagens.CUSTO_GEMINI * len(pedidos)
        if uso.do_mes(self.con, db.agora()) + total > teto:
            raise ErroApp("teto", f"Isso custa {dolar(total)} e passa do seu teto de {dolar(teto)} por mês. Mude em Ajustes ou use a Cloudflare.")
        quantas = "1 imagem" if len(pedidos) == 1 else f"{len(pedidos)} imagens"
        self.confirmar(f"Gerar {quantas} por {dolar(total)}", "O Gemini cobra este valor na sua conta do Google.", f"Gerar e pagar {dolar(total)}",
                       lambda: self._comecar_imagens(pedidos, ramo, provedor, ajustes.ler(self.con, "gemini_imagem"), acesso, teto, [ia_imagens.autorizar(ia_imagens.CUSTO_GEMINI) for _ in pedidos]))

    def _comecar_imagens(self, pedidos, ramo, provedor, modelo, acesso, teto, autorizacoes) -> None:
        if self._ocupado:
            return
        site, self._postas = self._id, 0

        def chegou(p):
            novas, self._postas = p["prontas"][self._postas:], len(p["prontas"])
            if novas:
                self._por(site, novas, "Imagem ilustrativa")
            self._ocupado = f"Gerando imagens, {p['feitas']} de {p['total']}"
            self.mudou.emit()

        def fim(p=None, mensagem=""):
            if p:
                chegou({"feitas": 0, "total": 0, **p})
            self._ocupado, self._pintando = "", None
            self.mudou.emit()
            feitas = self._postas
            self._depois_de_pintar()
            erro = (p or {}).get("erro") or (mensagem if p is None else "")
            if erro:
                outro = next(nome for ident, nome in PROVEDORES.items() if ident != provedor).split(",")[0]
                self.avisar(f"{erro} Se quiser, troque para {outro} em Visual, Quem gera.")
                return
            self.avisar(mensagem or ("1 imagem pronta." if feitas == 1 else f"{feitas} imagens prontas.") + (" O Gemini não descreveu cada uma, então podem sair parecidas. Confira a chave dele em Ajustes." if (p or {}).get("sem_cena") else ""))
        gemini = {"modelo": ajustes.ler(self.con, "gemini_texto"), "chave": chaves.segredo("gemini")} if "gemini" in chaves.situacao() else None
        self._ocupado = f"Gerando imagens, 0 de {len(pedidos)}"
        self._pintando = tarefas.rodar_longo("imagens", _pintar, site, pedidos, ramo, provedor, modelo, acesso, teto, autorizacoes, gemini, progresso=chegou, pronto=fim, falhou=lambda _c, m: fim(None, m), parou=lambda p: fim(p, "Parei. As imagens que chegaram ficaram no site."))
        self.mudou.emit()

    @Slot()
    def parar(self) -> None:
        if self._pintando is not None:
            self._pintando.parar()

    # ---- textos e conversa
    def _negocio(self, instrucao: str = "", trecho: str = "") -> textos.PedidoTexto:
        e = self.con.execute("SELECT nome, ramo, cidade FROM empresas WHERE id=?", (self._site["empresa_id"],)).fetchone() if self._site.get("empresa_id") else None
        return textos.PedidoTexto(self._site["nome"], (e["ramo"] if e else "") or "", (e["cidade"] if e else "") or "", instrucao, trecho)

    @Property("QVariantList", notify=conversaMudou)
    def conversa(self) -> list[dict]:
        linhas = self.con.execute("SELECT autor, texto FROM conversa_site WHERE site_id=? ORDER BY id DESC LIMIT 30", (self._id,)).fetchall() if self._id else []
        return [{"minha": r["autor"] == "usuario", "texto": r["texto"]} for r in reversed(linhas)]

    def _anotar(self, autor: str, texto: str, versao: int | None = None) -> None:
        with db.escrita(self.con):
            self.con.execute("INSERT INTO conversa_site(site_id,autor,texto,versao,criado_em) VALUES(?,?,?,?,?)", (self._id, autor, texto[:1000], versao, db.agora()))
        self.conversaMudou.emit()

    def _nasceu(self) -> None:
        """Fluxo 2: o site novo recebe os textos da IA e depois todas as imagens. Sem chave ou sem cota, fica com o que ja tem."""
        tem, site = chaves.situacao(), self._id
        textos_, pinta = "gemini" in tem, self._site["provedor_imagem"] in tem

        def pintar():
            if site != self._id:
                return
            if self._foto_google():        # por ultimo: a imagem de IA da capa fica guardada para o link sem o ok do dono (E5)
                self._ao_pintar = self.buscarFoto
            if pinta:
                self.gerarImagens("", "")
            if not self._ocupado and not (pinta and self._site["provedor_imagem"] == "gemini"):      # o Gemini ainda espera o sim dele
                self._depois_de_pintar()
        if textos_:
            self.escreverTextos(pintar)
        else:
            pintar()
        if not (textos_ and pinta):
            falta = " e ".join(x for x, ok in (("os textos", textos_), ("as imagens", pinta)) if not ok)
            self.avisar(f"Site pronto. Para a IA fazer {falta}, ponha a chave em Ajustes, Chaves.")

    def _depois_de_pintar(self) -> None:
        depois, self._ao_pintar = self._ao_pintar, None
        if depois:
            depois()

    def _com_ia(self, rotulo: str, funcao, deu, depois=None) -> None:
        """IA fora da tela. Se o site mudar no meio, a resposta e descartada e ele pede de novo."""
        if self._ocupado:
            raise ErroApp("ja_rodando")
        site, doc = self._id, self._doc

        def fim(r=None, codigo="", mensagem=""):
            self._ocupado = ""
            if site == self._id:
                if not codigo and self._doc is not doc:
                    codigo, mensagem = "mudou", "O site mudou enquanto a IA respondia. Peça de novo."
                if not codigo:
                    try:
                        deu(r)
                    except ErroApp as erro:
                        codigo, mensagem = erro.codigo, erro.mensagem
                if codigo:
                    self.falhou.emit(codigo, "A cota grátis de textos acabou por agora. O site segue com os textos prontos." if codigo == "cota" else mensagem)
            self.mudou.emit()
            if depois:
                depois()
        self._ocupado = rotulo
        self.mudou.emit()
        tarefas.rodar(funcao, pronto=fim, falhou=lambda c, m: fim(None, c, m))

    @Slot()
    @protegido
    def escreverTextos(self, depois=None) -> None:
        self.guardar_ja()
        doc, pedido, opc = self._doc, self._negocio(), {"modelo": ajustes.ler(self.con, "gemini_texto"), "chave": chaves.segredo("gemini")}

        def deu(ops):
            donos = ((op, operacoes.dono(self._doc, op["id"])) for op in ops)       # o que ele ja conferiu, ou tirou enquanto a IA escrevia, fica como esta
            ops = [op for op, (secao, item) in donos if secao and not (item and not item["exemplo"])]
            if not ops:
                self.avisar("Os textos já estão conferidos. Não mudei nada.")
                return
            self.mudar(ops, "conversa", "Textos escritos pela IA")
            self.avisar(f"{len(ops)} textos novos no site.", self.desfazer)
        self._com_ia("Escrevendo os textos", lambda: textos.escrever_site(doc, pedido, **opc), deu, depois)

    @Slot(str, result=bool)
    @protegido
    def conversar(self, instrucao: str):
        instrucao = documento.limpar(instrucao).strip()[:1000]
        if not instrucao or self._doc is None:
            return False
        self.guardar_ja()
        no = operacoes.achar(self._doc, self._alvo)[0] if self._alvo else {}
        trecho = no.get("texto", "") if isinstance(no.get("texto"), str) else ""
        doc, pedido, alvo = self._doc, self._negocio(instrucao, trecho), self._alvo or None
        opc = {"modelo": ajustes.ler(self.con, "gemini_texto"), "chave": chaves.segredo("gemini")}

        def deu(r):
            if r.get("pergunta"):
                self._anotar("ia", r["pergunta"])
                self.avisar(r["pergunta"])
                return
            numero = self.mudar(r["operacoes"], "conversa", r["resumo"])
            self._anotar("ia", r["resumo"], numero)
            self.avisar(r["resumo"], self.desfazer)
        self._com_ia("Pensando na mudança", lambda: textos.conversar(doc, pedido, alvo, **opc), deu)
        self._anotar("usuario", instrucao)

    # ---- previa e foto
    def _html(self, fim: str) -> str:
        if self._doc is None:
            return "<!doctype html><title>Nenhum site aberto</title>" + fim
        amostra = self._site["situacao"] == "rascunho" or projetos.exemplos(self._doc) > 0
        return renderizar(self._doc, amostra, fim, assinatura=self._assinatura)

    def _html_da_amostra(self) -> str:
        return renderizar(self.limpo, True, assinatura=self._assinatura) if self.limpo else "<!doctype html>"

    def iniciar_previa(self) -> Previa:
        if not self._previa:
            self._assinatura = ajustes.ler(self.con, "meu_nome")
            self._previa = Previa(self._html, self.escolhido.emit, imagens.ler, self._html_da_amostra)
        return self._previa

    @Slot()
    def abrir(self) -> None:
        """Chamado pela tela do editor. So aqui o Chromium entra na memoria."""
        self.iniciar_previa()
        if not self._perfil:
            from radar2.telas.site_no_editor import criar_perfil
            self._perfil = criar_perfil(lambda: self._previa.endereco if self._previa else "-", self)

    @Property(str)
    def endereco(self) -> str:
        return self.iniciar_previa().endereco

    @Property(QObject)
    def perfil(self) -> QObject:
        return self._perfil

    @Slot()
    @protegido
    def verPronto(self) -> None:
        navegador.abrir(self.iniciar_previa().endereco + "pronto")

    @Slot()
    def sair(self) -> None:
        self.guardar_ja()

    @Slot()
    def fechar(self) -> None:
        self.guardar_ja()
        if self._previa:
            self._previa.fechar()
            self._previa = None
