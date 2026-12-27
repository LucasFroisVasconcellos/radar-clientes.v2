-- Radar do Cliente 2.0: esquema inicial (migration 0001). Testado em SQLite.
-- Dinheiro em centavos (INTEGER). Datas em texto ISO 8601 UTC ('2026-12-25T17:00:00Z'); dia puro 'AAAA-MM-DD' no fuso America/Sao_Paulo.
-- Em toda conexao: PRAGMA foreign_keys=ON; PRAGMA busy_timeout=5000; no arquivo: PRAGMA journal_mode=WAL.

CREATE TABLE schema_migrations (numero INTEGER PRIMARY KEY, nome TEXT NOT NULL, sha256 TEXT NOT NULL, aplicada_em TEXT NOT NULL) STRICT;
CREATE TABLE ajustes (chave TEXT PRIMARY KEY, valor TEXT NOT NULL CHECK (json_valid(valor)), atualizado_em TEXT NOT NULL) STRICT;

CREATE TABLE municipios (
  codigo_ibge TEXT PRIMARY KEY, uf TEXT NOT NULL CHECK (length(uf)=2), nome TEXT NOT NULL, nome_norm TEXT NOT NULL
) STRICT;
CREATE INDEX idx_municipios_nome ON municipios(uf, nome_norm);

CREATE TABLE empresas (
  id INTEGER PRIMARY KEY,
  origem TEXT NOT NULL CHECK (origem IN ('busca','receita','manual','link_google')),
  chave_externa TEXT UNIQUE,                       -- 'g:<place_id|cid>' ou 'r:<cnpj>'; NULL no cadastro manual
  nome TEXT NOT NULL CHECK (length(nome) BETWEEN 1 AND 160),
  categoria TEXT NOT NULL DEFAULT '', ramo TEXT NOT NULL DEFAULT 'geral',
  telefone_e164 TEXT, tipo_telefone TEXT NOT NULL DEFAULT 'nenhum' CHECK (tipo_telefone IN ('celular','fixo','nenhum')),
  endereco TEXT NOT NULL DEFAULT '', bairro TEXT NOT NULL DEFAULT '', cidade TEXT NOT NULL DEFAULT '', uf TEXT NOT NULL DEFAULT '', cep TEXT NOT NULL DEFAULT '',
  site TEXT, rede_social TEXT, link_google TEXT, horarios TEXT CHECK (horarios IS NULL OR json_valid(horarios)),
  nota REAL CHECK (nota IS NULL OR nota BETWEEN 0 AND 5), avaliacoes INTEGER NOT NULL DEFAULT 0 CHECK (avaliacoes >= 0),
  situacao_site TEXT NOT NULL DEFAULT 'desconhecida' CHECK (situacao_site IN
    ('sem_site','so_rede_social','so_plataforma','fora_do_ar','com_problemas','bom','desconhecida')),
  pontuacao INTEGER NOT NULL DEFAULT 0 CHECK (pontuacao BETWEEN 0 AND 100),
  no_funil INTEGER NOT NULL DEFAULT 0 CHECK (no_funil IN (0,1)),
  etapa TEXT NOT NULL DEFAULT 'base' CHECK (etapa IN ('base','abordado','agendado','follow_up','convertido','perdido','nao_contatar')),
  cnpj TEXT CHECK (cnpj IS NULL OR length(cnpj)=14),    -- texto: pode ter letras
  dono_nome TEXT, dono_certeza TEXT CHECK (dono_certeza IS NULL OR dono_certeza IN ('confirmado','provavel','informado')),
  dono_fonte TEXT, dono_em TEXT,
  valor_venda_centavos INTEGER CHECK (valor_venda_centavos IS NULL OR valor_venda_centavos >= 0),
  abordado_em TEXT, respondeu_em TEXT, fechado_em TEXT, movimento_em TEXT NOT NULL,
  versao INTEGER NOT NULL DEFAULT 1, criado_em TEXT NOT NULL, atualizado_em TEXT NOT NULL, excluido_em TEXT
) STRICT;
CREATE INDEX idx_empresas_funil ON empresas(no_funil, etapa, pontuacao DESC) WHERE excluido_em IS NULL;
CREATE INDEX idx_empresas_tel ON empresas(telefone_e164);
CREATE INDEX idx_empresas_mov ON empresas(movimento_em);

