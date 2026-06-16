"""
src/db_loader.py — Load cleaned DataFrames into local PostgreSQL

Tables:
  products_amazon   — cleaned Amazon listings
  products_flipkart — cleaned Flipkart listings
  products_fashion  — cleaned fashion catalog
  etl_runs          — audit trail of every pipeline run

Uses SQLAlchemy + psycopg2 with idempotent upserts.
"""

import json
import logging
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
# pyrefly: ignore [missing-import]
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).parent.parent))
import config

logger = logging.getLogger(__name__)


class DatabaseLoader:

    def __init__(self):
        self.engine = self._connect()
        self._init_schema()

    # ── Connection ────────────────────────────────────────────

    def _connect(self):
        try:
            engine = create_engine(
                config.DATABASE_URL,
                pool_pre_ping=True,
                connect_args={"connect_timeout": 10},
            )
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info(f"🗄️  Connected → PostgreSQL  [{config.DB_HOST}/{config.DB_NAME}]")
            return engine
        except Exception as e:
            logger.error(
                f"  PostgreSQL connection failed: {e}\n"
                f"   Make sure PostgreSQL is running and .env is filled in."
            )
            raise

    # ── Schema ────────────────────────────────────────────────

    def _init_schema(self):
        schema_path = Path(__file__).parent.parent / "sql" / "schema.sql"
        if not schema_path.exists():
            logger.warning("⚠️  sql/schema.sql not found — skipping schema init")
            return
        with self.engine.begin() as conn:
            conn.execute(text(schema_path.read_text()))
        logger.info("✅ Schema ready (tables created if not exist)")

    # ── Upsert ────────────────────────────────────────────────

    def upsert(self, df: pd.DataFrame, table: str, pk: str) -> int:
        """Idempotent INSERT ... ON CONFLICT DO UPDATE."""
        if df.empty:
            logger.warning(f"  ⚠️  Empty DataFrame for '{table}' — skipping")
            return 0

        non_pk   = [c for c in df.columns if c != pk]
        col_list = ", ".join(f'"{c}"' for c in df.columns)
        val_list = ", ".join(f":{c}" for c in df.columns)
        updates  = ", ".join(f'"{c}" = EXCLUDED."{c}"' for c in non_pk)

        sql = f"""
            INSERT INTO {table} ({col_list})
            VALUES ({val_list})
            ON CONFLICT ("{pk}") DO UPDATE SET {updates}
        """
        # Reliably convert every NaN / inf to Python None before sending to psycopg2
        import math
        raw = df.to_dict(orient="records")
        records = []
        for row in raw:
            clean = {}
            for k, v in row.items():
                if v is None:
                    clean[k] = None
                elif isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    clean[k] = None
                elif hasattr(v, 'item'):          # numpy scalar → Python native
                    clean[k] = v.item()
                else:
                    clean[k] = v
            records.append(clean)

        with self.engine.begin() as conn:
            conn.execute(text(sql), records)

        logger.info(f"  ✅ {table:<25} — upserted {len(records):,} rows")
        return len(records)

    # ── Load All ──────────────────────────────────────────────

    def load_all(self, cleaned: dict) -> dict:
        """Load all 3 cleaned datasets into PostgreSQL."""
        logger.info("\n══════ LOAD PHASE ══════")

        table_map = {
            "amazon_products":   ("products_amazon",   "asin"),
            "flipkart_products": ("products_flipkart", "product_id"),
            "fashion_products":  ("products_fashion",  "product_id"),
        }

        counts = {}
        for name, (table, pk) in table_map.items():
            df = cleaned.get(name)
            if df is None:
                continue
            n = self.upsert(df, table, pk)
            counts[table] = n

        logger.info(f"\n✅ Load complete: {counts}")
        return counts

    # ── Audit ─────────────────────────────────────────────────

    def log_run(self, run_id: str, status: str, counts: dict,
                quality: dict, duration: float, s3_uris: dict):
        sql = text("""
            INSERT INTO etl_runs
                (run_id, run_at, status, row_counts, quality_report, duration_sec, s3_uris)
            VALUES
                (:run_id, :run_at, :status, :row_counts, :quality_report, :duration_sec, :s3_uris)
            ON CONFLICT (run_id) DO UPDATE SET
                status       = EXCLUDED.status,
                row_counts   = EXCLUDED.row_counts,
                duration_sec = EXCLUDED.duration_sec
        """)
        with self.engine.begin() as conn:
            conn.execute(sql, {
                "run_id":         run_id,
                "run_at":         datetime.utcnow(),
                "status":         status,
                "row_counts":     json.dumps(counts),
                "quality_report": json.dumps(quality),
                "duration_sec":   round(duration, 2),
                "s3_uris":        json.dumps(s3_uris),
            })
        logger.info(f"📝 Run logged → etl_runs [{run_id}]")

    # ── Summary ───────────────────────────────────────────────

    def fetch_db_summary(self) -> dict:
        """Return row counts and last run info for the dashboard."""
        queries = {
            "amazon_rows":   "SELECT COUNT(*) FROM products_amazon",
            "flipkart_rows": "SELECT COUNT(*) FROM products_flipkart",
            "fashion_rows":  "SELECT COUNT(*) FROM products_fashion",
            "last_run_at":   "SELECT MAX(run_at) FROM etl_runs",
            "total_runs":    "SELECT COUNT(*) FROM etl_runs",
        }
        summary = {}
        with self.engine.connect() as conn:
            for k, q in queries.items():
                try:
                    summary[k] = conn.execute(text(q)).scalar()
                except Exception:
                    summary[k] = None
        return summary


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    loader = DatabaseLoader()
    print("Summary:", loader.fetch_db_summary())
