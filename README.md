# AWS E-Commerce ETL Pipeline 

> **Amazon · Flipkart · Fashion Products → Python ETL → AWS S3 → PostgreSQL → SQL Analytics**
>
>  · Real AWS S3 · Local PostgreSQL · Production-grade code

---

## Architecture

```
amazon_products.csv   ─┐
flipkart_products.csv  ├──▶  Python ETL  ──▶  AWS S3  ──▶  Read back  ──▶  Local PostgreSQL  ──▶  SQL Analytics
fashion_products.csv  ─┘     (pandas)          (boto3)                      (psycopg2)
```

## Skills on Your Resume

| Skill | Implementation |
|-------|---------------|
| **AWS S3** | Real cloud storage — boto3 upload, in-memory read-back |
| **Python ETL** | Pandas — cleaning, validation, enrichment, deduplication |
| **PostgreSQL** | Star schema, idempotent upserts, indexed tables |
|  **SQL Analytics** | 10 business intelligence queries |
| **Data Quality** | Auto-fix nulls, type errors, bad values — logged per run |
|  **Unit Testing** | pytest — 30+ tests across all 3 cleaners |

---

## Project Structure

```
AWSProjectDataEngineering/
├── src/
│   ├── generate_datasets.py  ← Create Amazon/Flipkart/Fashion CSVs
│   ├── s3_client.py          ← boto3 upload + streaming read
│   ├── transform.py          ← Clean + enrich each dataset
│   ├── db_loader.py          ← Upsert to PostgreSQL
│   └── pipeline.py           ← Main orchestrator ← RUN THIS
├── sql/
│   ├── schema.sql            ← Auto-creates 3 tables + audit table
│   └── analytics.sql         ← 10 BI queries
├── dashboard/
│   └── index.html            ← Pipeline monitoring UI
├── datasets/                 ← Generated CSVs land here
├── reports/                  ← latest_run.json (for dashboard)
├── tests/
│   └── test_transforms.py    ← pytest unit tests (30+ tests)
├── config.py
├── requirements.txt
└── .env.example
```

---

##  Setup (5 minutes)

### Step 1 — AWS: Create IAM User + Get Keys

1. Log in to **AWS Console** → **IAM** → **Users** → **Create user**
2. Name: `etl-pipeline-user`
3. Attach policy: `AmazonS3FullAccess`
4. User → **Security credentials** → **Create access key** → "Application running outside AWS"
5. **Save your Access Key ID and Secret Access Key**

### Step 2 — AWS: Create S3 Bucket

1. AWS Console → **S3** → **Create bucket**
2. Pick a unique name: e.g. `yourname-ecommerce-etl-2024`
3. Region: `us-east-1` → **Create bucket**

That's all the AWS setup! No RDS, no EC2, no charges.

### Step 3 — Local: Install & Configure

```bash
# Go to project folder
cd AWSProjectDataEngineering

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy and fill in credentials
cp .env.example .env
# Edit .env with your AWS keys, S3 bucket name, and PostgreSQL password
```

### Step 4 — Create the Database

```bash
# Create the database (run once)
createdb ecommercedb

# Or using psql:
psql -U postgres -c "CREATE DATABASE ecommercedb;"
```

---

##  Running the Pipeline

```bash
# Full run (generate CSVs → upload S3 → transform → load PostgreSQL)
python src/pipeline.py

# Skip CSV generation (reuse existing files)
python src/pipeline.py --skip-generate

# Dry run (no DB write, just test S3 + transform)
python src/pipeline.py --dry-run
```

### Expected Output

```
╔══════════════════════════════════════════════════════════╗
║    AWS E-Commerce ETL Pipeline  🚀                      ║
║    Amazon · Flipkart · Fashion  →  S3  →  PostgreSQL    ║
╚══════════════════════════════════════════════════════════╝

[1] Generate CSV Datasets
   Amazon Products     → amazon_products.csv   (520 rows)
   Flipkart Products   → flipkart_products.csv (520 rows)
   Fashion Products    → fashion_products.csv  (520 rows)

[2] Upload CSVs → AWS S3
 Connected → s3://yourname-ecommerce-etl-2024  [us-east-1]
    amazon_products.csv   → s3://yourname-ecommerce-etl-2024/raw/amazon/amazon_products.csv
   flipkart_products.csv → s3://yourname-ecommerce-etl-2024/raw/flipkart/...
   fashion_products.csv  → s3://yourname-ecommerce-etl-2024/raw/fashion/...

[3] Read from S3 → pandas DataFrames
   s3://...raw/amazon/amazon_products.csv → 520 rows

[4] Transform + Clean Data
     [amazon]   Duplicate ASINs removed: 20
     [amazon]   Out-of-range ratings nulled: 18
     [flipkart] Non-positive retail_price_inr nulled: 12
     [fashion]  Invalid gender values nulled: 14

[5] Load → Local PostgreSQL
   products_amazon     — upserted 500 rows
   products_flipkart   — upserted 500 rows
   products_fashion    — upserted 500 rows

╔══════════════════════════════════════════════════════════╗
║   PIPELINE COMPLETE                                    ║
║  Duration: 12.4s  ·  1,500 rows  ·  72 issues fixed    ║
╚══════════════════════════════════════════════════════════╝
```

---

##  SQL Analytics

After loading, open `sql/analytics.sql` in any PostgreSQL client:

```bash
psql -U postgres -d ecommercedb -f sql/analytics.sql
```

Queries include:
1. Dataset overview — rows + avg price + avg rating per platform
2. Amazon top categories by average price
3. Amazon Prime vs Non-Prime comparison
4. Flipkart best deals (highest discount, in stock only)
5. Flipkart category performance
6. Fashion article type popularity
7. Fashion gender × season analysis
8. Price tier distribution across all 3 platforms
9. Top brands by average rating (Amazon)
10. ETL pipeline health dashboard

---

##  Monitoring Dashboard

Open `dashboard/index.html` in your browser after any pipeline run.

Shows:
- Pipeline flow (CSV → S3 → ETL → PostgreSQL → Analytics)
- Records loaded per table (bar chart)
- Data quality fixes applied
- S3 file URIs
- Run ID, timestamp, duration

---

##  Unit Tests

```bash
python -m pytest tests/ -v
```

30+ tests across all 3 dataset cleaners (price parsing, rating validation,
boolean normalisation, deduplication, enrichment, quality logging).

---

##  Cost Breakdown

| Service | Free Allowance | Your Usage |
|---------|---------------|------------|
| AWS S3 storage | 5 GB/month | ~2 MB total |
| S3 PUT requests | 2,000/month | 3 per run |
| S3 GET requests | 20,000/month | 3 per run |
| PostgreSQL | Runs on your Mac | Free forever |
| **Total** | | **$0.00** |

---

## Resume / CV Description

> *"Built a production-grade ETL pipeline ingesting e-commerce product data
> from 3 sources (Amazon, Flipkart, Fashion) into AWS S3 using Python/boto3,
> applying automated data quality validation with pandas (removing duplicates,
> fixing type errors, normalising formats), and loading 1,500+ records into
> PostgreSQL with idempotent upserts and a full audit trail."*

**Technologies**: `AWS S3` · `boto3` · `Python` · `pandas` · `PostgreSQL` · `SQLAlchemy` · `ETL` · `pytest`
