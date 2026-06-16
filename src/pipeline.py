"""
src/pipeline.py — Main ETL orchestrator

Full flow:
  1. Validate AWS + DB config
  2. Generate CSV datasets (Amazon, Flipkart, Fashion)
  3. Upload CSVs → AWS S3  (real cloud!)
  4. Read CSVs back from S3 → pandas DataFrames
  5. Transform + clean each dataset
  6. Load cleaned data → local PostgreSQL
  7. Log run to etl_runs audit table
  8. Write JSON report for dashboard
  9. Print summary

Usage:
    python src/pipeline.py
    python src/pipeline.py --skip-generate
    python src/pipeline.py --dry-run
"""

import argparse
import json
import logging
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

# ── Logging setup ─────────────────────────────────────────────
BASE_DIR = Path(__file__).parent.parent
LOG_FILE = BASE_DIR / "logs" / "pipeline.log"
LOG_FILE.parent.mkdir(exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(str(LOG_FILE), encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)

sys.path.insert(0, str(BASE_DIR))
import config
from src.generate_datasets import generate_all
from src.s3_client         import S3Client
from src.transform         import transform_all
from src.db_loader         import DatabaseLoader


BANNER = """
╔══════════════════════════════════════════════════════════╗
║    AWS E-Commerce ETL Pipeline  🚀                      ║
║    Amazon · Flipkart · Fashion  →  S3  →  PostgreSQL    ║
╚══════════════════════════════════════════════════════════╝
"""

def step(n: int, title: str):
    logger.info(f"\n{'─'*56}")
    logger.info(f"  [{n}] {title}")
    logger.info(f"{'─'*56}")


def run(skip_generate=False, dry_run=False):
    print(BANNER)
    run_id   = f"ETL-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6].upper()}"
    start    = time.time()
    s3_uris  = {}
    counts   = {}
    quality  = {}
    status   = "failed"

    logger.info(f"🆔 Run ID : {run_id}")
    logger.info(f"📅 Started: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

    # ── 0. Validate config ────────────────────────────────────
    step(0, "Validate Configuration")
    missing = config.validate_config()
    if missing:
        logger.error(
            "❌ Missing config values — please fill in your .env file:\n"
            + "\n".join(f"   • {k}" for k in missing)
        )
        sys.exit(1)
    logger.info(f"✅ Config OK  (AWS region: {config.AWS_REGION}, bucket: {config.S3_BUCKET_NAME})")

    try:
        # ── 1. Generate datasets ──────────────────────────────
        step(1, "Generate CSV Datasets")
        existing = list(config.DATASETS_DIR.glob("*.csv"))
        if skip_generate and len(existing) >= 3:
            logger.info(f"⏭️  Skipping generation ({len(existing)} CSVs already exist)")
        else:
            generate_all()

        # ── 2. Upload to S3 ───────────────────────────────────
        step(2, "Upload CSVs → AWS S3")
        s3 = S3Client()
        s3_uris = s3.upload_all()

        # ── 3. Read from S3 ───────────────────────────────────
        step(3, "Read from S3 → pandas DataFrames")
        raw_dfs = s3.read_all()

        # ── 4. Transform ──────────────────────────────────────
        step(4, "Transform + Clean Data")
        cleaned, quality = transform_all(raw_dfs)

        if dry_run:
            logger.info("\n⚠️  DRY RUN — skipping database load")
            status = "success"
            _finish(run_id, {}, quality, s3_uris, time.time() - start, status)
            return

        # ── 5. Load to PostgreSQL ─────────────────────────────
        step(5, "Load → Local PostgreSQL")
        loader = DatabaseLoader()
        counts = loader.load_all(cleaned)

        # ── 6. Log run ────────────────────────────────────────
        step(6, "Write Audit Log")
        loader.log_run(run_id, "success", counts, quality, time.time() - start, s3_uris)
        status = "success"

    except KeyboardInterrupt:
        logger.warning("\n⚠️  Interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.exception(f"❌ Pipeline failed: {e}")
        raise
    finally:
        duration = time.time() - start
        _finish(run_id, counts, quality, s3_uris, duration, status)


def _finish(run_id, counts, quality, s3_uris, duration, status):
    icon = "✅" if status == "success" else "❌"
    total = sum(counts.values()) if counts else 0

    print(f"""
╔══════════════════════════════════════════════════════════╗
║  {icon} PIPELINE {"COMPLETE" if status == "success" else "FAILED  "}                                  ║
╠══════════════════════════════════════════════════════════╣
║  Run ID  : {run_id:<47}║
║  Status  : {status:<47}║
║  Duration: {f"{duration:.1f}s":<47}║
╠══════════════════════════════════════════════════════════╣
║  RECORDS LOADED                                         ║""")
    for t, n in (counts or {}).items():
        print(f"║  {t:<25}: {n:>8,} rows                  ║")
    print(f"║                                                         ║")
    print(f"║  Issues auto-fixed: {(quality or {}).get('total_fixed', 0):<35}║")
    print(f"╠══════════════════════════════════════════════════════════╣")
    print(f"║  S3 Files                                               ║")
    for name, uri in (s3_uris or {}).items():
        short = uri[-50:] if len(uri) > 50 else uri
        print(f"║  {short:<55}║")
    print(f"╚══════════════════════════════════════════════════════════╝\n")

    # Write JSON for dashboard
    report = {
        "run_id": run_id, "timestamp": datetime.now().isoformat(),
        "status": status, "duration_sec": round(duration, 2),
        "row_counts": counts, "quality": quality, "s3_uris": s3_uris,
    }
    out = BASE_DIR / "reports" / "latest_run.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(report, indent=2, default=str))
    logger.info(f"📄 Report → {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AWS E-Commerce ETL Pipeline")
    parser.add_argument("--skip-generate", action="store_true",
                        help="Skip CSV generation if files already exist")
    parser.add_argument("--dry-run", action="store_true",
                        help="Run extract+transform only (skip DB load)")
    args = parser.parse_args()
    run(skip_generate=args.skip_generate, dry_run=args.dry_run)
