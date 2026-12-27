"""Faz a pasta `exemplos`: os 4 modelos em cada visual, com empresa inventada e sem IA. Abra exemplos\\index.html."""
from html import escape
from pathlib import Path

from radar2.sites import geracao, pacote
from radar2.sites.documento import MODELOS

RAMOS = {"barbearia": "Barbearia", "salao": "Salão de beleza", "lanchonete": "Lanchonete", "petshop": "Pet shop", "geral": "Oficina mecânica"}
CONTATO = {"whatsapp": "5516900000001", "telefone": "", "endereco": "Rua Exemplo, 10", "cidade": "Vila Exemplo", "instagram": "exemplo", "horarios": [{"dias": "Segunda a sábado", "horas": "9h às 19h"}]}
RESUMO = {"simples": "Capa, serviços, endereço e contato", "completo": "Todas as seções", "animado": "Completo, com movimento forte", "sistema": "Completo, com demonstração de agenda e de pedidos"}
CSS = "body{font:17px/1.5 Segoe UI,sans-serif;margin:40px auto;max-width:1000px;padding:0 20px;color:#14213d}table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #d5dbe6;padding:14px 10px;text-align:left}small{display:block;font-weight:400;color:#55617a}a{color:#1b4fc4;font-weight:600}"


def main(pasta: Path) -> None:
    pasta.mkdir(exist_ok=True)
    linhas = []
    for visual, ramo in RAMOS.items():
        celulas = []
        for n, modelo in enumerate(MODELOS):
            doc = geracao.gerar(geracao.Negocio(f"{ramo} Exemplo", ramo, "Vila Exemplo", "", CONTATO), modelo, visual, 7 + n)
            nome = f"{visual}-{modelo}.html"
            (pasta / nome).write_bytes(pacote.montar(doc).html)
            celulas.append(f'<td><a href="{nome}" target="_blank">Abrir</a></td>')
        linhas.append(f"<tr><th>{escape(ramo)}</th>{''.join(celulas)}</tr>")
    topo = "".join(f"<th>{escape(nome)}<small>{escape(RESUMO[m])}</small></th>" for m, nome in MODELOS.items())
    (pasta / "index.html").write_text(f'<!doctype html><html lang="pt-BR"><meta charset="utf-8"><title>Exemplos de site</title><style>{CSS}</style><h1>Exemplos de site</h1>'
                                      f"<p>Empresas inventadas. Onde há desenho, entram as imagens de IA ou as fotos.</p><table><tr><th></th>{topo}</tr>{''.join(linhas)}</table></html>", encoding="utf-8")


if __name__ == "__main__":
    main(Path(__file__).resolve().parents[1] / "exemplos")
