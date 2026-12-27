"""Quem e o dono: cruza a ficha com a base da Receita. Sem certeza, escreve 'provavel'; no empate, quem usa escolhe (B7)."""
import re
import threading
import time

from radar2 import rede
from radar2.dados import db
from radar2.dados.textos import limpar, normal, parecido
from radar2.erros import ErroApp
from radar2.receita import importar, leitura, recentes

CNPJA = "https://api.cnpja.com/v2/establishments/"
CONTADOR = 5                       # telefone em mais CNPJs que isto e o do contador
PROVAVEL = 45
ESPERA = 12.0
_RUA = re.compile(r"^\s*(.+?),\s*(?:n[ºo°.]*\s*)?(\d+)\b", re.IGNORECASE)
_TIPOS = {"r", "rua", "av", "avenida", "al", "alameda", "tv", "travessa", "pc", "pca", "praca", "rod", "rodovia", "est", "estrada", "lgo", "largo", "de", "da", "do", "das", "dos", "e"}
_ADMIN = ("49", "05", "65", "50", "16", "10", "22")   # administrador, titular, empresario, presidente, diretor, socio
_trava, _ultima = threading.Lock(), [0.0]


def _rua(texto: str) -> str:
    return " ".join(p for p in re.findall(r"[a-z0-9]+", normal(texto)) if p not in _TIPOS)


def _numero(texto: str) -> str:
    return (re.sub(r"\D", "", texto or "")).lstrip("0")


def pontuar(e: dict, c: dict, repetido: int) -> tuple[int, bool]:
    """(pontos, confirmado). `repetido`: em quantos CNPJs esse telefone aparece."""
    fone = bool(e["telefone_e164"]) and e["telefone_e164"] == c["telefone"] and repetido <= CONTADOR
    achado = _RUA.match(e["endereco"] or "")
    lugar = bool(achado and _numero(achado[2]) and _numero(achado[2]) == _numero(c["numero"]) and _rua(achado[1]) and _rua(achado[1]) == _rua(c["logradouro"]))
    nome = max(parecido(e["nome"], c["fantasia"]), parecido(e["nome"], c["razao"])) >= 0.85
    cep = re.sub(r"\D", "", e["cep"] or "")
    return 60 * fone + 30 * lugar + 25 * nome + 10 * bool(cep and cep == c["cep"]), fone and lugar


def donos(con_r, c: dict) -> str:
    """Os socios, com quem administra na frente. No MEI, a razao social, que e o nome da pessoa (B8)."""
    if c["mei"]:
        return limpar(leitura.nome_sem_documento(c["razao"]), 160)
    socios = sorted(con_r.execute("SELECT nome, qualificacao FROM socios WHERE raiz=?", (c["raiz"],)), key=lambda s: (_ADMIN.index(s[1]) if s[1] in _ADMIN else 99, s[0]))
    return limpar(", ".join(dict.fromkeys(s[0] for s in socios[:3])), 160)


def candidatas(con_r, e: dict) -> list[dict]:
    """So quem pode chegar aos 45 pontos: mesmo telefone, ou mesmo numero na mesma cidade. Da mais provavel para a menos."""
    base = importar.base(con_r)
    codigos = [codigo for c in base["cidades"] if (c["uf"], leitura.norm(c["nome"])) == (e["uf"], leitura.norm(e["cidade"])) for codigo in c["codigos"]] if base else []
    achado = _RUA.match(e["endereco"] or "")
    linhas = {}
    if e["cnpj"]:
        linhas = {r["cnpj"]: dict(r) for r in con_r.execute("SELECT * FROM estabelecimentos WHERE cnpj=?", (e["cnpj"],))}
    if not linhas:
        if e["telefone_e164"]:
            linhas |= {r["cnpj"]: dict(r) for r in con_r.execute("SELECT * FROM estabelecimentos WHERE telefone=? LIMIT 200", (e["telefone_e164"],))}
        if achado and codigos:
            linhas |= {r["cnpj"]: dict(r) for r in con_r.execute(f"SELECT * FROM estabelecimentos WHERE uf=? AND municipio IN ({','.join('?' * len(codigos))}) AND numero=? LIMIT 5000", (e["uf"], *codigos, _numero(achado[2])))}  # noqa: S608
    repetido = con_r.execute("SELECT count(*) FROM estabelecimentos WHERE telefone=?", (e["telefone_e164"],)).fetchone()[0]
    boas = []
    for c in linhas.values():
        pontos, certo = pontuar(e, c, repetido)
        if pontos >= PROVAVEL or c["cnpj"] == e["cnpj"]:
            boas.append({"cnpj": c["cnpj"], "nome": recentes.nome(c), "endereco": recentes.endereco(c), "dono": donos(con_r, c), "pontos": pontos, "certeza": "confirmado" if certo else "provavel"})
    return sorted(boas, key=lambda c: (-c["pontos"], c["cnpj"]))


def _empresa(con, ident: int) -> dict:
    e = con.execute("SELECT * FROM empresas WHERE id=? AND excluido_em IS NULL", (ident,)).fetchone()
    if e is None:
        raise ErroApp("nao_achei", "Essa empresa não está mais aqui.")
    return dict(e)


def _gravar(con, ident: int, nome: str, certeza: str, fonte: str, cnpj: str | None, agora: str) -> None:
    with db.escrita(con):
        con.execute("UPDATE empresas SET dono_nome=?, dono_certeza=?, dono_fonte=?, dono_em=?, cnpj=coalesce(?,cnpj), atualizado_em=? WHERE id=?", (nome, certeza, fonte, agora, cnpj, agora, ident))


