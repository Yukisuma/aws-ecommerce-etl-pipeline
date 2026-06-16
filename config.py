"""
config.py — Central configuration for the AWS E-Commerce ETL Pipeline
All settings loaded from .env file.
"""

import os
from pathlib import Path
# pyrefly: ignore [missing-import]
from dotenv import load_dotenv

BASE_DIR = Path(__file__).parent
load_dotenv(BASE_DIR / ".env")

# ── AWS ───────────────────────────────────────────────────────
AWS_ACCESS_KEY_ID     = os.getenv("AWS_ACCESS_KEY_ID", "")
AWS_SECRET_ACCESS_KEY = os.getenv("AWS_SECRET_ACCESS_KEY", "")
AWS_REGION            = os.getenv("AWS_REGION", "us-east-1")
S3_BUCKET_NAME        = os.getenv("S3_BUCKET_NAME", "")

# ── PostgreSQL (Local) ────────────────────────────────────────
DB_HOST     = os.getenv("DB_HOST", "localhost")
DB_PORT     = int(os.getenv("DB_PORT", "5432"))
DB_NAME     = os.getenv("DB_NAME", "ecommercedb")
DB_USER     = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")

DATABASE_URL = (
    f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}"
    f"@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# ── Paths ─────────────────────────────────────────────────────
DATASETS_DIR  = BASE_DIR / "datasets"
REPORTS_DIR   = BASE_DIR / "reports"
LOGS_DIR      = BASE_DIR / "logs"
SQL_DIR       = BASE_DIR / "sql"

for _d in [DATASETS_DIR, REPORTS_DIR, LOGS_DIR]:
    _d.mkdir(parents=True, exist_ok=True)

# ── S3 Prefixes ───────────────────────────────────────────────
S3_PREFIX_AMAZON   = "raw/amazon"
S3_PREFIX_FLIPKART = "raw/flipkart"
S3_PREFIX_FASHION  = "raw/fashion"

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")


def validate_config() -> list:
    missing = []
    for key, val in {
        "AWS_ACCESS_KEY_ID":     AWS_ACCESS_KEY_ID,
        "AWS_SECRET_ACCESS_KEY": AWS_SECRET_ACCESS_KEY,
        "S3_BUCKET_NAME":        S3_BUCKET_NAME,
    }.items():
        if not val or val.startswith("your_"):
            missing.append(key)
    return missing
