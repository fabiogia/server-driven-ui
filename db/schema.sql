-- ERP de tecidos (cenário fictício) — SQLite — schema v3
-- Domínios: cadastro de cliente, fornecedor, entrada de mercadoria (NF -> rolos),
-- venda (atacado/varejo por rolo) e contas a receber.
--
-- Regras do negócio (docs/conversas/0007 a 0010):
--   * Cada item da NF de entrada é UM rolo físico. SKU = código do fornecedor + código do item
--     na NF (não se repete: cada rolo tem uma nuance). O sistema gera um código único do rolo.
--   * Descrição = a da NF do fornecedor. Qualidade = texto livre digitado na entrada.
--   * A entrada pode ser editada até a impressão da etiqueta do rolo (trigger abaixo).
--   * Preço de ATACADO informado pelo usuário, por rolo: por kg e por metro, à vista e a prazo.
--     O sistema calcula somente o VAREJO = atacado + 10% (vw_rolo).
--   * Dimensões em INTEIROS: comprimento/largura em cm, peso em g, gramatura em g/m².
--   * Rendimento (m/kg) = 100000 / (gramatura × largura_cm). Sempre calculado (vw_rolo).
--     comprimento_cm = round(peso_g × 10000 / (gramatura × largura_cm))
--     peso_g         = round(comprimento_cm × gramatura × largura_cm / 10000)
--   * Valores monetários em REAL com 2 casas; datas em TEXT ISO-8601.

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------- estrutura comercial
CREATE TABLE filial (
    id          INTEGER PRIMARY KEY,
    nome        TEXT    NOT NULL,
    cidade      TEXT    NOT NULL,
    uf          TEXT    NOT NULL CHECK (length(uf) = 2),
    regiao      TEXT    NOT NULL CHECK (regiao IN ('Norte','Nordeste','Centro-Oeste','Sudeste','Sul'))
);

CREATE TABLE vendedor (
    id          INTEGER PRIMARY KEY,
    nome        TEXT    NOT NULL,
    filial_id   INTEGER NOT NULL REFERENCES filial(id),
    ativo       INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1))
);

CREATE TABLE meta_venda (
    filial_id   INTEGER NOT NULL REFERENCES filial(id),
    ano_mes     TEXT    NOT NULL CHECK (ano_mes GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]'),
    valor_meta  REAL    NOT NULL CHECK (valor_meta >= 0),
    PRIMARY KEY (filial_id, ano_mes)
);

-- ---------------------------------------------------------------- cadastro de cliente
CREATE TABLE cliente (
    id              INTEGER PRIMARY KEY,
    tipo_pessoa     TEXT    NOT NULL CHECK (tipo_pessoa IN ('PF','PJ')),
    nome            TEXT    NOT NULL,
    nome_fantasia   TEXT,
    cpf_cnpj        TEXT    NOT NULL UNIQUE,
    segmento        TEXT    NOT NULL CHECK (segmento IN
                        ('Confecção','Varejo de tecidos','Tapeçaria e decoração','Uniformes','Costureira autônoma','Ateliê')),
    email           TEXT,
    telefone        TEXT,
    cidade          TEXT    NOT NULL,
    uf              TEXT    NOT NULL CHECK (length(uf) = 2),
    limite_credito  REAL    NOT NULL DEFAULT 0 CHECK (limite_credito >= 0),
    data_cadastro   TEXT    NOT NULL,
    ativo           INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0,1))
);

-- ---------------------------------------------------------------- fornecedor e entrada
CREATE TABLE fornecedor (
    id            INTEGER PRIMARY KEY,
    codigo        TEXT    NOT NULL UNIQUE,
    razao_social  TEXT    NOT NULL,
    cnpj          TEXT    NOT NULL UNIQUE,
    cidade        TEXT    NOT NULL,
    uf            TEXT    NOT NULL CHECK (length(uf) = 2)
);

-- Classificação interna (não vem da NF), informada na entrada; usada para análise
CREATE TABLE categoria_tecido (
    id          INTEGER PRIMARY KEY,
    nome        TEXT    NOT NULL UNIQUE
);

CREATE TABLE nf_entrada (
    id             INTEGER PRIMARY KEY,
    fornecedor_id  INTEGER NOT NULL REFERENCES fornecedor(id),
    numero         INTEGER NOT NULL,
    serie          TEXT    NOT NULL DEFAULT '1',
    data_emissao   TEXT    NOT NULL,
    data_entrada   TEXT    NOT NULL,
    valor_total    REAL    NOT NULL,
    UNIQUE (fornecedor_id, numero, serie),
    UNIQUE (id, fornecedor_id)                 -- alvo da FK composta do rolo
);

