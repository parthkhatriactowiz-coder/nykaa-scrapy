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


GET_PRODUCTS_BY_CATEGORY = """
SELECT 
    id,
    product_id,
    product_url,
    parent,
    parent_url,
    child,
    child_url,
    page,
    status
FROM product_urls
WHERE child_url = %s
"""


GET_PRODUCTS_BY_STATUS = """
SELECT 
    id,
    product_id,
    product_url,
    parent,
    parent_url,
    child,
    child_url,
    page,
    status
FROM product_urls
WHERE status = %s
"""


UPDATE_PRODUCT_STATUS = """
UPDATE product_urls
SET status = %s
WHERE product_id = %s AND child_url = %s
"""