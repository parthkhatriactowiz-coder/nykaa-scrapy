from nykaa.database.connection import create_database, get_connection
from nykaa.database.category import (
    CREATE_CATEGORY_TABLE,
    INSERT_CATEGORY,
    UPDATE_CATEGORY_STATUS,
    RESET_PROCESSING_CATEGORY_URLS,
)
from nykaa.database.product import (
    CREATE_PRODUCT_URLS_TABLE,
    INSERT_PRODUCT_URL,
    UPDATE_PRODUCT_STATUS,
)
from nykaa.items import NykaaItem, NykaaProductItem


class NykaaPipeline:
    """Data pipeline for storing scraped data"""

    def open_spider(self, spider):
        """
        Initialize database connection and prepare tables
        
        Args:
            spider: Scrapy spider instance
        """
        create_database()
        
        self.connection = get_connection(database="nykaa_scrapy")
        self.cursor = self.connection.cursor()
        
        # Create tables if they don't exist
        self.cursor.execute(CREATE_CATEGORY_TABLE)
        self.cursor.execute(CREATE_PRODUCT_URLS_TABLE)
        
        # Reset interrupted categories from previous runs
        self.cursor.execute(RESET_PROCESSING_CATEGORY_URLS)
        self.connection.commit()
        
        spider.logger.info("Database initialized - processing categories reset to pending")
        
        # Store pipeline reference in spider for status updates
        spider.pipeline = self

    def process_item(self, item, spider):
        """
        Process items and store in database
        
        Args:
            item: Scraped item (NykaaItem or NykaaProductItem)
            spider: Scrapy spider instance
            
        Returns:
            The processed item
        """
        if isinstance(item, NykaaItem):
            self._save_category(item)
            
        elif isinstance(item, NykaaProductItem):
            self._save_product(item, spider)
        
        return item

    def _save_category(self, item):
        """Save or update category information"""
        self.cursor.execute(
            INSERT_CATEGORY,
            (
                item.parent,
                item.parent_url,
                item.child,
                item.child_url,
                item.status,
            )
        )
        self.connection.commit()

    def _save_product(self, item, spider):
        """Save or update product information"""
        self.cursor.execute(
            INSERT_PRODUCT_URL,
            (
                item.product_id,
                item.product_url,
                item.parent,
                item.parent_url,
                item.child,
                item.child_url,
                item.page,
                item.status,
            )
        )
        self.connection.commit()
        spider.stats["success"] += 1
        
        # Log progress periodically
        if spider.stats["success"] % 100 == 0:
            spider.logger.info(
                f"Database: {spider.stats['success']} products stored"
            )

    def mark_category_processing(self, child_url):
        """Mark category as currently being processed"""
        self.cursor.execute(
            UPDATE_CATEGORY_STATUS,
            ("processing", child_url)
        )
        self.connection.commit()

    def mark_category_completed(self, child_url):
        """Mark category as fully processed"""
        self.cursor.execute(
            UPDATE_CATEGORY_STATUS,
            ("completed", child_url)
        )
        self.connection.commit()

    def mark_category_pending(self, child_url):
        """Mark category as pending (for future retry)"""
        self.cursor.execute(
            UPDATE_CATEGORY_STATUS,
            ("pending", child_url)
        )
        self.connection.commit()

    def update_product_status(self, product_id, child_url, status):
        """Update individual product status"""
        self.cursor.execute(
            UPDATE_PRODUCT_STATUS,
            (status, product_id, child_url)
        )
        self.connection.commit()

    def close_spider(self, spider):
        self.cursor.close()
        self.connection.close()
        spider.logger.info("Database connection closed")