CREATE TABLE eventos_empresa (
  id INTEGER PRIMARY KEY, empresa_id INTEGER NOT NULL REFERENCES empresas(id) ON DELETE CASCADE,
  tipo TEXT NOT NULL, de TEXT, para TEXT, criado_em TEXT NOT NULL
) STRICT;
CREATE INDEX idx_eventos ON eventos_empresa(empresa_id, criado_em);

CREATE TABLE notas (
  id INTEGER PRIMARY KEY, empresa_id INTEGER NOT NULL REFERENCES empresas(id) ON DELETE CASCADE,
  texto TEXT NOT NULL CHECK (length(texto) BETWEEN 1 AND 4000), criado_em TEXT NOT NULL, atualizado_em TEXT NOT NULL
) STRICT;

CREATE TABLE analises_site (
  empresa_id INTEGER PRIMARY KEY REFERENCES empresas(id) ON DELETE CASCADE,
  abre TEXT NOT NULL CHECK (abre IN ('sim','nao','nao_deu')), ssl TEXT NOT NULL CHECK (ssl IN ('sim','nao','nao_deu')),
  celular TEXT NOT NULL CHECK (celular IN ('sim','nao','nao_deu')), contato TEXT NOT NULL CHECK (contato IN ('sim','nao','nao_deu')),
  meta TEXT NOT NULL CHECK (meta IN ('sim','nao','nao_deu')), codigo_http INTEGER, motivo TEXT NOT NULL DEFAULT '', analisado_em TEXT NOT NULL
) STRICT;

-- Quem nao pode ser contatado ou ja foi abordado. Sobrevive a exclusao da empresa: so guarda HMAC do telefone.
CREATE TABLE telefones_marcados (
  hmac_telefone TEXT NOT NULL, motivo TEXT NOT NULL CHECK (motivo IN ('nao_contatar','ja_abordado')),
  origem TEXT NOT NULL CHECK (origem IN ('radar_antigo','radar2')), marcado_em TEXT NOT NULL, PRIMARY KEY (hmac_telefone, motivo)
) STRICT;

CREATE TABLE buscas (
  id INTEGER PRIMARY KEY, assinatura TEXT NOT NULL, uf TEXT NOT NULL, cidade TEXT NOT NULL, bairro TEXT NOT NULL DEFAULT '', ramo TEXT NOT NULL,
  quantidade INTEGER NOT NULL, creditos INTEGER NOT NULL DEFAULT 0,
  situacao TEXT NOT NULL CHECK (situacao IN ('rodando','completa','parada','falhou')), criado_em TEXT NOT NULL
) STRICT;
CREATE INDEX idx_buscas_ass ON buscas(assinatura, criado_em DESC);
CREATE TABLE busca_resultados (busca_id INTEGER NOT NULL REFERENCES buscas(id) ON DELETE CASCADE,
  empresa_id INTEGER NOT NULL REFERENCES empresas(id) ON DELETE CASCADE, posicao INTEGER NOT NULL, PRIMARY KEY (busca_id, empresa_id)) STRICT;

CREATE TABLE sites (
  id INTEGER PRIMARY KEY, empresa_id INTEGER REFERENCES empresas(id) ON DELETE CASCADE, nome TEXT NOT NULL,
  modelo TEXT NOT NULL CHECK (modelo IN ('simples','completo','animado','sistema')),
  visual TEXT NOT NULL DEFAULT 'geral', provedor_imagem TEXT NOT NULL CHECK (provedor_imagem IN ('cloudflare','gemini')),
  versao_atual INTEGER NOT NULL DEFAULT 0, situacao TEXT NOT NULL DEFAULT 'rascunho' CHECK (situacao IN ('rascunho','aprovado','entregue')),
  fotos_autorizadas_em TEXT, criado_em TEXT NOT NULL, atualizado_em TEXT NOT NULL
) STRICT;
CREATE TABLE site_versoes (
  site_id INTEGER NOT NULL REFERENCES sites(id) ON DELETE CASCADE, numero INTEGER NOT NULL, pai INTEGER,
  conteudo TEXT NOT NULL CHECK (json_valid(conteudo)), origem TEXT NOT NULL CHECK (origem IN ('geracao','clique','conversa','restauracao')),
  resumo TEXT NOT NULL DEFAULT '', nome TEXT NOT NULL DEFAULT '', criado_em TEXT NOT NULL, PRIMARY KEY (site_id, numero)
) STRICT;
CREATE TABLE imagens (
  sha256 TEXT PRIMARY KEY CHECK (length(sha256)=64), formato TEXT NOT NULL CHECK (formato IN ('webp','png')),
  largura INTEGER NOT NULL, altura INTEGER NOT NULL, bytes INTEGER NOT NULL,
  origem TEXT NOT NULL CHECK (origem IN ('cloudflare','gemini','arquivo','foto_empresa','modelo')), criado_em TEXT NOT NULL
) STRICT;
CREATE TABLE site_imagens (site_id INTEGER NOT NULL REFERENCES sites(id) ON DELETE CASCADE,
  sha256 TEXT NOT NULL REFERENCES imagens(sha256), PRIMARY KEY (site_id, sha256)) STRICT;
