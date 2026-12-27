"""Chaves dos servicos (D4): formato, guardar, testar pela chamada mais barata e apagar. O valor nunca volta para a tela."""
import json
import re

from radar2 import rede, segredos
from radar2.erros import ErroApp
from radar2.vendas import pix


def _campo(ident, nome, dica="", segredo=False):
    return {"id": ident, "nome": nome, "dica": dica, "segredo": segredo}


SERVICOS = {
    "serper": {"nome": "Serper", "paraQue": "Procura as empresas no Google.", "ondePegar": "Em serper.dev, crie a conta e copie a chave em API Key.",
               "campos": [_campo("chave", "Chave", segredo=True)]},
    "gemini": {"nome": "Gemini", "paraQue": "Escreve os textos dos sites e, se você quiser, faz imagens.", "ondePegar": "Em aistudio.google.com, entre em Get API key e crie uma chave.",
               "campos": [_campo("chave", "Chave", segredo=True)]},
    "cloudflare": {"nome": "Cloudflare", "paraQue": "Põe a amostra no ar e faz imagens.", "ondePegar": "Em dash.cloudflare.com. O token precisa de Workers KV Storage: Edit e Workers AI: Read, só na sua conta.",
                   "campos": [_campo("conta", "Número da conta", "32 letras e números"), _campo("token", "Token", segredo=True), _campo("kv", "Número do KV", "32 letras e números")]},
    "pix": {"nome": "Pix", "paraQue": "Faz o QR Code e o copia e cola das suas cobranças.", "ondePegar": "É a chave Pix da sua conta no banco. Fica só neste computador.",
            "campos": [_campo("tipo", "Tipo da chave"), _campo("chave", "Chave Pix", segredo=True), _campo("nome", "Seu nome", "Como está no banco"), _campo("cidade", "Sua cidade")]},
    "google": {"nome": "Google Agenda", "paraQue": "Copia os retornos para a sua agenda.", "ondePegar": "Em console.cloud.google.com, numa credencial do tipo App para computador.", "campos": []},
}
TIPOS_PIX = {"cpf": "CPF", "cnpj": "CNPJ", "telefone": "Celular", "email": "E-mail", "aleatoria": "Aleatória"}
_GUARDADOS = {"serper": {"chave": "serper"}, "gemini": {"chave": "gemini"},
              "cloudflare": {"conta": "cloudflare_conta", "token": "cloudflare_token", "kv": "cloudflare_kv"}}
_SEGREDOS = {**{s: set(c.values()) for s, c in _GUARDADOS.items()}, "pix": {"pix"}, "google": {"google"}}
_VISIVEL, _HEX = re.compile(r"[!-~]{10,400}"), re.compile(r"[0-9a-fA-F]{32}")


def _invalida(texto):
    return ErroApp("chave_invalida", texto)


def _conferir_pix(limpos):
    if limpos["tipo"] not in TIPOS_PIX:
        raise _invalida("Escolha o tipo da chave Pix.") from None
    try:
        limpos["chave"] = pix.normalizar_chave(limpos["tipo"], limpos["chave"])
    except ValueError:
        raise _invalida("A chave Pix não combina com o tipo escolhido. Confira e digite de novo.") from None
    for campo, limite, nome in (("nome", 25, "Seu nome"), ("cidade", 15, "Sua cidade")):
        if not 1 <= len(limpos[campo]) <= limite:
            raise _invalida(f"{nome}: use de 1 a {limite} letras, que é o limite do Pix.") from None
    try:
        pix.copia_e_cola(limpos["chave"], limpos["nome"], limpos["cidade"], None)
    except ValueError:
        raise _invalida("Seu nome e sua cidade precisam ter letras ou números.") from None


