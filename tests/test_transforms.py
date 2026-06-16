"""
tests/test_transforms.py — Unit tests for all 3 ETL cleaners

Run:
    python -m pytest tests/ -v
"""

import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from src.transform import clean_amazon, clean_flipkart, clean_fashion, QualityLog


# ─────────────────────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────────────────────

def make_amazon(**kw):
    base = dict(
        asin=["B000000001","B000000002","B000000003"],
        product_name=["Widget A","Widget B","Widget C"],
        category=["Electronics","Books","Toys"],
        brand=["Sony","Anker","Lego"],
        price_usd=["$29.99","$9.99","$49.00"],
        rating=["4.5","3.8","5.0"],
        review_count=["120","45","300"],
        is_prime=["True","False","1"],
        discount_pct=["0.10","0.0","0.25"],
        stock_status=["in stock","Out of Stock","limited stock"],
    )
    base.update(kw)
    return pd.DataFrame(base)


def make_flipkart(**kw):
    base = dict(
        product_id=["FK0000001","FK0000002","FK0000003"],
        product_name=["Phone A","Laptop B","Shirt C"],
        category=["Mobiles","Laptops","Fashion"],
        brand=["Samsung","HP","Levi's"],
        retail_price_inr=["19999","55000","2499"],
        discounted_price_inr=["15999","48000","1999"],
        discount_pct=["20.0","12.7","20.0"],
        rating=["4.3","4.1","3.9"],
        review_count=["5000","800","150"],
        seller=["RetailNet","TechMart","FashionHub"],
        in_stock=["Yes","Yes","No"],
    )
    base.update(kw)
    return pd.DataFrame(base)


def make_fashion(**kw):
    base = dict(
        product_id=["10001","10002","10003"],
        product_name=["Nike Tshirt","Zara Dress","Adidas Shoes"],
        gender=["Men","Women","Unisex"],
        master_category=["Apparel","Apparel","Footwear"],
        article_type=["Tshirts","Dresses","Shoes"],
        base_colour=["Black","Red","White"],
        season=["Summer","Winter","Fall"],
        year=["2022","2023","2024"],
        usage=["Casual","Formal","Sports"],
        price_usd=["25.99","89.99","79.99"],
        brand=["Nike","Zara","Adidas"],
        rating=["4.2","4.5","4.0"],
    )
    base.update(kw)
    return pd.DataFrame(base)


# ─────────────────────────────────────────────────────────────
# Amazon Tests
# ─────────────────────────────────────────────────────────────

class TestAmazonCleaner:

    def test_valid_data_passes_through(self):
        df = make_amazon()
        result = clean_amazon(df, QualityLog())
        assert len(result) == 3

    def test_dollar_sign_stripped_from_price(self):
        df = make_amazon(price_usd=["$29.99", "$9.99", "$49.00"])
        result = clean_amazon(df, QualityLog())
        assert result["price_usd"].iloc[0] == pytest.approx(29.99)

    def test_negative_price_drops_row(self):
        df = make_amazon(price_usd=["-5.00", "$9.99", "$49.00"])
        result = clean_amazon(df, QualityLog())
        assert len(result) == 2

    def test_rating_above_5_nulled(self):
        df = make_amazon(rating=["6.5", "3.8", "5.0"])
        result = clean_amazon(df, QualityLog())
        assert pd.isna(result["rating"].iloc[0])

    def test_duplicate_asin_removed(self):
        df = pd.concat([make_amazon(), make_amazon().iloc[[0]]], ignore_index=True)
        result = clean_amazon(df, QualityLog())
        assert len(result) == 3

    def test_na_brand_nulled(self):
        df = make_amazon(brand=["N/A", "Anker", "Lego"])
        result = clean_amazon(df, QualityLog())
        assert pd.isna(result["brand"].iloc[0])

    def test_stock_status_normalised(self):
        df = make_amazon(stock_status=["in stock", "OUT OF STOCK", "limited stock"])
        result = clean_amazon(df, QualityLog())
        assert result["stock_status"].iloc[0] == "In Stock"
        assert result["stock_status"].iloc[1] == "Out of Stock"

    def test_prime_parsed_as_boolean(self):
        df = make_amazon(is_prime=["True", "0", "yes"])
        result = clean_amazon(df, QualityLog())
        assert result["is_prime"].iloc[0] == True
        assert result["is_prime"].iloc[1] == False
        assert result["is_prime"].iloc[2] == True

    def test_discount_above_1_nulled_then_filled(self):
        df = make_amazon(discount_pct=["2.0", "0.1", "0.25"])
        result = clean_amazon(df, QualityLog())
        assert result["discount_pct"].iloc[0] == 0.0  # nulled then filled with 0

    def test_price_tier_computed(self):
        df = make_amazon(price_usd=["$10.00", "$50.00", "$400.00"])
        result = clean_amazon(df, QualityLog())
        assert result["price_tier"].iloc[0] == "Budget"
        assert result["price_tier"].iloc[1] == "Mid-Range"
        assert result["price_tier"].iloc[2] == "Luxury"

    def test_discounted_price_computed(self):
        df = make_amazon(price_usd=["$100.00", "$9.99", "$49.00"],
                         discount_pct=["0.20", "0.0", "0.25"])
        result = clean_amazon(df, QualityLog())
        assert result["discounted_price_usd"].iloc[0] == pytest.approx(80.0)


