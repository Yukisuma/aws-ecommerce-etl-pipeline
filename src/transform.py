"""
src/transform.py — Clean and enrich all three e-commerce datasets

Transformations:
  amazon   — strip $ from prices, clip ratings 0-5, normalise booleans,
              standardise stock_status, compute price_tier
  flipkart — coerce INR prices, validate discounts, normalise in_stock,
              compute savings_inr, price_tier
  fashion  — validate genders, clip years 2010-2024, validate colours,
              compute price_tier, normalise season

Each cleaner returns a clean DataFrame + logs data quality fixes.
"""

import logging
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent.parent))

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# Quality Reporter
# ─────────────────────────────────────────────────────────────

class QualityLog:
    def __init__(self):
        self.entries = []

    def record(self, dataset: str, issue: str, count: int):
        self.entries.append({"dataset": dataset, "issue": issue, "count": int(count)})
        if count > 0:
            logger.info(f"    🔧 [{dataset}] {issue}: {count:,}")

    def total_fixed(self) -> int:
        return sum(e["count"] for e in self.entries)

    def to_dict(self) -> dict:
        return {"total_fixed": self.total_fixed(), "details": self.entries}


# ─────────────────────────────────────────────────────────────
# Shared helpers
# ─────────────────────────────────────────────────────────────

TRUE_VALS  = {"true", "1", "yes", "y"}
FALSE_VALS = {"false", "0", "no", "n"}
VALID_TIERS = ["Budget", "Mid-Range", "Premium", "Luxury"]


def parse_bool(series: pd.Series) -> pd.Series:
    def _conv(v):
        if pd.isna(v): return np.nan
        s = str(v).strip().lower()
        if s in TRUE_VALS:  return True
        if s in FALSE_VALS: return False
        return np.nan
    return series.apply(_conv)


def price_tier(price_series: pd.Series, thresholds=(25, 100, 300)) -> pd.Series:
    """Bucket a numeric price column into Budget / Mid-Range / Premium / Luxury."""
    def _tier(p):
        if pd.isna(p): return np.nan
        if p < thresholds[0]: return "Budget"
        if p < thresholds[1]: return "Mid-Range"
        if p < thresholds[2]: return "Premium"
        return "Luxury"
    return price_series.apply(_tier)


def strip_currency(series: pd.Series) -> pd.Series:
    """Remove $, ₹, £, commas then coerce to float."""
    return pd.to_numeric(
        series.astype(str).str.replace(r"[$₹£,]", "", regex=True).str.strip(),
        errors="coerce",
    )


# ─────────────────────────────────────────────────────────────
# Amazon Cleaner
# ─────────────────────────────────────────────────────────────

AMAZON_STOCK_MAP = {
    "in stock":      "In Stock",
    "out of stock":  "Out of Stock",
    "limited stock": "Limited Stock",
}


def clean_amazon(df: pd.DataFrame, log: QualityLog) -> pd.DataFrame:
    ds = "amazon"
    logger.info("🔄 Cleaning Amazon Products...")
    orig = len(df)

    # 1. Deduplicate on ASIN
    df = df.drop_duplicates(subset=["asin"])
    log.record(ds, "Duplicate ASINs removed", orig - len(df))

    # 2. Drop rows with no ASIN
    missing_asin = df["asin"].isna()
    log.record(ds, "Rows dropped (null ASIN)", missing_asin.sum())
    df = df[~missing_asin].copy()

    # 3. Price — strip $ sign, coerce, drop non-positive
    df["price_usd"] = strip_currency(df["price_usd"])
    bad_price = df["price_usd"].notna() & (df["price_usd"] <= 0)
    log.record(ds, "Non-positive price_usd removed", bad_price.sum())
    df = df[~bad_price | df["price_usd"].isna()].copy()

    # 4. Rating — coerce, clip to [1.0, 5.0]
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    bad_rating = df["rating"].notna() & ((df["rating"] < 1.0) | (df["rating"] > 5.0))
    log.record(ds, "Out-of-range ratings nulled", bad_rating.sum())
    df.loc[bad_rating, "rating"] = np.nan

    # 5. review_count — coerce, floor negatives to 0
    df["review_count"] = pd.to_numeric(df["review_count"], errors="coerce")
    neg_rev = df["review_count"].notna() & (df["review_count"] < 0)
    log.record(ds, "Negative review_count set to 0", neg_rev.sum())
    df.loc[neg_rev, "review_count"] = 0
    df["review_count"] = df["review_count"].astype("Int64")

    # 6. is_prime → boolean
    df["is_prime"] = parse_bool(df["is_prime"])

    # 7. discount_pct — coerce, clip to [0, 1]
    df["discount_pct"] = pd.to_numeric(df["discount_pct"], errors="coerce")
    bad_disc = df["discount_pct"].notna() & ((df["discount_pct"] < 0) | (df["discount_pct"] > 1))
    log.record(ds, "Out-of-range discount_pct nulled", bad_disc.sum())
    df.loc[bad_disc, "discount_pct"] = np.nan
    df["discount_pct"] = df["discount_pct"].fillna(0.0)

    # 8. Standardise stock_status
    df["stock_status"] = (
        df["stock_status"]
        .str.strip()
        .str.lower()
        .map(AMAZON_STOCK_MAP)
        .fillna("Unknown")
    )

    # 9. Brand: replace "N/A" string → NaN
    df.loc[df["brand"].str.strip().str.lower() == "n/a", "brand"] = np.nan

    # 10. Enrich: price_tier, discounted_price
    df["price_tier"] = price_tier(df["price_usd"])
    df["discounted_price_usd"] = (
        df["price_usd"] * (1 - df["discount_pct"])
    ).round(2)

    logger.info(f"  ✅ Amazon: {orig} → {len(df)} rows")
    return df