def guardar(servico: str, campos: dict) -> None:
    if servico not in SERVICOS or not SERVICOS[servico]["campos"]:
        raise _invalida("Este serviço não recebe chave aqui.")
    esperados = {c["id"]: c["nome"] for c in SERVICOS[servico]["campos"]}
    if set(campos) != set(esperados) or not all(isinstance(v, str) for v in campos.values()):
        raise _invalida("Preencha todos os campos.")
    limpos = {nome: valor.strip() for nome, valor in campos.items()}
    if servico == "pix":
        _conferir_pix(limpos)
        segredos.gravar({"pix": json.dumps(limpos, ensure_ascii=False)}, None)
        return
    for campo, valor in limpos.items():
        if campo in {"conta", "kv"}:
            if not _HEX.fullmatch(valor):
                raise _invalida(f"{esperados[campo]}: são 32 letras e números. Copie de novo da Cloudflare.")
        elif not _VISIVEL.fullmatch(valor):
            raise _invalida(f"{esperados[campo]}: precisa ter de 10 a 400 caracteres, sem espaço. Copie de novo.")
    segredos.gravar({_GUARDADOS[servico][c]: v for c, v in limpos.items()}, None)


def situacao() -> set[str]:
    tem = segredos.configurados()
    return {servico for servico, nomes in _SEGREDOS.items() if nomes <= tem}


def apagar(servico: str) -> None:
    if servico not in _SEGREDOS:
        raise _invalida("Serviço desconhecido.")
    segredos.apagar(_SEGREDOS[servico])


def segredo(nome: str) -> str:
    valor = segredos.ler().get(nome)
    if not valor:
        servico = next((SERVICOS[s]["nome"] for s, nomes in _SEGREDOS.items() if nome in nomes), nome)
        raise ErroApp("falta_chave", f"Falta configurar {servico}. Abra Ajustes, aba Chaves.")
    return valor


def ler_pix() -> dict | None:
    guardado = segredos.ler().get("pix")
    return json.loads(guardado) if guardado else None


def _estranha():
    return ErroApp("resposta_ruim", "O serviço respondeu de um jeito que não conheço. Tente mais tarde.")


def _testar_serper(pedir):
    saldo = pedir("GET", "https://google.serper.dev/account", cabecalhos={"X-API-KEY": segredo("serper")}).json().get("balance")
    if type(saldo) is not int or saldo < 0:
        raise _estranha()
    return f"Funciona. Restam {saldo:,} buscas.".replace(",", ".")


def _testar_gemini(pedir):
    resposta = pedir("GET", "https://generativelanguage.googleapis.com/v1beta/models?pageSize=1", cabecalhos={"x-goog-api-key": segredo("gemini")})
    if not isinstance(resposta.json().get("models"), list):
        raise _estranha()
    return "Funciona. O teste não gastou nada."


def _testar_cloudflare(pedir):
    conta, token, kv = (segredo(f"cloudflare_{n}") for n in ("conta", "token", "kv"))
    base = f"https://api.cloudflare.com/client/v4/accounts/{conta}"
    for caminho, permissao in ((f"/storage/kv/namespaces/{kv}/keys?limit=10", "Workers KV Storage: Edit"), ("/ai/models/search?per_page=1", "Workers AI: Read")):
        try:
            resposta = pedir("GET", base + caminho, cabecalhos={"Authorization": f"Bearer {token}"})
        except ErroApp as erro:
            if erro.codigo not in {"chave_recusada", "pedido_recusado"}:
                raise
            raise ErroApp(erro.codigo, f"A Cloudflare recusou. Confira os números e se o token tem a permissão {permissao}.") from None
        if resposta.json().get("success") is not True:
            raise _estranha()
    return "Funciona. O token lê o KV e as imagens."


def testar(servico: str, pedir=rede.pedir) -> str:
    """A chamada mais barata, sem gastar. A chave vai sempre em cabecalho, nunca na URL."""
    if servico == "pix":
        if ler_pix() is None:
            segredo("pix")
        return "Formato certo. Falta o Pix de teste, na tela Cobranças."
    if servico == "google":
        raise ErroApp("falta_chave", "Para testar o Google, entre na conta: Ajustes, aba Chaves, Entrar no Google.")
    testes = {"serper": _testar_serper, "gemini": _testar_gemini, "cloudflare": _testar_cloudflare}
    if servico not in testes:
        raise _invalida("Serviço desconhecido.")
    return testes[servico](pedir)
