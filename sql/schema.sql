-- ==============================================================
-- schema.sql — PostgreSQL table definitions
-- Auto-runs on pipeline start (fully idempotent)
-- ==============================================================

-- ── Amazon Products ───────────────────────────────────────────
CREATE TABLE IF NOT EXISTS products_amazon (
    asin                 VARCHAR(20)   PRIMARY KEY,
    product_name         TEXT,
    category             VARCHAR(100),
    brand                VARCHAR(100),
    price_usd            NUMERIC(10,2),
    rating               NUMERIC(3,1)  CHECK (rating BETWEEN 1.0 AND 5.0),
    review_count         INTEGER       DEFAULT 0,
    is_prime             BOOLEAN,
    discount_pct         NUMERIC(5,4)  DEFAULT 0,
    stock_status         VARCHAR(30),
    price_tier           VARCHAR(20),
    discounted_price_usd NUMERIC(10,2),
    ingested_at          TIMESTAMP     DEFAULT NOW()
);

-- ── Flipkart Products ─────────────────────────────────────────
CREATE TABLE IF NOT EXISTS products_flipkart (
    product_id           VARCHAR(20)   PRIMARY KEY,
    product_name         TEXT,
    category             VARCHAR(100),
    brand                VARCHAR(100),
    retail_price_inr     NUMERIC(12,2),
    discounted_price_inr NUMERIC(12,2),
    discount_pct         NUMERIC(6,2),
    rating               NUMERIC(3,1)  CHECK (rating BETWEEN 1.0 AND 5.0),
    review_count         INTEGER       DEFAULT 0,
    seller               VARCHAR(100),
    in_stock             BOOLEAN,
    savings_inr          NUMERIC(12,2),
    price_tier           VARCHAR(20),
    price_usd_approx     NUMERIC(10,2),
    ingested_at          TIMESTAMP     DEFAULT NOW()
);

-- ── Fashion Products ──────────────────────────────────────────
CREATE TABLE IF NOT EXISTS products_fashion (
    product_id      VARCHAR(20)   PRIMARY KEY,
    product_name    TEXT,
    gender          VARCHAR(20),
    master_category VARCHAR(50),
    article_type    VARCHAR(80),
    base_colour     VARCHAR(50),
    season          VARCHAR(20),
    year            SMALLINT,
    usage           VARCHAR(50),
    price_usd       NUMERIC(10,2),
    brand           VARCHAR(100),
    rating          NUMERIC(3,1)  CHECK (rating BETWEEN 1.0 AND 5.0),
    price_tier      VARCHAR(20),
    gender_group    VARCHAR(20),
    ingested_at     TIMESTAMP     DEFAULT NOW()
);

-- ── ETL Audit Table ───────────────────────────────────────────
CREATE TABLE IF NOT EXISTS etl_runs (
    run_id         VARCHAR(60)   PRIMARY KEY,
    run_at         TIMESTAMP     NOT NULL DEFAULT NOW(),
    status         VARCHAR(20)   CHECK (status IN ('success', 'failed', 'partial')),
    row_counts     JSONB,
    quality_report JSONB,
    duration_sec   NUMERIC(8,2),
    s3_uris        JSONB
);

-- ── Indexes ───────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_amz_category   ON products_amazon(category);
CREATE INDEX IF NOT EXISTS idx_amz_brand      ON products_amazon(brand);
CREATE INDEX IF NOT EXISTS idx_amz_rating     ON products_amazon(rating);
CREATE INDEX IF NOT EXISTS idx_amz_tier       ON products_amazon(price_tier);

CREATE INDEX IF NOT EXISTS idx_fk_category    ON products_flipkart(category);
CREATE INDEX IF NOT EXISTS idx_fk_brand       ON products_flipkart(brand);
CREATE INDEX IF NOT EXISTS idx_fk_tier        ON products_flipkart(price_tier);

CREATE INDEX IF NOT EXISTS idx_fsh_category   ON products_fashion(master_category);
CREATE INDEX IF NOT EXISTS idx_fsh_gender     ON products_fashion(gender);
CREATE INDEX IF NOT EXISTS idx_fsh_article    ON products_fashion(article_type);
CREATE INDEX IF NOT EXISTS idx_fsh_season     ON products_fashion(season);
CREATE INDEX IF NOT EXISTS idx_fsh_tier       ON products_fashion(price_tier);

CREATE INDEX IF NOT EXISTS idx_etl_run_at     ON etl_runs(run_at);
