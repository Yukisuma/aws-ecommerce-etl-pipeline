"""
src/generate_datasets.py
Generate three realistic e-commerce CSV datasets:
  1. amazon_products.csv   — Amazon-style product listings
  2. flipkart_products.csv — Flipkart-style (Indian e-commerce)
  3. fashion_products.csv  — Fashion/apparel product catalog

Each dataset has ~500 rows with intentional dirty data
(missing values, bad formats, duplicates) to demonstrate ETL cleaning.

Usage:
    python src/generate_datasets.py
"""

import csv
import random
import sys
from pathlib import Path
from datetime import datetime

from faker import Faker

sys.path.insert(0, str(Path(__file__).parent.parent))
import config

fake = Faker()
random.seed(42)
Faker.seed(42)

N = 500  # rows per dataset

# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────

def maybe_null(val, rate=0.05):
    return "" if random.random() < rate else val

def maybe_corrupt(val, corrupt, rate=0.04):
    return corrupt if random.random() < rate else val

def dirty(val, null_rate=0.05, corrupt=None, corrupt_rate=0.04):
    if random.random() < null_rate:
        return ""
    if corrupt and random.random() < corrupt_rate:
        return corrupt
    return val


# ─────────────────────────────────────────────────────────────
# 1. Amazon Products
# ─────────────────────────────────────────────────────────────

AMAZON_CATEGORIES = [
    "Electronics", "Computers", "Books", "Home & Kitchen",
    "Sports & Outdoors", "Toys & Games", "Beauty & Personal Care",
    "Clothing", "Automotive", "Health & Household", "Tools & Home Improvement",
]

AMAZON_BRANDS = [
    "Apple", "Samsung", "Sony", "LG", "Bosch", "Nike", "Adidas",
    "Philips", "Logitech", "Anker", "Amazon Basics", "3M", "Garmin",
]


def generate_amazon(n=N):
    rows = []
    for i in range(1, n + 1):
        asin = f"B{random.randint(10**8, 10**9 - 1):09d}"
        price = round(random.uniform(4.99, 999.99), 2)
        discount = round(random.uniform(0, 0.60), 2)

        rows.append({
            "asin":          dirty(asin, null_rate=0.01),
            "product_name":  dirty(fake.catch_phrase(), null_rate=0.02),
            "category":      dirty(random.choice(AMAZON_CATEGORIES), null_rate=0.03),
            "brand":         dirty(random.choice(AMAZON_BRANDS), null_rate=0.06, corrupt="N/A"),
            "price_usd":     dirty(
                                 f"${price}" if random.random() > 0.1 else str(price),
                                 null_rate=0.02, corrupt="-9.99"
                             ),
            "rating":        dirty(
                                 str(round(random.uniform(1.0, 5.0), 1)),
                                 null_rate=0.05, corrupt="6.5"
                             ),
            "review_count":  dirty(str(random.randint(0, 50000)), null_rate=0.04, corrupt="-1"),
            "is_prime":      dirty(random.choice(["True", "False", "true", "false", "1", "0"]),
                                   null_rate=0.03),
            "discount_pct":  dirty(str(discount), null_rate=0.06, corrupt="1.5"),
            "stock_status":  dirty(
                                 random.choice(["In Stock", "Out of Stock", "Limited Stock",
                                                "in stock", "OUT OF STOCK"]),
                                 null_rate=0.04
                             ),
        })

    # Add ~4% duplicates
    for _ in range(int(n * 0.04)):
        rows.append(random.choice(rows[:n]).copy())

    return rows


# ─────────────────────────────────────────────────────────────
# 2. Flipkart Products
# ─────────────────────────────────────────────────────────────

FLIPKART_CATEGORIES = [
    "Mobiles", "Laptops", "TVs & Appliances", "Fashion",
    "Furniture", "Grocery", "Sports", "Books", "Baby & Kids",
    "Jewellery", "Footwear", "Watches",
]

FLIPKART_SELLERS = [
    "RetailNet", "SuperComNet", "QuickShip", "TechMart",
    "FashionHub", "MegaDeals", "BestBuy India", "PrimeSellers",
]

FLIPKART_BRANDS = [
    "Samsung", "Xiaomi", "Realme", "OnePlus", "HP", "Dell", "ASUS",
    "Puma", "Levi's", "Arrow", "Peter England", "Titan", "Fastrack",
]


