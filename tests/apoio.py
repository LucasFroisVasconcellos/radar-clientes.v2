"""Pecas comuns dos testes. Tudo inventado."""
from radar2.dados import db

N = "2026-12-25T17:00:00Z"
SEGREDO = b"segredo-inventado-para-testes-00"


def inserir(con, tabela, **k):
    return con.execute(f"INSERT INTO {tabela}({','.join(k)}) VALUES({','.join('?' * len(k))})", tuple(k.values())).lastrowid


def empresa(con, **k):
    return inserir(con, "empresas", **{"origem": "manual", "nome": "Padaria Inventada", "no_funil": 1, "telefone_e164": "+5516900000001", "tipo_telefone": "celular", "cidade": "Vila Exemplo", "uf": "SP",
                                       "movimento_em": N, "criado_em": N, "atualizado_em": N, **k})


def banco(tmp_path):
    return db.migrar(tmp_path / "t.db")


def lugar(n=1, **k):
    return {"title": f"Barbearia Exemplo {n}", "address": f"Rua Exemplo, {n} - Centro, Vila Exemplo - SP, 14000-000", "phoneNumber": f"(16) 90000-{n:04}", "category": "Barbearia", "rating": 4.8, "ratingCount": 40,
            "placeId": f"place_inventado_{n}", "cid": str(1000 + n), "latitude": -21.1, "longitude": -47.8, **k}


INVENTADAS = """Odonto Exemplo|Dentista|sem_site|celular|168|4.8|follow_up|Retornar hoje, 15:00|0|250
Auto Mecânica Modelo|Oficina|sem_site|celular|96|4.7|base|||0
Studio Amostra|Salão de beleza|so_rede_social|celular|142|4.9|abordado|Aguarda desde 12/12|0|150
Clínica Fictícia|Fisioterapia|fora_do_ar|celular|80|4.6|agendado|Reunião 28/12, 10:00|0|300
Funilaria Inventada|Oficina|sem_site|celular|61|4.6|base|||0
Pet Banho Exemplo|Pet shop|so_rede_social|celular|88|4.7|abordado|Sem resposta há 9 dias|1|150
Barbearia Exemplo|Barbearia|sem_site|celular|40|4.9|base|||0
Ótica Modelo|Ótica|com_problemas|celular|120|4.6|follow_up|Atrasado desde 23/12|1|250
Estética Amostra|Estética|so_rede_social|celular|52|4.8|abordado|Aguarda desde 14/12|0|250
Elétrica Fictícia|Eletricista|sem_site|celular|22|4.5|base|||0
Psicologia Exemplo|Psicologia|com_problemas|celular|34|5.0|agendado|Ligação 29/12, 14:30|0|250
Marcenaria Modelo|Marcenaria|sem_site|fixo|38|4.7|base|||0
Lavanderia Amostra|Lavanderia|fora_do_ar|fixo|46|4.4|follow_up|Retornar 30/12|0|150
Academia Fictícia|Academia|com_problemas|celular|210|4.5|abordado|Aguarda desde 15/12|0|300
Chaveiro Exemplo|Chaveiro|sem_site|celular|9|4.3|base|||0
Floricultura Modelo|Floricultura|so_rede_social|fixo|44|4.6|base|||0
Contábil Amostra|Contabilidade|com_problemas|fixo|18|4.8|follow_up|Retornar 02/01|0|500
Padaria Inventada|Padaria|sem_site|celular|190|4.6|convertido|Site entregue|0|250
Escola Exemplo|Escola infantil|com_problemas|fixo|30|4.9|agendado|Reunião 05/01, 09:00|0|500"""


def povoar(con):
    """19 empresas inventadas, espalhadas pelas etapas."""
    from radar2.empresas import analise
    prazos = {"abordado": "2026-12-23T13:00:00Z", "follow_up": "2026-12-30T13:00:00Z", "agendado": "2027-01-05T12:00:00Z"}
    for n, linha in enumerate(INVENTADAS.split("\n"), 1):
        nome, ramo, situacao, tipo, avaliacoes, nota, etapa, _passo, _atrasado, valor = linha.split("|")
        e = empresa(con, nome=nome, ramo=ramo, situacao_site=situacao, tipo_telefone=tipo, telefone_e164=f"+55169000000{n:02}" if tipo == "celular" else f"+551630000{n:03}", avaliacoes=int(avaliacoes), nota=float(nota),
                    etapa=etapa, valor_venda_centavos=int(valor) * 100 or None, cidade=("Vila Exemplo", "Porto Modelo")[n % 3 == 0], endereco=f"Rua Exemplo, {n * 10}")
        if etapa in prazos:
            inserir(con, "compromissos", empresa_id=e, tipo="retorno", titulo=f"Retornar: {nome}", inicio=prazos[etapa], criado_em=N)
        analise.recalcular(con, e)
