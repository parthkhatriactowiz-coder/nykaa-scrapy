import scrapy
from datetime import datetime
from nykaa.database.connection import get_connection
from nykaa.database.product import (
    GET_PENDING_PRODUCTS_URLS,
    GET_PROCESSING_PRODUCTS_URLS,
)
from nykaa.utils.product_detail_parsor import ProductDetailPreloadedStateExtractor
from nykaa.items import NykaaProductDetailsItem
from nykaa.spiders.base_spider import NykaaBaseSpider


class GetProductDetailsSpider(NykaaBaseSpider):
    name = "get_product_details"
    start_urls = ["https://nykaa.com"]
    default_max_retries = 5

    async def start(self):
        """Initialize scraping process - this is the correct method name for Scrapy"""
        self.logger.info("=" * 80)
        self.logger.info("STARTING PRODUCT DETAILS SCRAPER")
        self.logger.info("=" * 80)

        self.headers = self._get_headers(refresh_cookies=True)

        connection = get_connection("nykaa_scrapy")
        cursor = connection.cursor(dictionary=True)

        cursor.execute(GET_PROCESSING_PRODUCTS_URLS)
        processing_products = cursor.fetchall()

        if processing_products:
            self.logger.info(
                f"Found {len(processing_products)} interrupted products - resuming"
            )

        cursor.execute(GET_PENDING_PRODUCTS_URLS)
        pending_products = cursor.fetchall()

        self.logger.info(f"Found {len(pending_products)} pending products")

        products = processing_products + pending_products

        cursor.close()
        connection.close()

        self.logger.info(f"Retrieved {len(products)} products for processing")

        if not products:
            self.logger.warning("No pending or interrupted products found")
            return

        self.logger.info(f"Starting to process {len(products)} products...")

        for idx, product in enumerate(products, 1):
            yield scrapy.Request(
                url=product["product_url"],
                headers=self.headers,
                callback=self.parse,
                meta={
                    "id": product["id"],
                    "product_id": product["product_id"],
                    "product_url": product["product_url"],
                    "child_url": product["child_url"],
                    "retry_count": 0,
                    "proxy": self.proxy_manager.get_proxy(),
                },
                errback=self.handle_error,
            )

    def get_log_identifier(self, meta):
        return f"product_id={meta.get('product_id', 'unknown')}"

    def pre_parse(self, response):
        meta = response.meta
        if self.pipeline:
            self.pipeline.mark_product_processing_by_product_id(meta["product_id"])
            self.logger.debug(
                f"DB status -> processing for product_id={meta['product_id']}"
            )
        else:
            self.logger.warning(
                "self.pipeline is not set - product status will NOT be "
                "updated in the DB. Check that NykaaPipeline is enabled "
                "in ITEM_PIPELINES in settings.py."
            )

    def mark_item_pending(self, meta):
        if self.pipeline:
            self.pipeline.mark_product_pending_by_product_id(meta["product_id"])

    def parse_success(self, response):
        meta = response.meta
        self.logger.info(f"Starting extraction for product_id={meta['product_id']}")

        product_data = ProductDetailPreloadedStateExtractor.extract(response.text)

        if not product_data:
            self.logger.warning(
                f"No preloaded state found for product_id={meta['product_id']} "
                f"url={meta['product_url']} (response length={len(response.text)} chars) "
                f"- page may be a challenge/CAPTCHA page despite status 200"
            )
            self.mark_item_pending(meta)
            return

        self.logger.info(
            f"Extraction succeeded for product_id={meta['product_id']} - parsing details"
        )

        product_details = ProductDetailPreloadedStateExtractor.extract_product_details(
            product_data
        )

        file_path = None
        file_hash = None

        try:
            product_url = meta.get("product_url", "")
            slug = product_url.split("/")[-1] if "/" in product_url else product_url
            if not slug:
                slug = meta["product_id"]

            file_path, file_hash = ProductDetailPreloadedStateExtractor.save_page_html(
                response.text, slug, meta["product_id"]
            )
            self.logger.info(f"HTML saved to: {file_path} (hash: {file_hash})")
        except Exception as e:
            self.logger.error(f"Failed to save HTML for {meta['product_id']}: {e}")

        item = NykaaProductDetailsItem(
            product_id=meta["product_id"],
            product_url=meta["product_url"],
            child=meta.get("child", ""),
            child_url=meta.get("child_url", ""),
            brand_name=product_details.get("brand_name", ""),
            product_name=product_details.get("name", ""),
            sku=product_details.get("sku", ""),
            mrp=float(product_details.get("mrp", 0.0) or 0.0),
            offer_price=float(product_details.get("offer_price", 0.0) or 0.0),
            rating=float(product_details.get("rating", 0.0) or 0.0),
            discount=float(product_details.get("discount", 0.0) or 0.0),
            review_count=int(product_details.get("review_count", 0) or 0),
            rating_count=int(product_details.get("rating_count", 0) or 0),
            image=product_details.get("image", ""),
            pack_size=product_details.get("pack_size", ""),
            file_path=file_path or "",
            file_hash=file_hash or "",
            status="completed",
            scraped_at=datetime.now().isoformat(),
        )

        if self.pipeline:
            self.pipeline.process_item(item, self)
            self.logger.info(
                f"Product details saved to database for product_id={meta['product_id']} "
                f"(category: {meta.get('child', 'N/A')})"
            )

            self.pipeline.mark_product_completed_by_product_id(meta["product_id"])
            self.logger.info(
                f"DB status -> completed for product_id={meta['product_id']}"
            )
            self.stats["success"] += 1
        else:
            self.logger.warning(
                "Pipeline not available - product details not saved to DB"
            )

        self.logger.info(f"Completed processing product_id={meta['product_id']}")
