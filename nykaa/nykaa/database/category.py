CREATE_CATEGORY_TABLE = """
CREATE TABLE IF NOT EXISTS category_urls (
    id INT AUTO_INCREMENT PRIMARY KEY,

    parent VARCHAR(255),
    parent_url VARCHAR(1000),

    child VARCHAR(255),
    child_url VARCHAR(768) UNIQUE,

    status VARCHAR(50) DEFAULT 'pending',

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


INSERT_CATEGORY = """
INSERT INTO category_urls (
    parent,
    parent_url,
    child,
    child_url,
    status
)
VALUES (%s, %s, %s, %s, %s)

ON DUPLICATE KEY UPDATE
    parent = VALUES(parent),
    parent_url = VALUES(parent_url),
    child = VALUES(child),
    child_url = VALUES(child_url),
    status = VALUES(status)
"""


UPDATE_CATEGORY_STATUS = """
UPDATE category_urls
SET status = %s
WHERE child_url = %s
"""


GET_CATEGORY_URLS = """
SELECT
    id,
    parent,
    parent_url,
    child,
    child_url,
    status
FROM category_urls
WHERE child_url IS NOT NULL
"""


GET_PENDING_CATEGORY_URLS = """
SELECT
    id,
    parent,
    parent_url,
    child,
    child_url,
    status
FROM category_urls
WHERE child_url IS NOT NULL
  AND status = 'pending'
"""


GET_PROCESSING_CATEGORY_URLS = """
SELECT
    id,
    parent,
    parent_url,
    child,
    child_url,
    status
FROM category_urls
WHERE child_url IS NOT NULL
  AND status = 'processing'
"""


RESET_PROCESSING_CATEGORY_URLS = """
UPDATE category_urls
SET status = 'pending'
WHERE status = 'processing'
"""