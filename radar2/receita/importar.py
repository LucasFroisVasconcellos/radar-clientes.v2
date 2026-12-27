"""Carga da Receita: um arquivo por vez, so as cidades dele, e a troca no fim. Parou, continua do ultimo pedaco."""
import difflib
import json
import re
import shutil
import zipfile
import zlib
from contextlib import closing

from radar2 import rede
from radar2.config import pasta_dados, recurso
from radar2.dados import ajustes, datas, db
from radar2.erros import ErroApp
from radar2.receita import baixar, leitura

LOTE = 5_000
LIVRES = 5_000_000_000
MAX_CIDADES = 20
TODAS = "todas"
_ESTAB = ("cnpj", "raiz", "matriz", "fantasia", "situacao", "abertura", "cnae", "uf", "municipio", "logradouro", "numero", "bairro", "cep", "telefone", "email")


def arquivo():
    return pasta_dados() / "receita.db"


def abrir():
    return db.migrar(arquivo(), recurso("dados", "receita"))


def _pasta():
    return pasta_dados() / "receita"


def livre() -> int:
    return shutil.disk_usage(pasta_dados()).free


def _espaco() -> None:
    if livre() < LIVRES:
        raise ErroApp("sem_espaco", "Preciso de 5 GB livres no disco para baixar a base. Libere espaço e tente de novo.")


def pedido(con) -> dict | None:
    r = con.execute("SELECT * FROM pedido").fetchone()
    return {**dict(r), "cidades": json.loads(r["cidades"])} if r else None


def base(con) -> dict | None:
    r = con.execute("SELECT * FROM base").fetchone()
    return {**dict(r), "cidades": json.loads(r["cidades"])} if r else None


def _limpar(con) -> None:
    for tabela in ("pedido", "cargas", "novos_estabelecimentos", "novos_socios"):
        con.execute(f"DELETE FROM {tabela}")  # noqa: S608


def desistir(con) -> None:
    """Joga fora a carga pela metade. A que valia continua valendo."""
    with db.escrita(con):
        _limpar(con)
    shutil.rmtree(_pasta(), ignore_errors=True)


def pedir_carga(con, cidades: list[dict], dono: bool, mes: str, arquivos: dict, agora: str) -> None:
    limpas = list({(c["uf"], c["nome"]): {"uf": c["uf"], "nome": c["nome"], "codigos": []} for c in cidades}.values())
    if not 1 <= len(limpas) <= MAX_CIDADES:
        raise ErroApp("pedido_invalido", f"Escolha de 1 a {MAX_CIDADES} cidades.")
    _espaco()
    desistir(con)
    with db.escrita(con):
        con.execute("INSERT INTO pedido VALUES(1,?,?,?,?)", (mes, json.dumps(limpas, ensure_ascii=False), int(dono), agora))
        con.executemany("INSERT INTO cargas(mes,arquivo,bytes,etag,situacao,atualizado_em) VALUES(?,?,?,?,'baixando',?)", [(mes, n, t, e, agora) for n, (t, e) in arquivos.items()])


def _guardar_cidades(con, cidades) -> None:
    with db.escrita(con):
        con.execute("UPDATE pedido SET cidades=?", (json.dumps(cidades, ensure_ascii=False),))


def _codigos(con, cidades: list[dict]) -> list[dict]:
    """A Receita usa codigo proprio e nao diz a UF. Zero ou mais de um codigo: quem usa escolhe.
    Com nome repetido, a primeira opcao pega todos: a leitura confere a UF de cada empresa e nenhuma se perde."""
    duvidas, nomes = [], {}
    for r in con.execute("SELECT codigo, nome, nome_norm FROM municipios_rf"):
        nomes.setdefault(r["nome_norm"], []).append((r["codigo"], r["nome"]))
    for c in cidades:
        if c["codigos"]:
            continue
        iguais = nomes.get(leitura.norm(c["nome"]), [])
        if len(iguais) == 1:
            c["codigos"] = [iguais[0][0]]
        elif iguais:
            duvidas.append({"uf": c["uf"], "nome": c["nome"], "opcoes": [{"id": TODAS, "nome": "Todas com este nome"}, *({"id": codigo, "nome": f"{nome}, código {codigo}"} for codigo, nome in sorted(iguais))]})
        else:
            perto = difflib.get_close_matches(leitura.norm(c["nome"]), nomes, 6, 0.6)
            duvidas.append({"uf": c["uf"], "nome": c["nome"], "opcoes": [{"id": codigo, "nome": nome} for p in perto for codigo, nome in nomes[p]]})
    return duvidas


