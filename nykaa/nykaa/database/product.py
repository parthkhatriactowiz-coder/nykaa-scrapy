CREATE_PRODUCT_DETAILS_TABLE = """
CREATE TABLE IF NOT EXISTS product_details (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id VARCHAR(100) NOT NULL,
    product_url TEXT NOT NULL,
    child VARCHAR(255),
    child_url TEXT,
    brand_name VARCHAR(255),
    product_name VARCHAR(500),
    sku VARCHAR(100),
    mrp DECIMAL(10, 2),
    offer_price DECIMAL(10, 2),
    rating DECIMAL(3, 2),
    discount DECIMAL(5, 2),
    review_count INT,
    rating_count INT,
    image TEXT,
    pack_size VARCHAR(100),
    file_path VARCHAR(500),
    file_hash VARCHAR(50),
    status VARCHAR(50) DEFAULT 'completed',
    scraped_at DATETIME,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    UNIQUE KEY unique_product (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

INSERT_PRODUCT_DETAILS = """
INSERT INTO product_details (
    product_id,
    product_url,
    child,
    child_url,
    brand_name,
    product_name,
    sku,
    mrp,
    offer_price,
    rating,
    discount,
    review_count,
    rating_count,
    image,
    pack_size,
    file_path,
    file_hash,
    status,
    scraped_at
)
VALUES (
    %s, %s, %s, %s, %s, %s, %s, 
    %s, %s, %s, %s, %s, %s, 
    %s, %s, %s, %s, %s, %s
)
ON DUPLICATE KEY UPDATE
    product_url = VALUES(product_url),
    child = VALUES(child),
    child_url = VALUES(child_url),
    brand_name = VALUES(brand_name),
    product_name = VALUES(product_name),
    sku = VALUES(sku),
    mrp = VALUES(mrp),
    offer_price = VALUES(offer_price),
    rating = VALUES(rating),
    discount = VALUES(discount),
    review_count = VALUES(review_count),
    rating_count = VALUES(rating_count),
    image = VALUES(image),
    pack_size = VALUES(pack_size),
    file_path = VALUES(file_path),
    file_hash = VALUES(file_hash),
    status = VALUES(status),
    scraped_at = VALUES(scraped_at)
"""

GET_PRODUCT_DETAILS_BY_PRODUCT_ID = """
SELECT * FROM product_details WHERE product_id = %s
"""

CREATE_PRODUCT_URLS_TABLE = """
CREATE TABLE IF NOT EXISTS product_urls (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id VARCHAR(100) NOT NULL,
    product_url TEXT NOT NULL,
    parent VARCHAR(255),
    parent_url TEXT,
    child VARCHAR(255),
    child_url TEXT NOT NULL,
    page INT DEFAULT 1,
    status VARCHAR(50) DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY unique_product_category (
        product_id,
        child_url(255)
    )
)
"""

INSERT_PRODUCT_URL = """
INSERT INTO product_urls (
    product_id,
    product_url,
    parent,
    parent_url,
    child,
    child_url,
    page,
    status
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
ON DUPLICATE KEY UPDATE
    product_url = VALUES(product_url),
    parent = VALUES(parent),
    parent_url = VALUES(parent_url),
    child = VALUES(child),
    page = VALUES(page),
    status = VALUES(status)
"""

GET_PROCESSING_PRODUCTS_URLS = """
SELECT
    id,
    product_id,
    product_url,
    child_url,
    status
FROM product_urls
WHERE status = 'processing'
"""

GET_PENDING_PRODUCTS_URLS = """
SELECT
    id,
    product_id,
    product_url,
    child_url,
    status
FROM product_urls
WHERE status = 'pending'
"""

UPDATE_PRODUCT_STATUS = """
UPDATE product_urls
SET status = %s
WHERE id = %s
"""

UPDATE_PRODUCT_STATUS_BY_PRODUCT_ID = """
UPDATE product_urls
SET status = %s
WHERE product_id = %s
"""