-- Rolo = item da NF de entrada = SKU. Produto único (dimensões, qualidade e nuance próprias).
CREATE TABLE rolo (
    id                       INTEGER PRIMARY KEY,
    codigo                   TEXT    NOT NULL UNIQUE,   -- gerado pelo sistema (vai na etiqueta)
    nf_entrada_id            INTEGER NOT NULL,
    fornecedor_id            INTEGER NOT NULL,          -- repetido da NF para garantir o SKU único
    sequencia                INTEGER NOT NULL,          -- linha na NF
    codigo_item              TEXT    NOT NULL,          -- código do item na NF do fornecedor
    descricao                TEXT    NOT NULL,          -- descrição da NF do fornecedor
    categoria_id             INTEGER NOT NULL REFERENCES categoria_tecido(id),
    qualidade                TEXT    NOT NULL,          -- texto livre (1A, 2A, LI...)
    unidade_entrada          TEXT    NOT NULL CHECK (unidade_entrada IN ('KG','M')),
    valor_unitario           REAL    NOT NULL CHECK (valor_unitario >= 0),  -- R$/kg ou R$/m na NF
    custo_total              REAL    NOT NULL CHECK (custo_total >= 0),     -- valor do item na NF
    largura_cm               INTEGER NOT NULL CHECK (largura_cm > 0),
    gramatura_g_m2           INTEGER NOT NULL CHECK (gramatura_g_m2 > 0),
    comprimento_inicial_cm   INTEGER NOT NULL CHECK (comprimento_inicial_cm > 0),
    peso_inicial_g           INTEGER NOT NULL CHECK (peso_inicial_g > 0),
    comprimento_saldo_cm     INTEGER NOT NULL CHECK (comprimento_saldo_cm >= 0),
    peso_saldo_g             INTEGER NOT NULL CHECK (peso_saldo_g >= 0),
    -- preço de ATACADO informado pelo usuário
    preco_atacado_kg_vista   REAL    NOT NULL CHECK (preco_atacado_kg_vista >= 0),
    preco_atacado_kg_prazo   REAL    NOT NULL CHECK (preco_atacado_kg_prazo >= 0),
    preco_atacado_m_vista    REAL    NOT NULL CHECK (preco_atacado_m_vista >= 0),
    preco_atacado_m_prazo    REAL    NOT NULL CHECK (preco_atacado_m_prazo >= 0),
    etiqueta_impressa_em     TEXT,                      -- NULL = entrada ainda editável
    UNIQUE (nf_entrada_id, sequencia),
    UNIQUE (fornecedor_id, codigo_item),                -- SKU
    FOREIGN KEY (nf_entrada_id, fornecedor_id) REFERENCES nf_entrada(id, fornecedor_id),
    FOREIGN KEY (fornecedor_id) REFERENCES fornecedor(id)
);

-- Depois de impressa a etiqueta, os dados da entrada ficam travados.
-- (saldo e preços continuam podendo mudar)
CREATE TRIGGER trg_rolo_entrada_travada
BEFORE UPDATE OF codigo, codigo_item, descricao, categoria_id, qualidade, unidade_entrada,
                 valor_unitario, custo_total, largura_cm, gramatura_g_m2,
                 comprimento_inicial_cm, peso_inicial_g
ON rolo
WHEN OLD.etiqueta_impressa_em IS NOT NULL
BEGIN
    SELECT RAISE(ABORT, 'Entrada do rolo não pode ser alterada: etiqueta já impressa');
END;

-- ---------------------------------------------------------------- venda
CREATE TABLE condicao_pagamento (
    id                   INTEGER PRIMARY KEY,
    descricao            TEXT    NOT NULL UNIQUE,
    num_parcelas         INTEGER NOT NULL CHECK (num_parcelas >= 1),
    dias_primeira        INTEGER NOT NULL CHECK (dias_primeira >= 0),
    dias_entre_parcelas  INTEGER NOT NULL CHECK (dias_entre_parcelas >= 0),
    a_prazo              INTEGER NOT NULL CHECK (a_prazo IN (0,1))  -- escolhe preço à vista ou a prazo
);

CREATE TABLE venda (
    id                     INTEGER PRIMARY KEY,
    numero                 TEXT    NOT NULL UNIQUE,
    data_emissao           TEXT    NOT NULL,
    cliente_id             INTEGER NOT NULL REFERENCES cliente(id),
    filial_id              INTEGER NOT NULL REFERENCES filial(id),
    vendedor_id            INTEGER NOT NULL REFERENCES vendedor(id),
    condicao_pagamento_id  INTEGER NOT NULL REFERENCES condicao_pagamento(id),
    forma_cobranca         TEXT    NOT NULL CHECK (forma_cobranca IN ('BOLETO','PIX','CARTAO','DINHEIRO')),
    status                 TEXT    NOT NULL CHECK (status IN ('FATURADA','CANCELADA')),
    valor_bruto            REAL    NOT NULL,
    valor_desconto         REAL    NOT NULL DEFAULT 0,
    valor_total            REAL    NOT NULL
);

