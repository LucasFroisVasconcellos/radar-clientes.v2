-- Numero de recibo nunca volta: desmarcar um pagamento so carimba o cancelamento e o motivo.
CREATE TABLE recibos (numero INTEGER PRIMARY KEY CHECK (numero > 0), cobranca_id INTEGER NOT NULL REFERENCES cobrancas(id),
  emitido_em TEXT NOT NULL, cancelado_em TEXT, motivo TEXT NOT NULL DEFAULT '') STRICT;
CREATE UNIQUE INDEX idx_recibo_vale ON recibos(cobranca_id) WHERE cancelado_em IS NULL;
