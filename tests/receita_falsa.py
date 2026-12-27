"""Um servidor da Receita de mentira, com zips pequenos e pessoas inventadas."""
import io
import json
import zipfile

from radar2 import rede
from radar2.receita import baixar

CPF = "52998224725"            # numero de exemplo, valido so na conta


def linha_csv(campos):
    return ";".join('"' + str(c).replace('"', '""') + '"' for c in campos)


def estab(raiz, *, ordem="0001", dv="00", fantasia="", abertura="20261201", cnae="5611203", uf="SP", municipio="7079", rua="XV DE NOVEMBRO", numero="10", cep="13560000", fone="33330001", situacao="02", email="", matriz="1"):
    c = [""] * 30
    c[0], c[1], c[2], c[3], c[4], c[5], c[10], c[11] = raiz, ordem, dv, matriz, fantasia, situacao, abertura, cnae
    c[13], c[14], c[15], c[17], c[18], c[19], c[20], c[21], c[22], c[27] = "RUA", rua, numero, "CENTRO", cep, uf, municipio, "16", fone, email
    return linha_csv(c)


def empresa(raiz, razao):
    return linha_csv([raiz, razao, "2062", "49", "1000,00", "01", ""])


def simples(raiz, mei="N"):
    return linha_csv([raiz, "S", "20260101", "00000000", mei, "20260101", "00000000"])


def socio(raiz, nome, qualificacao="49"):
    return linha_csv([raiz, "2", nome, "***982247**", qualificacao, "20260101", "", "***000000**", "", "00", "4"])


def zipado(linhas, nome="../../K3241.CSV", tamanho_falso=None):
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(nome, ("\r\n".join(linhas) + "\r\n").encode("latin-1"))
    return saida.getvalue()


BASE = {
    "Municipios": [linha_csv(x) for x in (("7079", "SAO CARLOS"), ("8315", "SAO CARLOS DO SUL"), ("6717", "MOGI MIRIM"), ("0740", "TOCOS DO MOJI"))],
    "Cnaes": [linha_csv(x) for x in (("5611203", "Lanchonetes, casas de chá, de sucos e similares"), ("9602501", "Cabeleireiros, manicure e pedicure"))],
    "Estabelecimentos0": [
        estab("11111111", fantasia="LANCHONETE EXEMPLO"),
        estab("12ABC345", ordem="01DE", dv="35", fantasia="BAR; DO ZÉ", numero="55", fone="99990002", abertura="20261115"),
        estab("22222222", cnae="9602501", numero="77", fone="", abertura="20261210"),
        estab("33333333", fantasia=f"MARIA INVENTADA {CPF}", numero="90", fone="99990003", email=f"{CPF}@exemplo.com.br", abertura="20200101"),
        estab("44444444", fantasia="DE SANTA CATARINA", uf="SC", municipio="8315"),
        estab("55555555", fantasia="FECHADA", situacao="08"), estab("66666666", fantasia="DE OUTRA CIDADE", municipio="6717")],
    "Empresas0": [empresa("11111111", "LANCHONETE EXEMPLO LTDA"), empresa("12ABC345", "ZE INVENTADO BAR LTDA"), empresa("22222222", "22.222.222 ANA FICTICIA"), empresa("33333333", f"MARIA INVENTADA {CPF}")],
    "Simples": [simples("22222222", "S"), simples("33333333", "S"), simples("11111111")],
    "Socios0": [socio("11111111", "OUTRO SOCIO INVENTADO", "22"), socio("11111111", "DONA INVENTADA"), socio("12ABC345", "ZE INVENTADO")],
}
VAZIO = {"Estabelecimentos": [estab("99999999", uf="AC", municipio="0100")], "Empresas": [empresa("99999999", "LONGE")], "Socios": [socio("99999999", "LONGE")]}


class Receita:
    """Entende PROPFIND e GET com Range e If-Range. `cair_em`: numero do GET que falha."""
    def __init__(self, meses=("2026-11", "2026-12"), **troca):
        self.arquivos = {}
        for nome in baixar.necessarios(True):
            raiz = nome[:-4]
            linhas = troca.get(raiz) or BASE.get(raiz) or VAZIO[raiz.rstrip("0123456789")]
            self.arquivos[nome] = linhas if isinstance(linhas, bytes) else zipado(linhas)
        self.meses, self.etag, self.pedidos, self.cair_em, self.antes = list(meses), dict.fromkeys(self.arquivos, '"a"'), [], None, None

    @property
    def baixados(self):
        return [(u.rpartition("/")[2], c) for m, u, c in self.pedidos if m == "GET"]

    def __call__(self, metodo, url, *, cabecalhos=None, limite=2_000_000, **_):
        self.pedidos.append((metodo, url, (cabecalhos or {}).get("Range", "")))
        if metodo == "PROPFIND":
            itens = self.arquivos.items() if url.rstrip("/")[-7:] in self.meses else [(m + "/", None) for m in self.meses]
            corpo = "".join(f"<d:response><d:href>/public.php/webdav/{n}</d:href><d:propstat><d:prop>" + (f"<d:getcontentlength>{len(b)}</d:getcontentlength>" if b is not None else "")
                            + f"<d:getetag>{self.etag.get(n, '')}</d:getetag></d:prop></d:propstat></d:response>" for n, b in itens)
            return rede.Resposta(207, {}, f'<?xml version="1.0"?><d:multistatus xmlns:d="DAV:">{corpo}</d:multistatus>'.encode())
        if self.antes:
            self.antes(self, url)
        if self.cair_em is not None and len(self.baixados) >= self.cair_em:
            raise rede.ErroApp("sem_internet")
        nome = url.rpartition("/")[2]
        tudo = self.arquivos[nome]
        if cabecalhos["If-Range"] != self.etag[nome]:
            if len(tudo) > limite:
                raise rede.ErroApp("resposta_grande")
            return rede.Resposta(200, {}, tudo)
        de, ate = (int(x) for x in cabecalhos["Range"].removeprefix("bytes=").split("-"))
        return rede.Resposta(206, {"Content-Range": f"bytes {de}-{ate}/{len(tudo)}"}, tudo[de:ate + 1])


class Controle:
    def __init__(self, con, parar_em=None):
        self.con, self.passos, self.parar_em = con, [], parar_em

    def passo(self, p):
        json.dumps(p)
        self.passos.append(p)
        if self.parar_em and self.parar_em(p):
            raise InterruptedError


def carregar(con, servidor=None, cidades=({"uf": "SP", "nome": "São Carlos"},), dono=True):
    """A carga inteira, do pedido a troca."""
    from contextlib import closing

    from radar2.dados import ajustes
    from radar2.receita import importar
    servidor = servidor or Receita()
    mes, arquivos = baixar.mais_novo(ajustes.ler(con, "receita_endereco"), dono, servidor)
    with closing(importar.abrir()) as r:
        importar.pedir_carga(r, list(cidades), dono, mes, arquivos, "2026-12-25T12:00:00Z")
    return importar.executar(Controle(con), pedir=servidor)