def responder(con, uf: str, nome: str, codigo: str) -> None:
    """Ele disse qual e a cidade na lista da Receita. Codigo vazio tira a cidade da carga."""
    p = pedido(con)
    if p is None:
        raise ErroApp("nada_parado", "Não há nada para continuar. Escolha as cidades e baixe a base.")
    if codigo == TODAS:
        codigos = [r[0] for r in con.execute("SELECT codigo FROM municipios_rf WHERE nome_norm=? ORDER BY codigo", (leitura.norm(nome),))]
    else:
        codigos = [r[0] for r in con.execute("SELECT codigo FROM municipios_rf WHERE codigo=?", (codigo,))]
    if codigo and not codigos:
        raise ErroApp("pedido_invalido", "Escolha uma cidade da lista.")
    cidades = [{**c, "codigos": codigos} if (c["uf"], c["nome"]) == (uf, nome) else c for c in p["cidades"]]
    cidades = [c for c in cidades if codigo or (c["uf"], c["nome"]) != (uf, nome)]
    if not cidades:
        desistir(con)
    else:
        _guardar_cidades(con, cidades)


# ---- leitura de cada arquivo: (extrair a linha ou None, gravar o lote)
def _colunas(c, quantas):
    if len(c) != quantas:
        raise ValueError("colunas")


def _leitor(con, tipo: str, p: dict, raizes):
    if tipo in ("Municipios", "Cnaes"):
        def extrair(c):
            _colunas(c, 2)
            if not re.fullmatch(r"\d{4}" if tipo == "Municipios" else r"\d{7}", c[0]):
                raise ValueError("codigo")
            return (c[0], c[1].strip(), leitura.norm(c[1])) if tipo == "Municipios" else (c[0], c[1].strip())
        return extrair, "INSERT OR REPLACE INTO municipios_rf VALUES(?,?,?)" if tipo == "Municipios" else "INSERT OR REPLACE INTO cnaes VALUES(?,?)"
    if tipo == "Estabelecimentos":
        por_uf = {}
        for cidade in p["cidades"]:
            por_uf.setdefault(cidade["uf"], set()).update(cidade["codigos"])

        def extrair(c):
            _colunas(c, leitura.ESTAB)
            e = leitura.estabelecimento(c, c[19], por_uf[c[19]]) if c[19] in por_uf else None
            return (*(e[k] for k in _ESTAB), p["mes"]) if e else None
        return extrair, f"INSERT OR REPLACE INTO novos_estabelecimentos({','.join(_ESTAB)},mes) VALUES({','.join('?' * (len(_ESTAB) + 1))})"  # noqa: S608
    minhas = raizes()
    if tipo == "Empresas":
        def extrair(c):
            _colunas(c, 7)
            return (leitura.nome_sem_documento(c[1]), c[0].upper()) if c[0].upper() in minhas else None
        return extrair, "UPDATE novos_estabelecimentos SET razao=? WHERE raiz=?"
    if tipo == "Simples":
        def extrair(c):
            _colunas(c, 7)
            return (int(c[4] == "S"), c[0].upper()) if c[0].upper() in minhas else None
        return extrair, "UPDATE novos_estabelecimentos SET mei=? WHERE raiz=?"

    def extrair(c):                                        # Socios: a coluna do documento nem e olhada
        _colunas(c, 11)
        nome = leitura.nome_sem_documento(c[2])
        return (c[0].upper(), nome, c[4], leitura.dia(c[5])) if nome and c[0].upper() in minhas else None
    return extrair, "INSERT OR IGNORE INTO novos_socios VALUES(?,?,?,?)"