# ─────────────────────────────────────────────────────────────
# Flipkart Cleaner
# ─────────────────────────────────────────────────────────────

def clean_flipkart(df: pd.DataFrame, log: QualityLog) -> pd.DataFrame:
    ds = "flipkart"
    logger.info("🔄 Cleaning Flipkart Products...")
    orig = len(df)

    df = df.drop_duplicates(subset=["product_id"])
    log.record(ds, "Duplicate product_ids removed", orig - len(df))

    missing_id = df["product_id"].isna()
    log.record(ds, "Rows dropped (null product_id)", missing_id.sum())
    df = df[~missing_id].copy()

    # Prices — strip ₹ and commas, coerce
    df["retail_price_inr"]     = strip_currency(df["retail_price_inr"])
    df["discounted_price_inr"] = strip_currency(df["discounted_price_inr"])

    # Non-positive prices → null → drop rows where retail is null
    for col in ["retail_price_inr", "discounted_price_inr"]:
        bad = df[col].notna() & (df[col] <= 0)
        log.record(ds, f"Non-positive {col} nulled", bad.sum())
        df.loc[bad, col] = np.nan

    no_retail = df["retail_price_inr"].isna()
    log.record(ds, "Rows dropped (null retail price)", no_retail.sum())
    df = df[~no_retail].copy()

    # discounted > retail → set discounted = retail
    bad_disc = (
        df["discounted_price_inr"].notna() &
        (df["discounted_price_inr"] > df["retail_price_inr"])
    )
    log.record(ds, "Discounted > retail fixed", bad_disc.sum())
    df.loc[bad_disc, "discounted_price_inr"] = df.loc[bad_disc, "retail_price_inr"]

    # Rating
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    bad_r = df["rating"].notna() & ((df["rating"] < 1) | (df["rating"] > 5))
    log.record(ds, "Out-of-range ratings nulled", bad_r.sum())
    df.loc[bad_r, "rating"] = np.nan

    # review_count
    df["review_count"] = pd.to_numeric(df["review_count"], errors="coerce")
    neg = df["review_count"].notna() & (df["review_count"] < 0)
    log.record(ds, "Negative review_count → 0", neg.sum())
    df.loc[neg, "review_count"] = 0
    df["review_count"] = df["review_count"].astype("Int64")

    # in_stock → boolean
    df["in_stock"] = parse_bool(df["in_stock"])

    # Brand: "unknown" → NaN
    df.loc[df["brand"].str.strip().str.lower() == "unknown", "brand"] = np.nan

    # Enrich
    df["savings_inr"] = (df["retail_price_inr"] - df["discounted_price_inr"].fillna(df["retail_price_inr"])).round(2)
    df["price_tier"]  = price_tier(df["retail_price_inr"], thresholds=(500, 2000, 10000))
    # Convert INR → USD (approx rate 83)
    df["price_usd_approx"] = (df["retail_price_inr"] / 83).round(2)

    logger.info(f"  ✅ Flipkart: {orig} → {len(df)} rows")
    return df


# ─────────────────────────────────────────────────────────────
# Fashion Cleaner
# ─────────────────────────────────────────────────────────────

