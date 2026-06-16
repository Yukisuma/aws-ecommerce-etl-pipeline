"""
src/s3_client.py — AWS S3 operations (upload + download)

Handles:
  - Uploading all 3 dataset CSVs to S3 (organised by dataset prefix)
  - Reading CSVs back from S3 into pandas DataFrames (no local temp files)
  - Listing bucket contents

Usage:
    python src/s3_client.py
"""

import io
import logging
import sys
from pathlib import Path

import boto3
import pandas as pd
from botocore.exceptions import ClientError, NoCredentialsError

sys.path.insert(0, str(Path(__file__).parent.parent))
import config

logger = logging.getLogger(__name__)

# Maps dataset name → S3 prefix
DATASET_MAP = {
    "amazon_products":   config.S3_PREFIX_AMAZON,
    "flipkart_products": config.S3_PREFIX_FLIPKART,
    "fashion_products":  config.S3_PREFIX_FASHION,
}


class S3Client:
    """Thin wrapper around boto3 for this pipeline's S3 operations."""

    def __init__(self):
        self.bucket = config.S3_BUCKET_NAME
        self._client = self._connect()

    def _connect(self):
        try:
            client = boto3.client(
                "s3",
                aws_access_key_id     = config.AWS_ACCESS_KEY_ID,
                aws_secret_access_key = config.AWS_SECRET_ACCESS_KEY,
                region_name           = config.AWS_REGION,
            )
            # Verify bucket exists and we have access
            client.head_bucket(Bucket=self.bucket)
            logger.info(f"☁️  Connected → s3://{self.bucket}  [{config.AWS_REGION}]")
            return client
        except NoCredentialsError:
            logger.error("❌ No AWS credentials found. Fill in .env file.")
            raise
        except ClientError as e:
            code = e.response["Error"]["Code"]
            if code == "404":
                logger.error(f"❌ Bucket '{self.bucket}' not found. Create it in S3 console.")
            elif code == "403":
                logger.error(f"❌ Access denied to '{self.bucket}'. Check IAM permissions.")
            else:
                logger.error(f"❌ S3 error [{code}]: {e}")
            raise

    # ── Upload ────────────────────────────────────────────────

    def upload_dataset(self, csv_path: Path, dataset_name: str) -> str:
        """Upload a single CSV file to its S3 prefix. Returns S3 URI."""
        prefix = DATASET_MAP.get(dataset_name, "raw/other")
        key    = f"{prefix}/{csv_path.name}"

        self._client.upload_file(
            str(csv_path),
            self.bucket,
            key,
            ExtraArgs={"ServerSideEncryption": "AES256"},
        )
        uri = f"s3://{self.bucket}/{key}"
        logger.info(f"  ⬆️  {csv_path.name}  →  {uri}")
        return uri

    def upload_all(self, datasets_dir: Path = None) -> dict:
        """Upload all 3 CSV datasets to S3. Returns {name: uri}."""
        d = datasets_dir or config.DATASETS_DIR
        uploaded = {}
        logger.info(f"📤 Uploading datasets to s3://{self.bucket}/")

        for name in DATASET_MAP:
            csv_path = d / f"{name}.csv"
            if not csv_path.exists():
                raise FileNotFoundError(
                    f"{csv_path} not found. Run: python src/generate_datasets.py"
                )
            uri = self.upload_dataset(csv_path, name)
            uploaded[name] = uri

        logger.info(f"✅ Uploaded {len(uploaded)} files to S3")
        return uploaded

    # ── Download / Read ───────────────────────────────────────

    def read_dataset(self, dataset_name: str) -> pd.DataFrame:
        """
        Stream a CSV from S3 into a pandas DataFrame.
        No temp file written — data goes directly into memory.
        """
        prefix = DATASET_MAP[dataset_name]
        key    = f"{prefix}/{dataset_name}.csv"

        logger.info(f"  ⬇️  Reading s3://{self.bucket}/{key}")
        try:
            obj  = self._client.get_object(Bucket=self.bucket, Key=key)
            body = obj["Body"].read()
            df   = pd.read_csv(
                io.BytesIO(body),
                dtype=str,
                keep_default_na=False,
                na_values=["", "NULL", "null", "N/A", "NA", "none", "None", "NaN"],
            )
            logger.info(f"     → {len(df):,} rows × {len(df.columns)} columns")
            return df
        except ClientError as e:
            logger.error(f"  ❌ Cannot read {key}: {e}")
            raise

    def read_all(self) -> dict:
        """Read all 3 datasets from S3. Returns {name: DataFrame}."""
        logger.info(f"📥 Reading all datasets from S3...")
        result = {}
        for name in DATASET_MAP:
            result[name] = self.read_dataset(name)
        logger.info(f"✅ Loaded {len(result)} DataFrames from S3")
        return result

    # ── Info ──────────────────────────────────────────────────

    def list_objects(self, prefix: str = "raw/") -> list:
        """List all objects under a given prefix."""
        resp = self._client.list_objects_v2(Bucket=self.bucket, Prefix=prefix)
        return [
            {"key": o["Key"], "size_kb": round(o["Size"] / 1024, 1)}
            for o in resp.get("Contents", [])
        ]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    client = S3Client()

    # List what's in the bucket
    objects = client.list_objects()
    if objects:
        print("\n📦 Objects in S3 bucket:")
        for o in objects:
            print(f"  {o['key']}  ({o['size_kb']} KB)")
    else:
        print("Bucket is empty — run the full pipeline first.")
