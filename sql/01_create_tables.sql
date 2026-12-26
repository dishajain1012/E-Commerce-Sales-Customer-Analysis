-- =====================================================================
-- 01_create_tables.sql
-- Purpose : Create the relational schema for the 'ecommerce_analytics'
--           PostgreSQL database using the cleaned Olist CSV tables.
-- Notes   : Tables are ordered so parent tables exist before child
--           tables that reference them with FOREIGN KEY constraints.
-- =====================================================================

-- Drop child tables first so the script can be re-run safely if needed
DROP TABLE IF EXISTS reviews CASCADE;
DROP TABLE IF EXISTS payments CASCADE;
DROP TABLE IF EXISTS order_items CASCADE;
DROP TABLE IF EXISTS orders CASCADE;
DROP TABLE IF EXISTS products CASCADE;
DROP TABLE IF EXISTS sellers CASCADE;
DROP TABLE IF EXISTS customers CASCADE;
DROP TABLE IF EXISTS geolocation CASCADE;

-- ---------------------------------------------------------------------
-- 1. Geolocation Lookup (1 row per 5-digit zip code prefix)
-- ---------------------------------------------------------------------
CREATE TABLE geolocation (
    geolocation_zip_code_prefix VARCHAR(5) PRIMARY KEY,
    geolocation_lat             DOUBLE PRECISION,
    geolocation_lng             DOUBLE PRECISION,
    geolocation_city            VARCHAR(100),
    geolocation_state           CHAR(2)
);

-- ---------------------------------------------------------------------
-- 2. Customers
-- Note: customer_id changes per order; customer_unique_id identifies
--       the actual person across repeat purchases.
-- ---------------------------------------------------------------------
CREATE TABLE customers (
    customer_id              VARCHAR(50) PRIMARY KEY,
    customer_unique_id       VARCHAR(50) NOT NULL,
    customer_zip_code_prefix VARCHAR(5),
    customer_city            VARCHAR(100),
    customer_state           CHAR(2)
);

CREATE INDEX idx_customers_unique_id ON customers(customer_unique_id);
CREATE INDEX idx_customers_state ON customers(customer_state);

-- ---------------------------------------------------------------------
-- 3. Sellers
-- ---------------------------------------------------------------------
CREATE TABLE sellers (
    seller_id              VARCHAR(50) PRIMARY KEY,
    seller_zip_code_prefix VARCHAR(5),
    seller_city            VARCHAR(100),
    seller_state           CHAR(2)
);

CREATE INDEX idx_sellers_state ON sellers(seller_state);

-- ---------------------------------------------------------------------
-- 4. Products (includes English category translation)
-- ---------------------------------------------------------------------
CREATE TABLE products (
    product_id                    VARCHAR(50) PRIMARY KEY,
    product_category_name         VARCHAR(100),
    product_name_length           DOUBLE PRECISION,
    product_description_length    DOUBLE PRECISION,
    product_photos_qty            DOUBLE PRECISION,
    product_weight_g              DOUBLE PRECISION,
    product_length_cm             DOUBLE PRECISION,
    product_height_cm             DOUBLE PRECISION,
    product_width_cm              DOUBLE PRECISION,
    product_category_name_english VARCHAR(100)
);

CREATE INDEX idx_products_category_en ON products(product_category_name_english);

-- ---------------------------------------------------------------------
-- 5. Orders (includes precomputed delivery KPIs for easy querying)
-- ---------------------------------------------------------------------
CREATE TABLE orders (
    order_id                      VARCHAR(50) PRIMARY KEY,
    customer_id                   VARCHAR(50) NOT NULL REFERENCES customers(customer_id),
    order_status                  VARCHAR(25) NOT NULL,
    order_purchase_timestamp      TIMESTAMP NOT NULL,
    order_approved_at             TIMESTAMP,
    order_delivered_carrier_date  TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP,
    delivery_days                 NUMERIC(10, 2),
    estimated_delivery_days       NUMERIC(10, 2),
    delay_days                    NUMERIC(10, 2),
    is_late                       BOOLEAN,
    order_year                    INTEGER,
    order_month                   VARCHAR(7)
);

CREATE INDEX idx_orders_customer_id ON orders(customer_id);
CREATE INDEX idx_orders_status ON orders(order_status);
CREATE INDEX idx_orders_month ON orders(order_month);

-- ---------------------------------------------------------------------
-- 6. Order Items (1 row per item within an order)
-- ---------------------------------------------------------------------
CREATE TABLE order_items (
    order_id            VARCHAR(50) NOT NULL REFERENCES orders(order_id),
    order_item_id       INTEGER NOT NULL,
    product_id          VARCHAR(50) NOT NULL REFERENCES products(product_id),
    seller_id           VARCHAR(50) NOT NULL REFERENCES sellers(seller_id),
    shipping_limit_date TIMESTAMP,
    price               NUMERIC(12, 2) NOT NULL CHECK (price > 0),
    freight_value       NUMERIC(12, 2) NOT NULL CHECK (freight_value >= 0),
    item_total_value    NUMERIC(12, 2) NOT NULL,
    PRIMARY KEY (order_id, order_item_id)
);

CREATE INDEX idx_order_items_product_id ON order_items(product_id);
CREATE INDEX idx_order_items_seller_id ON order_items(seller_id);

-- ---------------------------------------------------------------------
-- 7. Payments (an order may have multiple payment rows/installments)
-- ---------------------------------------------------------------------
CREATE TABLE payments (
    order_id             VARCHAR(50) NOT NULL REFERENCES orders(order_id),
    payment_sequential   INTEGER NOT NULL,
    payment_type         VARCHAR(30) NOT NULL,
    payment_installments INTEGER,
    payment_value        NUMERIC(12, 2) NOT NULL CHECK (payment_value >= 0),
    PRIMARY KEY (order_id, payment_sequential)
);

CREATE INDEX idx_payments_type ON payments(payment_type);

-- ---------------------------------------------------------------------
-- 8. Reviews (customer ratings and text feedback)
-- ---------------------------------------------------------------------
CREATE TABLE reviews (
    review_id               VARCHAR(50) NOT NULL,
    order_id                VARCHAR(50) NOT NULL REFERENCES orders(order_id),
    review_score            INTEGER NOT NULL CHECK (review_score BETWEEN 1 AND 5),
    review_comment_title    TEXT,
    review_comment_message  TEXT,
    review_creation_date    TIMESTAMP,
    review_answer_timestamp TIMESTAMP,
    PRIMARY KEY (review_id, order_id)
);

CREATE INDEX idx_reviews_order_id ON reviews(order_id);
CREATE INDEX idx_reviews_score ON reviews(review_score);