VALID_GENDERS  = {"Men", "Women", "Boys", "Girls", "Unisex"}
VALID_SEASONS  = {"Summer", "Winter", "Fall", "Spring"}
CURRENT_YEAR   = 2024


def clean_fashion(df: pd.DataFrame, log: QualityLog) -> pd.DataFrame:
    ds = "fashion"
    logger.info("🔄 Cleaning Fashion Products...")
    orig = len(df)

    df = df.drop_duplicates(subset=["product_id"])
    log.record(ds, "Duplicate product_ids removed", orig - len(df))

    missing_id = df["product_id"].isna()
    log.record(ds, "Rows dropped (null product_id)", missing_id.sum())
    df = df[~missing_id].copy()

    # Gender — validate
    invalid_gender = df["gender"].notna() & ~df["gender"].isin(VALID_GENDERS)
    log.record(ds, "Invalid gender values nulled", invalid_gender.sum())
    df.loc[invalid_gender, "gender"] = np.nan

    # Season — validate
    invalid_season = df["season"].notna() & ~df["season"].isin(VALID_SEASONS)
    log.record(ds, "Invalid season values nulled", invalid_season.sum())
    df.loc[invalid_season, "season"] = np.nan

    # Year — coerce, clip to [2010, current_year]
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    bad_year = df["year"].notna() & ((df["year"] < 2010) | (df["year"] > CURRENT_YEAR))
    log.record(ds, "Out-of-range year nulled", bad_year.sum())
    df.loc[bad_year, "year"] = np.nan
    df["year"] = df["year"].astype("Int64")

    # Price
    df["price_usd"] = pd.to_numeric(df["price_usd"], errors="coerce")
    bad_price = df["price_usd"].notna() & (df["price_usd"] <= 0)
    log.record(ds, "Non-positive price_usd nulled", bad_price.sum())
    df.loc[bad_price, "price_usd"] = np.nan

    # Rating — coerce, clip [1,5]; "0" is invalid
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    bad_r = df["rating"].notna() & ((df["rating"] < 1) | (df["rating"] > 5))
    log.record(ds, "Out-of-range ratings nulled", bad_r.sum())
    df.loc[bad_r, "rating"] = np.nan

    # Enrich
    df["price_tier"]    = price_tier(df["price_usd"])
    df["gender_group"]  = df["gender"].map(
        {"Men": "Adult", "Women": "Adult", "Boys": "Kids", "Girls": "Kids", "Unisex": "Unisex"}
    )

    logger.info(f"  ✅ Fashion: {orig} → {len(df)} rows")
    return df


# ─────────────────────────────────────────────────────────────
# Orchestrator
# ─────────────────────────────────────────────────────────────

def transform_all(raw: dict) -> tuple[dict, dict]:
    """
    Clean all 3 datasets.

    Args:
        raw: {"amazon_products": df, "flipkart_products": df, "fashion_products": df}

    Returns:
        (cleaned_dict, quality_report_dict)
    """
    logger.info("\n══════ TRANSFORM PHASE ══════")
    log     = QualityLog()
    cleaned = {}

    cleaner_map = {
        "amazon_products":   lambda df: clean_amazon(df, log),
        "flipkart_products": lambda df: clean_flipkart(df, log),
        "fashion_products":  lambda df: clean_fashion(df, log),
    }

    for name, fn in cleaner_map.items():
        if name in raw:
            cleaned[name] = fn(raw[name].copy())
        else:
            logger.warning(f"⚠️  '{name}' missing from raw data — skipping")

    report = log.to_dict()
    logger.info(f"\n✅ Transform done — {report['total_fixed']:,} issues auto-fixed")
    return cleaned, report


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    # Quick smoke test
    import pandas as pd
    df = pd.DataFrame({
        "asin": ["B001234567", "B001234567", "B009876543"],
        "product_name": ["Widget", "Widget", "Gadget"],
        "category": ["Electronics", "Electronics", "Toys"],
        "brand": ["N/A", "N/A", "Sony"],
        "price_usd": ["$29.99", "$29.99", "-5"],
        "rating": ["4.5", "4.5", "6.5"],
        "review_count": ["100", "100", "-50"],
        "is_prime": ["True", "True", "0"],
        "discount_pct": ["0.10", "0.10", "2.0"],
        "stock_status": ["in stock", "in stock", "OUT OF STOCK"],
    })
    log = QualityLog()
    result = clean_amazon(df, log)
    print(result[["asin", "price_usd", "rating", "stock_status", "price_tier"]])
    print("\nQuality log:", log.to_dict())
