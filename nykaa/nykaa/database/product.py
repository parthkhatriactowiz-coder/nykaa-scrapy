CREATE_PRODUCT_URLS_TABLE = """
CREATE TABLE IF NOT EXISTS product_urls (
    id INT AUTO_INCREMENT PRIMARY KEY,
    product_id VARCHAR(100) NOT NULL,
    product_url TEXT NOT NULL,
    parent VARCHAR(255),
    parent_url TEXT,
    child VARCHAR(255),
    child_url TEXT NOT NULL,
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
    child_url
)
VALUES (
    %s,
    %s,
    %s,
    %s,
    %s,
    %s
)
ON DUPLICATE KEY UPDATE
    product_url = VALUES(product_url),
    parent = VALUES(parent),
    parent_url = VALUES(parent_url),
    child = VALUES(child)
"""
