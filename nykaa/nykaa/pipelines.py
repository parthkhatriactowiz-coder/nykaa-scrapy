from nykaa.database.connection import create_database, get_connection
from nykaa.database.category import (
    CREATE_CATEGORY_TABLE,
    INSERT_CATEGORY,
    UPDATE_CATEGORY_STATUS,
    RESET_PROCESSING_CATEGORY_URLS,
)
from nykaa.database.product import (
    CREATE_PRODUCT_URLS_TABLE,
    CREATE_PRODUCT_DETAILS_TABLE,
    INSERT_PRODUCT_URL,
    INSERT_PRODUCT_DETAILS,
    UPDATE_PRODUCT_STATUS,
    UPDATE_PRODUCT_STATUS_BY_PRODUCT_ID,
)
from nykaa.items import NykaaItem, NykaaProductItem, NykaaProductDetailsItem


class NykaaPipeline:
    """Data pipeline for storing scraped data"""

    def open_spider(self, spider):
        """Initialize database connection and prepare tables."""

        create_database()

        self.connection = get_connection(database="nykaa_scrapy")

        self.cursor = self.connection.cursor()

        self.cursor.execute(CREATE_CATEGORY_TABLE)
        self.cursor.execute(CREATE_PRODUCT_URLS_TABLE)
        self.cursor.execute(CREATE_PRODUCT_DETAILS_TABLE)

        self.cursor.execute(RESET_PROCESSING_CATEGORY_URLS)

        self.connection.commit()

        spider.logger.info(
            "Database initialized - processing categories reset to pending"
        )

        spider.pipeline = self

    def process_item(self, item, spider):
        """Process items and store them in the database."""

        if isinstance(item, NykaaItem):
            self._save_category(item)

        elif isinstance(item, NykaaProductItem):
            self._save_product(item, spider)

        elif isinstance(item, NykaaProductDetailsItem):
            self._save_product_details(item, spider)

        return item

    def _save_category(self, item):
        """Save or update category information."""

        self.cursor.execute(
            INSERT_CATEGORY,
            (
                item.parent,
                item.parent_url,
                item.child,
                item.child_url,
                item.status,
            ),
        )

        self.connection.commit()

    def mark_category_processing(self, child_url):
        """Mark category as currently being processed."""

        self.cursor.execute(
            UPDATE_CATEGORY_STATUS,
            ("processing", child_url),
        )

        self.connection.commit()

    def mark_category_completed(self, child_url):
        """Mark category as completed."""

        self.cursor.execute(
            UPDATE_CATEGORY_STATUS,
            ("completed", child_url),
        )

        self.connection.commit()

    def mark_category_pending(self, child_url):
        """Mark category as pending."""

        self.cursor.execute(
            UPDATE_CATEGORY_STATUS,
            ("pending", child_url),
        )

        self.connection.commit()

    def _save_product(self, item, spider):
        """Save or update product URL information."""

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
            ),
        )

        self.connection.commit()

        spider.stats["success"] += 1

        if spider.stats["success"] % 100 == 0:
            spider.logger.info(f"Database: {spider.stats['success']} products stored")

    def _save_product_details(self, item, spider):
        """Save product details information."""
        
        try:
            self.cursor.execute(
                INSERT_PRODUCT_DETAILS,
                (
                    item.product_id,
                    item.product_url,
                    item.child,
                    item.child_url,
                    item.brand_name,
                    item.product_name,
                    item.sku,
                    item.mrp,
                    item.offer_price,
                    item.rating,
                    item.discount,
                    item.review_count,
                    item.rating_count,
                    item.image,
                    item.pack_size,
                    item.file_path,
                    item.file_hash,
                    item.status,
                    item.scraped_at,
                ),
            )

            self.connection.commit()
            
            spider.logger.info(
                f"Product details saved for product_id={item.product_id}"
            )
            
        except Exception as e:
            spider.logger.error(
                f"Failed to save product details for {item.product_id}: {e}"
            )
            # Rollback on error
            self.connection.rollback()

    def mark_product_processing(self, id):
        """Mark product as currently being processed."""

        self.cursor.execute(
            UPDATE_PRODUCT_STATUS,
            ("processing", id),
        )

        self.connection.commit()

    def mark_product_completed(self, id):
        """Mark product as completed."""

        self.cursor.execute(
            UPDATE_PRODUCT_STATUS,
            ("completed", id),
        )

        self.connection.commit()

    def mark_product_pending(self, id):
        """Mark product as pending."""

        self.cursor.execute(
            UPDATE_PRODUCT_STATUS,
            ("pending", id),
        )

        self.connection.commit()

    def mark_product_completed_by_product_id(self, product_id):
        """Mark EVERY row sharing this product_id as completed. """
        self.cursor.execute(
            UPDATE_PRODUCT_STATUS_BY_PRODUCT_ID,
            ("completed", product_id),
        )

        self.connection.commit()

    def mark_product_pending_by_product_id(self, product_id):
        """Mark every row sharing this product_id as pending (see above)."""

        self.cursor.execute(
            UPDATE_PRODUCT_STATUS_BY_PRODUCT_ID,
            ("pending", product_id),
        )

        self.connection.commit()

    def mark_product_processing_by_product_id(self, product_id):
        """Mark every row sharing this product_id as processing (see above)."""

        self.cursor.execute(
            UPDATE_PRODUCT_STATUS_BY_PRODUCT_ID,
            ("processing", product_id),
        )

        self.connection.commit()

    def close_spider(self, spider):
        """Close database connection."""

        self.cursor.close()
        self.connection.close()

        spider.logger.info("Database connection closed")