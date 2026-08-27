import scrapy
from nykaa.database.connection import get_connection
from nykaa.database.category import (
    GET_PENDING_CATEGORY_URLS,
    GET_PROCESSING_CATEGORY_URLS,
)
from nykaa.utils import (
    PreloadedStateExtractor,
    ProductParser,
    URLBuilder,
)
from nykaa.items import NykaaProductItem
from nykaa.spiders.base_spider import NykaaBaseSpider


class GetProductUrlsSpider(NykaaBaseSpider):
    name = "get_product_urls"
    default_max_retries = 3

    async def start(self):
        """Initialize scraping process"""
        self.headers = self._get_headers(refresh_cookies=True)

        connection = get_connection("nykaa_scrapy")
        cursor = connection.cursor(dictionary=True)

        cursor.execute(GET_PROCESSING_CATEGORY_URLS)
        categories = cursor.fetchall()

        if categories:
            self.logger.info(
                f"Found {len(categories)} interrupted categories - resuming"
            )
        else:
            cursor.execute(GET_PENDING_CATEGORY_URLS)
            categories = cursor.fetchall()

        cursor.close()
        connection.close()

        self.logger.info(f"Retrieved {len(categories)} categories for processing")

        if not categories:
            self.logger.warning("No pending or interrupted categories found")
            return

        for category in categories:
            if self.pipeline:
                self.pipeline.mark_category_processing(category["child_url"])

            self.logger.info(f"Processing category: {category['child']}")

            yield scrapy.Request(
                url=category["child_url"],
                headers=self.headers,
                callback=self.parse,
                meta={
                    "parent": category["parent"],
                    "parent_url": category["parent_url"],
                    "child": category["child"],
                    "child_url": category["child_url"],
                    "page": 1,
                    "retry_count": 0,
                    "proxy": self.proxy_manager.get_proxy(),
                },
                errback=self.handle_error,
            )

    def get_log_identifier(self, meta):
        return f"category={meta.get('child', 'unknown')} page={meta.get('page', 1)}"

    def mark_item_pending(self, meta):
        if self.pipeline:
            self.pipeline.mark_category_pending(meta["child_url"])

    def parse_success(self, response):
        meta = response.meta
        listing_data = PreloadedStateExtractor.extract(response.text)
        if not listing_data:
            self.logger.warning(f"No preloaded state found for: {meta['child']}")
            return

        products = ProductParser.parse_products(listing_data)

        total_pages = PreloadedStateExtractor.get_total_pages(listing_data, response.text)
        total_products = PreloadedStateExtractor.get_total_products(listing_data)
        current_page = meta["page"]

        self.logger.info(
            f"📄 {meta['child']} - Page {current_page}/{total_pages} - "
            f"Found {len(products)} products - Total products: {total_products}"
        )

        for product in products:
            product_id = ProductParser.extract_product_id(product["url"])
            if product_id:
                yield NykaaProductItem(
                    product_id=product_id,
                    product_url=product["url"],
                    parent=meta["parent"],
                    parent_url=meta["parent_url"],
                    child=meta["child"],
                    child_url=meta["child_url"],
                    page=current_page,
                    status="pending",
                )

        # Next page
        if current_page < total_pages:
            next_page = current_page + 1
            self.logger.info(f"➡️ {meta['child']} - Navigating to page {next_page}")
            yield self._build_next_page_request(response, meta, next_page)
        else:
            if self.pipeline:
                self.pipeline.mark_category_completed(meta["child_url"])
            self.logger.info(
                f"✅ Category completed: {meta['child']} "
                f"({self.stats['success']} total products, {total_pages} pages)"
            )

    def _build_next_page_request(self, response, meta, next_page):
        """Build request for next page"""
        next_url = URLBuilder.build_page_url(response.url, next_page)

        return scrapy.Request(
            url=next_url,
            headers=self.headers,
            callback=self.parse,
            meta={
                **meta,
                "page": next_page,
                "retry_count": 0,
                "proxy": self.proxy_manager.get_proxy(),
            },
            errback=self.handle_error,
        )