def procurar(con, con_r, ident: int, agora: str) -> dict:
    """{'situacao': achou | empate | sem_nome | nada, 'candidatas': [...]}. `con_r` None = ele ainda nao baixou a base."""
    e = _empresa(con, ident)
    if e["dono_certeza"] == "informado":
        raise ErroApp("ja_informado", "Você já digitou o nome do dono. Apague o nome para procurar de novo.")
    achadas = candidatas(con_r, e) if con_r is not None else []
    if not achadas:
        return {"situacao": "nada", "candidatas": []}
    if len(achadas) > 1 and achadas[0]["pontos"] == achadas[1]["pontos"]:       # REC6: o app nunca desempata
        return {"situacao": "empate", "candidatas": [c for c in achadas if c["pontos"] == achadas[0]["pontos"]][:20]}
    return {"situacao": _aceitar(con, con_r, ident, achadas[0], agora), "candidatas": achadas[:1]}


def _aceitar(con, con_r, ident, c, agora) -> str:
    if not c["dono"]:
        return "sem_nome"
    _gravar(con, ident, c["dono"], c["certeza"], f"Receita, {recentes.ate(importar.base(con_r)['mes'])}", c["cnpj"], agora)
    return "achou"


def escolher(con, con_r, ident: int, cnpj: str, agora: str) -> str:
    """No empate ele diz qual e. O selo continua o que os sinais provam."""
    c = next((c for c in candidatas(con_r, _empresa(con, ident)) if c["cnpj"] == cnpj), None)
    if c is None:
        raise ErroApp("nao_achei", "Essa empresa não está mais na base.")
    return _aceitar(con, con_r, ident, c, agora)


def informar(con, ident: int, nome: str, agora: str) -> None:
    """O nome que ele mesmo descobriu. Vazio apaga."""
    _empresa(con, ident)
    nome = limpar(leitura.sem_cpf(nome if isinstance(nome, str) else ""), 160)
    if nome:
        _gravar(con, ident, nome, "informado", "você", None, agora)
    else:
        with db.escrita(con):
            con.execute("UPDATE empresas SET dono_nome=NULL, dono_certeza=NULL, dono_fonte=NULL, dono_em=NULL, atualizado_em=? WHERE id=?", (agora, ident))


def cnpj_valido(texto: str) -> str | None:
    """Com letras tambem (REC5). Confere os dois digitos."""
    c = re.sub(r"[^0-9A-Za-z]", "", texto or "").upper()
    if not leitura.CNPJ.fullmatch(c) or len(set(c)) == 1:
        return None
    for fim in (12, 13):
        resto = sum((ord(x) - 48) * (2 + (fim - 1 - i) % 8) for i, x in enumerate(c[:fim])) % 11
        if int(c[fim]) != (0 if resto < 2 else 11 - resto):
            return None
    return c


def na_cnpja(cnpj: str, pedir=rede.pedir, dormir=time.sleep, relogio=time.monotonic) -> dict:
    """{'nome','fantasia','razao',...} no formato de uma linha da base. So sai o CNPJ. Um pedido a cada 12 s."""
    with _trava:
        falta = _ultima[0] + ESPERA - relogio()
        if _ultima[0] and falta > 0:
            dormir(falta)
        try:
            dados = pedir("GET", CNPJA + cnpj, cabecalhos={"Accept": "application/json"}, dormir=lambda s: dormir(max(s, ESPERA))).json()
        except ErroApp as erro:
            if erro.codigo == "pedido_recusado":
                raise ErroApp("nao_achei", "A consulta pública não achou esse CNPJ.") from None
            if erro.codigo == "chave_recusada":
                raise ErroApp("servico_fora", "A consulta pública de CNPJ recusou o pedido. Tente mais tarde.") from None
            raise
        finally:
            _ultima[0] = relogio()
    empresa = dados.get("company")
    socios = empresa.get("partners") if isinstance(empresa, dict) else None
    if not isinstance(empresa, dict) or not isinstance(socios, list | None):
        raise ErroApp("resposta_ruim")
    nomes = []
    for s in (socios or [])[:50]:
        pessoa = s.get("person") if isinstance(s, dict) and isinstance(s.get("person"), dict) else s
        nome = limpar(leitura.sem_cpf(str(pessoa.get("name") or "")), 160) if isinstance(pessoa, dict) else ""
        if nome:
            nomes.append(nome)
    simei = empresa.get("simei") if isinstance(empresa.get("simei"), dict) else {}
    if not nomes and simei.get("optant") is True:
        nomes = [limpar(leitura.nome_sem_documento(str(empresa.get("name") or "")), 160)]
    return {"dono": limpar(", ".join(dict.fromkeys(n for n in nomes[:3] if n)), 160)}


def pela_cnpja(con, ident: int, cnpj: str, agora: str, pedir=rede.pedir, **extra) -> str:
    """CNPJ conhecido e fora da base. Sem telefone e endereco para comparar, o selo e 'provavel'."""
    certo = cnpj_valido(cnpj)
    if certo is None:
        raise ErroApp("campo_invalido", "Esse CNPJ não vale. Confira os 14 números ou letras.")
    _empresa(con, ident)
    nome = na_cnpja(certo, pedir, **extra)["dono"]
    if not nome:
        return "sem_nome"
    _gravar(con, ident, nome, "provavel", "CNPJá, consulta pública", certo, agora)
    return "achou"