def _ler(con, nome: str, zipado, p: dict, raizes, passo) -> tuple[int, int]:
    """Direto do zip, sem soltar nada no disco e sem usar o nome que vem dentro dele."""
    extrair, sql = _leitor(con, re.match(r"[A-Za-z]+", nome)[0], p, raizes)
    lote, total, ruins, aceitas = [], 0, 0, 0

    def gravar():
        with db.escrita(con):
            con.executemany(sql, lote)
        lote.clear()
    try:
        with zipfile.ZipFile(zipado) as z:
            dentro = [i for i in z.infolist() if not i.is_dir()]
            if len(dentro) != 1 or dentro[0].file_size > zipado.stat().st_size * 60 + 1_000_000:
                raise zipfile.BadZipFile
            with z.open(dentro[0]) as csv:
                for c in leitura.linhas(csv):
                    total += 1
                    try:
                        item = extrair(c)
                    except ValueError:
                        ruins += 1
                        continue
                    if item:
                        aceitas += 1
                        lote.append(item)
                        if len(lote) >= LOTE:
                            gravar()
                    if total % 200_000 == 0:
                        passo()
    except (zipfile.BadZipFile, zlib.error, EOFError, NotImplementedError, RuntimeError):
        zipado.unlink(missing_ok=True)
        raise ErroApp("arquivo_ruim", "Um arquivo da Receita veio estragado. Aperte Continuar: só ele é baixado de novo.") from None
    gravar()
    if not total or ruins * 100 > total:
        raise ErroApp("carga_ruim", f"O arquivo {nome} da Receita veio com linhas estragadas demais ({ruins} de {total}). Parei, e a base que já estava aqui não mudou. Tente baixar de novo outro dia.")
    return aceitas, ruins


def _trocar(con, p: dict, agora: str) -> None:
    with db.escrita(con):
        rejeitadas = con.execute("SELECT coalesce(sum(rejeitadas),0) FROM cargas").fetchone()[0]
        for tabela in ("estabelecimentos", "socios"):
            con.execute(f"DELETE FROM {tabela}")  # noqa: S608
            con.execute(f"INSERT INTO {tabela} SELECT * FROM novos_{tabela}")  # noqa: S608
        con.execute("INSERT OR REPLACE INTO base VALUES(1,?,?,?,?,?)", (p["mes"], json.dumps(p["cidades"], ensure_ascii=False), p["dono"], rejeitadas, agora))
        _limpar(con)
    shutil.rmtree(_pasta(), ignore_errors=True)


def executar(controle, *, pedir=rede.pedir, agora=db.agora) -> dict:
    """{'perguntar': [...]} se faltou o codigo de alguma cidade; {'pronta': n} quando trocou."""
    with closing(abrir()) as con:
        p = pedido(con)
        if p is None:
            raise ErroApp("nada_parado", "Não há nada para continuar. Escolha as cidades e baixe a base.")
        endereco = ajustes.ler(controle.con, "receita_endereco")
        _pasta().mkdir(exist_ok=True)
        guardadas = []

        def raizes():
            if not guardadas:
                guardadas.append({r[0] for r in con.execute("SELECT DISTINCT raiz FROM novos_estabelecimentos")})
            return guardadas[0]
        try:
            for nome in baixar.necessarios(bool(p["dono"])):
                if nome.startswith("Estab") and not all(c["codigos"] for c in p["cidades"]):
                    duvidas = _codigos(con, p["cidades"])
                    _guardar_cidades(con, p["cidades"])
                    if duvidas:
                        return {"perguntar": duvidas}
                _um(con, controle, p, nome, endereco, raizes, pedir, agora)
        except ErroApp as erro:
            if erro.codigo == "carga_ruim":
                desistir(con)
            raise
        _trocar(con, p, agora())
        return {"pronta": con.execute("SELECT count(*) FROM estabelecimentos").fetchone()[0]}