CREATE TABLE conversa_site (id INTEGER PRIMARY KEY, site_id INTEGER NOT NULL REFERENCES sites(id) ON DELETE CASCADE,
  autor TEXT NOT NULL CHECK (autor IN ('usuario','ia')), texto TEXT NOT NULL, versao INTEGER, criado_em TEXT NOT NULL) STRICT;
CREATE TABLE modelos_proprios (id INTEGER PRIMARY KEY, nome TEXT NOT NULL UNIQUE, modelo_base TEXT NOT NULL,
  conteudo TEXT NOT NULL CHECK (json_valid(conteudo)), criado_em TEXT NOT NULL) STRICT;
CREATE TABLE amostras (
  id INTEGER PRIMARY KEY, site_id INTEGER NOT NULL REFERENCES sites(id) ON DELETE CASCADE, codigo TEXT NOT NULL UNIQUE,
  versao INTEGER NOT NULL, publicada_em TEXT NOT NULL, expira_em TEXT NOT NULL, retirada_em TEXT, renovacoes INTEGER NOT NULL DEFAULT 0,
  aberturas INTEGER NOT NULL DEFAULT 0, conferida_em TEXT
) STRICT;

CREATE TABLE roteiros (id INTEGER PRIMARY KEY, empresa_id INTEGER REFERENCES empresas(id) ON DELETE CASCADE,
  tipo TEXT NOT NULL CHECK (tipo IN ('ligacao','whatsapp','reuniao')), texto TEXT NOT NULL,
  origem TEXT NOT NULL CHECK (origem IN ('pronto','ia','usuario')), atualizado_em TEXT NOT NULL) STRICT;
CREATE TABLE objecoes (id INTEGER PRIMARY KEY, chave TEXT UNIQUE, titulo TEXT NOT NULL, entender TEXT NOT NULL, responder TEXT NOT NULL,
  provar TEXT NOT NULL, perguntar TEXT NOT NULL, propria INTEGER NOT NULL DEFAULT 0 CHECK (propria IN (0,1)), ordem INTEGER NOT NULL DEFAULT 0) STRICT;

CREATE TABLE compromissos (
  id INTEGER PRIMARY KEY, empresa_id INTEGER REFERENCES empresas(id) ON DELETE CASCADE,
  tipo TEXT NOT NULL CHECK (tipo IN ('reuniao','ligacao','retorno','renovacao','cobranca','outro')), titulo TEXT NOT NULL, detalhe TEXT NOT NULL DEFAULT '',
  inicio TEXT NOT NULL, fim TEXT, situacao TEXT NOT NULL DEFAULT 'aberto' CHECK (situacao IN ('aberto','feito','cancelado')),
  chave_unica TEXT UNIQUE,                          -- ex.: 'retorno:<empresa>:<abordagem>:2'; impede duplicar
  google_id TEXT, google_situacao TEXT NOT NULL DEFAULT 'nao' CHECK (google_situacao IN ('nao','pendente','ok','falhou')), criado_em TEXT NOT NULL
) STRICT;
CREATE INDEX idx_comp_inicio ON compromissos(situacao, inicio);

CREATE TABLE tabela_precos (modelo TEXT PRIMARY KEY, nome TEXT NOT NULL, preco_centavos INTEGER NOT NULL CHECK (preco_centavos >= 0),
  piso_centavos INTEGER NOT NULL CHECK (piso_centavos >= 0), incluso TEXT NOT NULL CHECK (json_valid(incluso)), prazo_dias INTEGER NOT NULL, ajustes INTEGER NOT NULL) STRICT;