# ─────────────────────────────────────────────────────────────
# Flipkart Tests
# ─────────────────────────────────────────────────────────────

class TestFlipkartCleaner:

    def test_valid_data_passes_through(self):
        df = make_flipkart()
        result = clean_flipkart(df, QualityLog())
        assert len(result) == 3

    def test_negative_retail_price_nulled_row_dropped(self):
        df = make_flipkart(retail_price_inr=["-500", "55000", "2499"])
        result = clean_flipkart(df, QualityLog())
        assert len(result) == 2

    def test_free_discounted_price_nulled(self):
        df = make_flipkart(discounted_price_inr=["FREE", "48000", "1999"])
        result = clean_flipkart(df, QualityLog())
        assert pd.isna(result["discounted_price_inr"].iloc[0])

    def test_discounted_greater_than_retail_fixed(self):
        df = make_flipkart(retail_price_inr=["19999","55000","2499"],
                           discounted_price_inr=["25000","48000","1999"])
        result = clean_flipkart(df, QualityLog())
        assert result["discounted_price_inr"].iloc[0] == result["retail_price_inr"].iloc[0]

    def test_rating_above_5_nulled(self):
        df = make_flipkart(rating=["9.9", "4.1", "3.9"])
        result = clean_flipkart(df, QualityLog())
        assert pd.isna(result["rating"].iloc[0])

    def test_in_stock_parsed_as_boolean(self):
        df = make_flipkart(in_stock=["Yes", "No", "1"])
        result = clean_flipkart(df, QualityLog())
        assert result["in_stock"].iloc[0] == True
        assert result["in_stock"].iloc[1] == False
        assert result["in_stock"].iloc[2] == True

    def test_savings_computed(self):
        df = make_flipkart(retail_price_inr=["10000","55000","2499"],
                           discounted_price_inr=["8000","48000","1999"])
        result = clean_flipkart(df, QualityLog())
        assert result["savings_inr"].iloc[0] == pytest.approx(2000.0)

    def test_unknown_brand_nulled(self):
        df = make_flipkart(brand=["unknown", "HP", "Levi's"])
        result = clean_flipkart(df, QualityLog())
        assert pd.isna(result["brand"].iloc[0])


# ─────────────────────────────────────────────────────────────
# Fashion Tests
# ─────────────────────────────────────────────────────────────

class TestFashionCleaner:

    def test_valid_data_passes_through(self):
        df = make_fashion()
        result = clean_fashion(df, QualityLog())
        assert len(result) == 3

    def test_invalid_gender_nulled(self):
        df = make_fashion(gender=["Other", "Women", "Unisex"])
        result = clean_fashion(df, QualityLog())
        assert pd.isna(result["gender"].iloc[0])

    def test_future_year_nulled(self):
        df = make_fashion(year=["2099", "2023", "2024"])
        result = clean_fashion(df, QualityLog())
        assert pd.isna(result["year"].iloc[0])

    def test_invalid_season_nulled(self):
        df = make_fashion(season=["Unknown", "Winter", "Fall"])
        result = clean_fashion(df, QualityLog())
        assert pd.isna(result["season"].iloc[0])

    def test_negative_price_nulled(self):
        df = make_fashion(price_usd=["-1", "89.99", "79.99"])
        result = clean_fashion(df, QualityLog())
        assert pd.isna(result["price_usd"].iloc[0])

    def test_zero_rating_nulled(self):
        df = make_fashion(rating=["0", "4.5", "4.0"])
        result = clean_fashion(df, QualityLog())
        assert pd.isna(result["rating"].iloc[0])

    def test_gender_group_computed(self):
        df = make_fashion(gender=["Men", "Women", "Boys"])
        result = clean_fashion(df, QualityLog())
        assert result["gender_group"].iloc[0] == "Adult"
        assert result["gender_group"].iloc[2] == "Kids"


# ─────────────────────────────────────────────────────────────
# Quality Reporter
# ─────────────────────────────────────────────────────────────

class TestQualityLog:

    def test_total_fixed_sums_correctly(self):
        log = QualityLog()
        log.record("amazon", "Bad prices", 5)
        log.record("flipkart", "Bad ratings", 3)
        assert log.total_fixed() == 8

    def test_to_dict_structure(self):
        log = QualityLog()
        log.record("fashion", "Nulled gender", 2)
        d = log.to_dict()
        assert "total_fixed" in d
        assert "details" in d
        assert d["details"][0]["dataset"] == "fashion"