def generate_flipkart(n=N):
    rows = []
    for i in range(1, n + 1):
        retail = round(random.uniform(199, 89999), 2)
        discount = round(random.uniform(0.05, 0.70), 2)
        discounted = round(retail * (1 - discount), 2)

        rows.append({
            "product_id":          dirty(f"FK{i:07d}", null_rate=0.01),
            "product_name":        dirty(fake.catch_phrase() + " " + fake.color_name(),
                                         null_rate=0.02),
            "category":            dirty(random.choice(FLIPKART_CATEGORIES), null_rate=0.03),
            "brand":               dirty(random.choice(FLIPKART_BRANDS),
                                         null_rate=0.05, corrupt="unknown"),
            "retail_price_inr":    dirty(str(retail), null_rate=0.02, corrupt="-500"),
            "discounted_price_inr":dirty(str(discounted), null_rate=0.02, corrupt="FREE"),
            "discount_pct":        dirty(str(round(discount * 100, 1)), null_rate=0.04),
            "rating":              dirty(
                                       str(round(random.uniform(1.0, 5.0), 1)),
                                       null_rate=0.06, corrupt="9.9"
                                   ),
            "review_count":        dirty(str(random.randint(1, 100000)),
                                         null_rate=0.04, corrupt="-200"),
            "seller":              dirty(random.choice(FLIPKART_SELLERS), null_rate=0.05),
            "in_stock":            dirty(random.choice(["Yes", "No", "yes", "no", "1", "0"]),
                                         null_rate=0.04),
        })

    # Duplicates
    for _ in range(int(n * 0.04)):
        rows.append(random.choice(rows[:n]).copy())

    return rows


# ─────────────────────────────────────────────────────────────
# 3. Fashion Products
# ─────────────────────────────────────────────────────────────

GENDERS       = ["Men", "Women", "Boys", "Girls", "Unisex"]
MASTER_CATS   = ["Apparel", "Accessories", "Footwear", "Personal Care", "Sporting Goods", "Home"]
ARTICLE_TYPES = [
    "Shirts", "Tshirts", "Jeans", "Trousers", "Dresses", "Tops",
    "Jackets", "Shoes", "Sandals", "Bags", "Watches", "Sunglasses",
    "Shorts", "Skirts", "Sweaters", "Kurtas", "Leggings", "Socks",
]
COLOURS = [
    "Black", "White", "Blue", "Red", "Green", "Yellow", "Pink",
    "Purple", "Orange", "Brown", "Grey", "Navy Blue", "Maroon",
]
SEASONS  = ["Summer", "Winter", "Fall", "Spring"]
USAGES   = ["Casual", "Formal", "Sports", "Ethnic", "Party", "Travel"]
FASHION_BRANDS = [
    "Zara", "H&M", "Mango", "Levis", "Adidas", "Nike", "Puma",
    "Forever 21", "Gap", "Uniqlo", "Roadster", "HRX", "Anouk",
]


def generate_fashion(n=N):
    rows = []
    for i in range(1, n + 1):
        colour = random.choice(COLOURS)
        year = random.randint(2017, 2024)
        price = round(random.uniform(9.99, 499.99), 2)

        rows.append({
            "product_id":   dirty(str(10000 + i), null_rate=0.01),
            "product_name": dirty(
                                f"{random.choice(FASHION_BRANDS)} {random.choice(ARTICLE_TYPES)}",
                                null_rate=0.02
                            ),
            "gender":       dirty(random.choice(GENDERS), null_rate=0.04, corrupt="Other"),
            "master_category": dirty(random.choice(MASTER_CATS), null_rate=0.03),
            "article_type": dirty(random.choice(ARTICLE_TYPES), null_rate=0.03),
            "base_colour":  dirty(colour, null_rate=0.06),
            "season":       dirty(random.choice(SEASONS), null_rate=0.05, corrupt="Unknown"),
            "year":         dirty(str(year), null_rate=0.03, corrupt="2099"),
            "usage":        dirty(random.choice(USAGES), null_rate=0.05),
            "price_usd":    dirty(str(price), null_rate=0.02, corrupt="-1"),
            "brand":        dirty(random.choice(FASHION_BRANDS), null_rate=0.04),
            "rating":       dirty(
                                str(round(random.uniform(2.0, 5.0), 1)),
                                null_rate=0.08, corrupt="0"
                            ),
        })

    # Duplicates
    for _ in range(int(n * 0.04)):
        rows.append(random.choice(rows[:n]).copy())

    return rows


# ─────────────────────────────────────────────────────────────
# Write CSVs
# ─────────────────────────────────────────────────────────────

def write_csv(rows: list, filename: str) -> Path:
    path = config.DATASETS_DIR / filename
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    return path


def generate_all():
    print("\n🔧 Generating e-commerce datasets...\n")

    data = [
        ("Amazon Products",   generate_amazon(),   "amazon_products.csv"),
        ("Flipkart Products", generate_flipkart(), "flipkart_products.csv"),
        ("Fashion Products",  generate_fashion(),  "fashion_products.csv"),
    ]

    paths = {}
    for label, rows, fname in data:
        path = write_csv(rows, fname)
        print(f"  ✅ {label:<20} → {path.name}  ({len(rows)} rows)")
        paths[fname] = path

    print(f"\n✅ All datasets saved to: {config.DATASETS_DIR}\n")
    return paths


if __name__ == "__main__":
    generate_all()