-- Um item = um corte (varejo) ou tudo o que resta (atacado) de UM rolo escolhido pelo cliente.
-- O corte é medido e pesado: as duas medidas são gravadas e abatidas do rolo.
-- Em venda CANCELADA (cancelada antes do corte) as medidas são as pedidas e nada é abatido.
-- Cobrança pela unidade de venda: comprimento_cm/100 (M) ou peso_g/1000 (KG).
CREATE TABLE venda_item (
    id              INTEGER PRIMARY KEY,
    venda_id        INTEGER NOT NULL REFERENCES venda(id),
    sequencia       INTEGER NOT NULL,
    rolo_id         INTEGER NOT NULL REFERENCES rolo(id),
    modalidade      TEXT    NOT NULL CHECK (modalidade IN ('ATACADO','VAREJO')),
    unidade_venda   TEXT    NOT NULL CHECK (unidade_venda IN ('KG','M')),
    comprimento_cm  INTEGER NOT NULL CHECK (comprimento_cm > 0),
    peso_g          INTEGER NOT NULL CHECK (peso_g > 0),
    preco_unitario  REAL    NOT NULL CHECK (preco_unitario >= 0),  -- do rolo; varejo já com +10%
    valor_desconto  REAL    NOT NULL DEFAULT 0,
    valor_total     REAL    NOT NULL,
    custo_total     REAL    NOT NULL CHECK (custo_total >= 0),     -- proporcional ao peso
    UNIQUE (venda_id, sequencia)
);

-- ---------------------------------------------------------------- contas a receber (mínimo)
CREATE TABLE titulo_receber (
    id               INTEGER PRIMARY KEY,
    venda_id         INTEGER NOT NULL REFERENCES venda(id),
    cliente_id       INTEGER NOT NULL REFERENCES cliente(id),
    parcela          INTEGER NOT NULL,
    total_parcelas   INTEGER NOT NULL,
    data_emissao     TEXT    NOT NULL,
    data_vencimento  TEXT    NOT NULL,
    valor_original   REAL    NOT NULL CHECK (valor_original > 0),
    valor_recebido   REAL    NOT NULL DEFAULT 0,
    status           TEXT    NOT NULL CHECK (status IN ('ABERTO','PARCIAL','PAGO','CANCELADO')),
    UNIQUE (venda_id, parcela)
);

CREATE TABLE recebimento (
    id               INTEGER PRIMARY KEY,
    titulo_id        INTEGER NOT NULL REFERENCES titulo_receber(id),
    data_pagamento   TEXT    NOT NULL,
    valor_pago       REAL    NOT NULL CHECK (valor_pago > 0),
    valor_juros      REAL    NOT NULL DEFAULT 0
);

-- ---------------------------------------------------------------- visões
-- Rolo com os valores CALCULADOS pelo sistema: rendimento, varejo (+10%) e situação.
-- Varejo em centavos inteiros, meio-para-cima: (centavos × 11 + 5) / 10.
-- Evita o erro de ponto flutuante (38,75 × 1,10 = 42,6249999… ≠ 42,63).
CREATE VIEW vw_rolo AS
SELECT r.*,
       f.codigo || '-' || r.codigo_item                       AS sku,
       ROUND(100000.0 / (r.gramatura_g_m2 * r.largura_cm), 3)  AS rendimento_m_kg,
       ((CAST(ROUND(r.preco_atacado_kg_vista * 100) AS INTEGER) * 11 + 5) / 10) / 100.0 AS preco_varejo_kg_vista,
       ((CAST(ROUND(r.preco_atacado_kg_prazo * 100) AS INTEGER) * 11 + 5) / 10) / 100.0 AS preco_varejo_kg_prazo,
       ((CAST(ROUND(r.preco_atacado_m_vista  * 100) AS INTEGER) * 11 + 5) / 10) / 100.0 AS preco_varejo_m_vista,
       ((CAST(ROUND(r.preco_atacado_m_prazo  * 100) AS INTEGER) * 11 + 5) / 10) / 100.0 AS preco_varejo_m_prazo,
       CASE WHEN r.peso_saldo_g = 0 THEN 'ESGOTADO'
            WHEN r.peso_saldo_g = r.peso_inicial_g THEN 'INTEIRO'
            ELSE 'CORTADO' END                                 AS situacao
FROM rolo r
JOIN fornecedor f ON f.id = r.fornecedor_id;

CREATE INDEX ix_venda_data      ON venda(data_emissao);
CREATE INDEX ix_venda_cliente   ON venda(cliente_id);
CREATE INDEX ix_venda_filial    ON venda(filial_id);
CREATE INDEX ix_item_venda      ON venda_item(venda_id);
CREATE INDEX ix_item_rolo       ON venda_item(rolo_id);
CREATE INDEX ix_rolo_nf         ON rolo(nf_entrada_id);
CREATE INDEX ix_rolo_grupo      ON rolo(descricao, qualidade);
CREATE INDEX ix_titulo_venc     ON titulo_receber(data_vencimento);
CREATE INDEX ix_titulo_cliente  ON titulo_receber(cliente_id);
CREATE INDEX ix_receb_titulo    ON recebimento(titulo_id);
