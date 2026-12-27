-- receita.db: arquivo separado, descartavel, fora da copia diaria.
CREATE TABLE schema_migrations (numero INTEGER PRIMARY KEY, nome TEXT NOT NULL, sha256 TEXT NOT NULL, aplicada_em TEXT NOT NULL) STRICT;
CREATE TABLE cargas (mes TEXT NOT NULL, arquivo TEXT NOT NULL, bytes INTEGER, etag TEXT NOT NULL DEFAULT '', situacao TEXT NOT NULL CHECK (situacao IN ('baixando','baixado','lido','falhou')),
  aceitas INTEGER NOT NULL DEFAULT 0, rejeitadas INTEGER NOT NULL DEFAULT 0, atualizado_em TEXT NOT NULL, PRIMARY KEY (mes, arquivo)) STRICT;
CREATE TABLE estabelecimentos (cnpj TEXT PRIMARY KEY CHECK (length(cnpj)=14), raiz TEXT NOT NULL, matriz INTEGER NOT NULL, fantasia TEXT NOT NULL, razao TEXT NOT NULL DEFAULT '',
  situacao TEXT NOT NULL, abertura TEXT, cnae TEXT NOT NULL, uf TEXT NOT NULL, municipio TEXT NOT NULL, logradouro TEXT NOT NULL, numero TEXT NOT NULL, bairro TEXT NOT NULL, cep TEXT NOT NULL,
  telefone TEXT, email TEXT, mei INTEGER, mes TEXT NOT NULL) STRICT;
CREATE INDEX idx_est_novos ON estabelecimentos(municipio, uf, abertura DESC);
CREATE INDEX idx_est_tel ON estabelecimentos(telefone);
CREATE INDEX idx_est_raiz ON estabelecimentos(raiz);
CREATE TABLE socios (raiz TEXT NOT NULL, nome TEXT NOT NULL, qualificacao TEXT NOT NULL, entrada TEXT, PRIMARY KEY (raiz, nome, qualificacao)) STRICT;
CREATE TABLE cnaes (codigo TEXT PRIMARY KEY, nome TEXT NOT NULL) STRICT;
CREATE TABLE municipios_rf (codigo TEXT PRIMARY KEY, nome TEXT NOT NULL, nome_norm TEXT NOT NULL) STRICT;