def _um(con, controle, p, nome, endereco, raizes, pedir, agora) -> None:
    destino = _pasta() / f"{p['mes']}-{nome}"

    def linha():
        return con.execute("SELECT * FROM cargas WHERE arquivo=?", (nome,)).fetchone()

    def marcar(**novos):
        with db.escrita(con):
            con.execute(f"UPDATE cargas SET {','.join(f'{k}=?' for k in novos)}, atualizado_em=? WHERE arquivo=?", (*novos.values(), agora(), nome))  # noqa: S608

    def passo(fase, feito=0):
        antes, total = con.execute("SELECT coalesce(sum(CASE WHEN situacao<>'baixando' THEN bytes END),0), sum(bytes) FROM cargas").fetchone()
        controle.passo({"fase": fase, "arquivo": nome, "feito": antes + feito, "total": total, "mes": p["mes"]})
    if linha()["situacao"] == "lido":
        destino.unlink(missing_ok=True)
        return
    if linha()["situacao"] != "baixado" or not destino.exists():
        marcar(situacao="baixando")
        for ultima in (False, True):
            c = linha()
            try:
                _espaco_para(c["bytes"])
                passo("baixando", destino.stat().st_size if destino.exists() else 0)
                baixar.um(endereco, p["mes"], nome, c["bytes"], c["etag"], destino, lambda feito: passo("baixando", feito), pedir)
                break
            except baixar.Mudou:
                destino.unlink(missing_ok=True)
                novo = baixar.arquivos(endereco, p["mes"], pedir).get(nome)
                if ultima or novo is None:
                    raise ErroApp("receita_mudou", "A Receita está trocando os arquivos agora. Espere um pouco e aperte Continuar.") from None
                marcar(bytes=novo[0], etag=novo[1])
        marcar(situacao="baixado")
    passo("lendo")
    try:
        aceitas, ruins = _ler(con, nome, destino, p, raizes, lambda: passo("lendo"))
    except ErroApp as erro:
        if erro.codigo == "arquivo_ruim":
            marcar(situacao="baixando")
        raise
    marcar(situacao="lido", aceitas=aceitas, rejeitadas=ruins)
    destino.unlink(missing_ok=True)


def _espaco_para(tamanho: int) -> None:
    if livre() < tamanho + 1_000_000_000:
        raise ErroApp("sem_espaco", "O disco está quase cheio. Libere espaço e aperte Continuar.")


def apagar() -> None:
    """So a base publica. As empresas guardadas moram em dados.db (REC7)."""
    shutil.rmtree(_pasta(), ignore_errors=True)
    try:
        for resto in sorted(pasta_dados().glob("receita*.db*"), reverse=True):
            resto.unlink()
    except OSError:
        raise ErroApp("em_uso", "O arquivo da base está em uso. Feche e abra o app, e tente de novo.") from None


def conferir_mes(con_dados, agora: str, pedir=rede.pedir) -> None:
    """Item do relogio, so se ele ligar: uma vez por semana, so a lista de meses. Baixar, so com o ok dele."""
    if not ajustes.ler(con_dados, "receita_semanal") or not arquivo().exists():
        return
    with closing(abrir()) as con:
        visto = con.execute("SELECT mes, conferido_em FROM conferencia").fetchone()
        if base(con) is None or (visto and visto["conferido_em"] > datas.mais_dias(agora, -7)):
            return
        with db.escrita(con):                              # marca antes: servidor fora do ar nao vira um pedido por minuto
            con.execute("INSERT OR REPLACE INTO conferencia VALUES(1,?,?)", (visto["mes"] if visto else "", agora))
        mes = baixar.mais_novo(ajustes.ler(con_dados, "receita_endereco"), bool(base(con)["dono"]), pedir)[0]
        with db.escrita(con):
            con.execute("UPDATE conferencia SET mes=?", (mes,))