CREATE TABLE propostas (id INTEGER PRIMARY KEY, empresa_id INTEGER NOT NULL REFERENCES empresas(id) ON DELETE CASCADE,
  site_id INTEGER REFERENCES sites(id) ON DELETE SET NULL, dados TEXT NOT NULL CHECK (json_valid(dados)), total_centavos INTEGER NOT NULL CHECK (total_centavos > 0),
  validade TEXT NOT NULL, criado_em TEXT NOT NULL) STRICT;

CREATE TABLE contratos_mensais (id INTEGER PRIMARY KEY, empresa_id INTEGER REFERENCES empresas(id) ON DELETE SET NULL, nome_cliente TEXT NOT NULL,
  valor_centavos INTEGER NOT NULL CHECK (valor_centavos > 0), dia INTEGER NOT NULL CHECK (dia BETWEEN 1 AND 28),
  inicio TEXT NOT NULL, encerrado_em TEXT) STRICT;
CREATE TABLE cobrancas (
  id INTEGER PRIMARY KEY, empresa_id INTEGER REFERENCES empresas(id) ON DELETE SET NULL, contrato_id INTEGER REFERENCES contratos_mensais(id) ON DELETE SET NULL,
  nome_cliente TEXT NOT NULL, descricao TEXT NOT NULL, valor_centavos INTEGER NOT NULL CHECK (valor_centavos > 0), vencimento TEXT NOT NULL,
  competencia TEXT, txid TEXT NOT NULL UNIQUE CHECK (length(txid) BETWEEN 1 AND 25), situacao TEXT NOT NULL DEFAULT 'aberta' CHECK (situacao IN ('aberta','paga','cancelada')),
  paga_em TEXT, recibo_numero INTEGER UNIQUE, versao INTEGER NOT NULL DEFAULT 1, criado_em TEXT NOT NULL,
  CHECK ((situacao='paga') = (paga_em IS NOT NULL)), UNIQUE (contrato_id, competencia)
) STRICT;
CREATE INDEX idx_cob ON cobrancas(situacao, vencimento);

CREATE TABLE indicacoes (id INTEGER PRIMARY KEY, quem TEXT NOT NULL, contato TEXT NOT NULL DEFAULT '', empresa_id INTEGER REFERENCES empresas(id) ON DELETE SET NULL,
  tipo TEXT NOT NULL CHECK (tipo IN ('percentual','fixo')), valor INTEGER NOT NULL CHECK (valor >= 0),   -- percentual em centesimos (1000 = 10%), fixo em centavos
  devido_centavos INTEGER, pago_em TEXT, criado_em TEXT NOT NULL) STRICT;
CREATE TABLE sites_entregues (site_id INTEGER PRIMARY KEY REFERENCES sites(id) ON DELETE CASCADE, dominio TEXT NOT NULL DEFAULT '', hospedagem TEXT NOT NULL DEFAULT '',
  renova_dominio TEXT, renova_hospedagem TEXT, entregue_em TEXT NOT NULL) STRICT;
CREATE TABLE metas (mes TEXT NOT NULL, tipo TEXT NOT NULL CHECK (tipo IN ('contatos','reunioes','vendas','faturamento')), alvo INTEGER NOT NULL CHECK (alvo > 0), PRIMARY KEY (mes, tipo)) STRICT;

CREATE TABLE uso_servicos (servico TEXT NOT NULL, dia TEXT NOT NULL, unidades REAL NOT NULL DEFAULT 0, custo_microdolar INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (servico, dia)) STRICT;
CREATE TABLE trabalhos (id INTEGER PRIMARY KEY, tipo TEXT NOT NULL, estado TEXT NOT NULL CHECK (estado IN ('fila','rodando','feito','parado','falhou')),
  progresso TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(progresso)), erro TEXT NOT NULL DEFAULT '', tentativas INTEGER NOT NULL DEFAULT 0, criado_em TEXT NOT NULL, atualizado_em TEXT NOT NULL) STRICT;
CREATE TABLE avisos (chave_unica TEXT PRIMARY KEY, texto TEXT NOT NULL, criado_em TEXT NOT NULL, visto_em TEXT) STRICT;
