"""Poe uma empresa e um site inventados na pasta de RADAR2_DADOS. So para `provar.ps1`; recusa a pasta de verdade."""
import os
import sys

from radar2.config import pasta_dados
from radar2.dados import db
from radar2.sites import projetos

if not os.environ.get("RADAR2_DADOS"):
    sys.exit("falta RADAR2_DADOS: a prova nunca usa os dados de verdade")
con = db.migrar(pasta_dados() / "dados.db")
if not con.execute("SELECT 1 FROM sites").fetchone():
    agora = db.agora()
    empresa = con.execute("INSERT INTO empresas(origem,nome,ramo,no_funil,telefone_e164,tipo_telefone,cidade,uf,endereco,movimento_em,criado_em,atualizado_em) VALUES('manual','Barbearia Exemplo','Barbearia',1,'+5516900000001','celular','Vila Exemplo','SP','Rua Exemplo, 10',?,?,?)", (agora,) * 3).lastrowid
    projetos.criar(con, empresa, "completo", "barbearia", "cloudflare", agora)
con.close()
