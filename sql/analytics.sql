-- ==============================================================
-- analytics.sql — 10 Business Intelligence Queries
-- Run in psql, DBeaver, TablePlus, or pgAdmin after pipeline runs
-- ==============================================================


-- ── 1. Dataset Overview ───────────────────────────────────────
-- How many products loaded per platform?
SELECT 'Amazon'   AS platform, COUNT(*) AS products,
       ROUND(AVG(price_usd), 2) AS avg_price_usd,
       ROUND(AVG(rating), 2)    AS avg_rating
FROM   products_amazon
UNION ALL
SELECT 'Flipkart', COUNT(*),
       ROUND(AVG(price_usd_approx), 2),
       ROUND(AVG(rating), 2)
FROM   products_flipkart
UNION ALL
SELECT 'Fashion', COUNT(*),
       ROUND(AVG(price_usd), 2),
       ROUND(AVG(rating), 2)
FROM   products_fashion
ORDER  BY products DESC;


-- ── 2. Amazon — Top Categories by Average Price ──────────────
SELECT
    category,
    COUNT(*)                          AS product_count,
    ROUND(AVG(price_usd), 2)          AS avg_price,
    ROUND(MIN(price_usd), 2)          AS min_price,
    ROUND(MAX(price_usd), 2)          AS max_price,
    ROUND(AVG(rating), 2)             AS avg_rating,
    SUM(CASE WHEN is_prime THEN 1 ELSE 0 END) AS prime_count
FROM   products_amazon
WHERE  price_usd IS NOT NULL
GROUP  BY category
ORDER  BY avg_price DESC;


-- ── 3. Amazon — Prime vs Non-Prime Comparison ────────────────
SELECT
    is_prime,
    COUNT(*)                         AS products,
    ROUND(AVG(price_usd), 2)         AS avg_price,
    ROUND(AVG(discount_pct) * 100, 1)AS avg_discount_pct,
    ROUND(AVG(rating), 2)            AS avg_rating,
    SUM(review_count)                AS total_reviews
FROM   products_amazon
WHERE  is_prime IS NOT NULL
GROUP  BY is_prime;


-- ── 4. Flipkart — Best Deals (Highest Discount) ──────────────
SELECT
    product_name,
    category,
    brand,
    retail_price_inr,
    discounted_price_inr,
    ROUND(savings_inr, 2)            AS savings_inr,
    ROUND(discount_pct, 1)           AS discount_pct,
    rating
FROM   products_flipkart
WHERE  savings_inr IS NOT NULL
  AND  in_stock = TRUE
ORDER  BY savings_inr DESC
LIMIT  20;


-- ── 5. Flipkart — Category Performance ───────────────────────
SELECT
    category,
    COUNT(*)                              AS total_products,
    COUNT(*) FILTER (WHERE in_stock)      AS in_stock_count,
    ROUND(AVG(retail_price_inr), 0)       AS avg_retail_inr,
    ROUND(AVG(discounted_price_inr), 0)   AS avg_discounted_inr,
    ROUND(AVG(discount_pct), 1)           AS avg_discount_pct,
    ROUND(AVG(rating), 2)                 AS avg_rating
FROM   products_flipkart
GROUP  BY category
ORDER  BY total_products DESC;


-- ── 6. Fashion — Article Type Popularity ─────────────────────
SELECT
    article_type,
    COUNT(*)                           AS products,
    ROUND(AVG(price_usd), 2)           AS avg_price_usd,
    ROUND(AVG(rating), 2)              AS avg_rating,
    COUNT(DISTINCT brand)              AS num_brands
FROM   products_fashion
WHERE  article_type IS NOT NULL
GROUP  BY article_type
ORDER  BY products DESC
LIMIT  15;


-- ── 7. Fashion — Gender × Season Analysis ────────────────────
SELECT
    gender,
    season,
    COUNT(*)                       AS products,
    ROUND(AVG(price_usd), 2)       AS avg_price
FROM   products_fashion
WHERE  gender IS NOT NULL AND season IS NOT NULL
GROUP  BY gender, season
ORDER  BY gender, products DESC;


-- ── 8. Price Tier Distribution (All 3 Platforms) ─────────────
SELECT price_tier, 'Amazon' AS platform, COUNT(*) AS products
FROM   products_amazon   WHERE price_tier IS NOT NULL GROUP BY price_tier
UNION ALL
SELECT price_tier, 'Flipkart', COUNT(*)
FROM   products_flipkart WHERE price_tier IS NOT NULL GROUP BY price_tier
UNION ALL
SELECT price_tier, 'Fashion', COUNT(*)
FROM   products_fashion  WHERE price_tier IS NOT NULL GROUP BY price_tier
ORDER  BY platform, CASE price_tier
    WHEN 'Budget'    THEN 1
    WHEN 'Mid-Range' THEN 2
    WHEN 'Premium'   THEN 3
    WHEN 'Luxury'    THEN 4
END;


-- ── 9. Top Brands by Average Rating (Amazon) ─────────────────
SELECT
    brand,
    COUNT(*)                        AS products,
    ROUND(AVG(rating), 2)           AS avg_rating,
    ROUND(AVG(price_usd), 2)        AS avg_price,
    SUM(review_count)               AS total_reviews
FROM   products_amazon
WHERE  brand IS NOT NULL AND rating IS NOT NULL
GROUP  BY brand
HAVING COUNT(*) >= 3
ORDER  BY avg_rating DESC, total_reviews DESC
LIMIT  15;


-- ── 10. ETL Pipeline Health Dashboard ────────────────────────
SELECT
    run_id,
    run_at,
    status,
    ROUND(duration_sec, 1)                      AS duration_sec,
    (row_counts->>'products_amazon')::INT        AS amazon_rows,
    (row_counts->>'products_flipkart')::INT      AS flipkart_rows,
    (row_counts->>'products_fashion')::INT       AS fashion_rows,
    (quality_report->>'total_fixed')::INT        AS issues_fixed
FROM   etl_runs
ORDER  BY run_at DESC
LIMIT  10;
