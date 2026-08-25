import scrapy
from nykaa.utils import (
    ProxyManager,
    ProxyLoader,
    CookieManager,
)
import time
import json
from twisted.internet import reactor, defer
from nykaa.database.connection import get_connection
from nykaa.database.product import (
    GET_PENDING_PRODUCTS_URLS,
    GET_PROCESSING_PRODUCTS_URLS,
)
from nykaa.utils.product_detail_parsor import ProductDetailPreloadedStateExtractor
from nykaa.items import NykaaProductDetailsItem
from datetime import datetime


class GetProductDetailsSpider(scrapy.Spider):
    name = "get_product_details"
    allowed_domains = ["nykaa.com"]
    start_urls = ["https://nykaa.com"]
    handle_httpstatus_list = [403, 429, 500, 502, 503]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.proxy_manager = ProxyManager()
        self.cookie_manager = CookieManager()
        self.load_proxies()
        self.stats = {
            "requests": 0,
            "success": 0,
            "blocked": 0,
            "start_time": time.time(),
        }
        self.pipeline = None
        self.max_retries = 5  # Increased to match the warning (1/5)
        self.headers = None
        self.cookie_refresh_count = 0
        self.max_cookie_refresh = 3

    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super().from_crawler(crawler, *args, **kwargs)
        spider.max_retries = crawler.settings.getint("RETRY_TIMES", 5)
        return spider

    def load_proxies(self):
        """Load proxies from JSON configuration file"""
        proxy_file_path = (
            r"C:\Users\parth.khatri\Desktop\github\nykaa-scrapy\nykaa\proxyList.json"
        )
        proxies = ProxyLoader.load_from_json_file(proxy_file_path)

        if proxies:
            self.proxy_manager.load_proxies(proxies)
            self.logger.info(f"Proxy pool initialized with {len(proxies)} proxies")

    def _get_headers(self, refresh_cookies=False):
        """
        Generate request headers with cookies - uses cached headers when possible
        """
        if refresh_cookies or not self.headers:
            self.cookie_refresh_count += 1
            self.logger.info(
                f"Refreshing cookies (attempt {self.cookie_refresh_count}/{self.max_cookie_refresh})"
            )

            if self.cookie_refresh_count > self.max_cookie_refresh:
                self.logger.warning(
                    "Max cookie refresh attempts reached - using existing cookies"
                )
                refresh_cookies = False

            cookies, _ = self.cookie_manager.fetch_nykaa_cookies_and_headers(
                refresh_cookies
            )
            cookie_string = self.cookie_manager.get_cookie_string(cookies)
            self.headers = self.cookie_manager.get_full_headers(cookie_string)
        else:
            # Use cached headers
            cookies = self.cookie_manager.get_cookies()
            cookie_string = self.cookie_manager.get_cookie_string(cookies)
            if not self.headers:
                self.headers = self.cookie_manager.get_full_headers(cookie_string)

        return self.headers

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

    def parse(self, response):
        """Parse the product page - removed async to work with Scrapy properly"""
        meta = response.meta

        self.stats["requests"] += 1

        self.logger.info(
            f"[REQUEST {self.stats['requests']}] Response received: status={response.status} "
            f"product_id={meta['product_id']} retry_count={meta.get('retry_count', 0)} "
            f"url={meta['product_url']}"
        )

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

        if response.status == 200:
            self.logger.debug(
                f"Status 200 - handing off to extraction for product_id={meta['product_id']}"
            )
            return self._extract_product_details(response, meta)

        elif response.status in [403, 429]:
            self.logger.debug(
                f"Status {response.status} - treating as blocked for product_id={meta['product_id']}"
            )
            return self._handle_blocked(response, meta)

        elif response.status >= 500:
            self.logger.debug(
                f"Status {response.status} - treating as server error for product_id={meta['product_id']}"
            )
            return self._handle_server_error(response, meta)

        else:
            self.logger.warning(
                f"Unhandled status {response.status} for product_id={meta['product_id']} "
                f"- no branch matched, nothing will happen to this request"
            )
            if self.pipeline:
                self.pipeline.mark_product_pending_by_product_id(meta["product_id"])

    def _extract_product_details(self, response, meta):
        """Extract product details from the response"""
        self.logger.info(f"Starting extraction for product_id={meta['product_id']}")

        product_data = ProductDetailPreloadedStateExtractor.extract(response.text)

        if not product_data:
            self.logger.warning(
                f"No preloaded state found for product_id={meta['product_id']} "
                f"url={meta['product_url']} (response length={len(response.text)} chars) "
                f"- page may be a challenge/CAPTCHA page despite status 200"
            )
            if self.pipeline:
                self.pipeline.mark_product_pending_by_product_id(meta["product_id"])
                self.logger.debug(
                    f"DB status -> pending for product_id={meta['product_id']} (extraction failed)"
                )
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
        else:
            self.logger.warning(
                "Pipeline not available - product details not saved to DB"
            )

        self.logger.info(f"Completed processing product_id={meta['product_id']}")

    def _handle_blocked(self, response, meta):
        """Handle blocked requests (403, 429)"""
        self.stats["blocked"] += 1
        retry_count = meta.get("retry_count", 0)

        if retry_count >= self.max_retries:
            self.logger.error(
                f"Max retries ({self.max_retries}) exceeded for product_id={meta['product_id']} "
                f"url={meta['product_url']} - giving up, marking pending"
            )
            if self.pipeline:
                self.pipeline.mark_product_pending_by_product_id(meta["product_id"])
            return

        wait_time = 2 ** (
            retry_count + 1
        )  # More aggressive backoff: 2s, 4s, 8s, 16s, 32s
        self.logger.warning(
            f"Blocked (status {response.status}) product_id={meta['product_id']} "
            f"- retry {retry_count + 1}/{self.max_retries} after {wait_time}s"
        )

        # Only refresh cookies on first retry, then use cached
        refresh = retry_count == 0
        headers = self._get_headers(refresh_cookies=refresh)

        # Return a list containing the delayed request
        d = defer.Deferred()
        reactor.callLater(wait_time, d.callback, None)

        def create_request(_):
            return scrapy.Request(
                url=response.url,
                headers=headers,
                callback=self.parse,
                meta={
                    **meta,
                    "retry_count": retry_count + 1,
                    "proxy": self.proxy_manager.get_proxy(),
                },
                dont_filter=True,
                errback=self.handle_error,
            )

        d.addCallback(create_request)
        # Wrap in a list to make it iterable
        return [d]

    def _handle_server_error(self, response, meta):
        """Handle server errors (500+)"""
        retry_count = meta.get("retry_count", 0)

        if retry_count >= self.max_retries:
            self.logger.error(
                f"Max retries ({self.max_retries}) exceeded for product_id={meta['product_id']} "
                f"url={meta['product_url']}"
            )
            if self.pipeline:
                self.pipeline.mark_product_pending_by_product_id(meta["product_id"])
            return

        wait_time = 2 ** (
            retry_count + 1
        )  # More aggressive backoff: 2s, 4s, 8s, 16s, 32s
        self.logger.warning(
            f"Server error (status {response.status}) for product_id={meta['product_id']} "
            f"- retry {retry_count + 1}/{self.max_retries} in {wait_time}s"
        )

        # Return a list containing the delayed request
        d = defer.Deferred()
        reactor.callLater(wait_time, d.callback, None)

        def create_request(_):
            return scrapy.Request(
                url=response.url,
                headers=self.headers,
                callback=self.parse,
                meta={
                    **meta,
                    "retry_count": retry_count + 1,
                    "proxy": self.proxy_manager.get_proxy(),
                },
                dont_filter=True,
                errback=self.handle_error,
            )

        d.addCallback(create_request)
        # Wrap in a list to make it iterable
        return [d]

    def handle_error(self, failure):
        """Handle request failures"""
        request = failure.request
        meta = request.meta
        retry_count = meta.get("retry_count", 0)

        self.logger.error(
            f"Request failed for product_id={meta['product_id']} "
            f"url={meta['product_url']}: {failure.value}"
        )

        if retry_count < self.max_retries:
            wait_time = 2 ** (retry_count + 1)
            self.logger.info(
                f"Retrying (attempt {retry_count + 1}/{self.max_retries}) for "
                f"product_id={meta['product_id']} in {wait_time}s"
            )

            d = defer.Deferred()
            reactor.callLater(wait_time, d.callback, None)

            def create_request(_):
                return scrapy.Request(
                    url=request.url,
                    headers=self.headers,
                    callback=self.parse,
                    meta={
                        **meta,
                        "retry_count": retry_count + 1,
                        "proxy": self.proxy_manager.get_proxy(),
                    },
                    dont_filter=True,
                    errback=self.handle_error,
                )

            d.addCallback(create_request)
            return [d]
        else:
            self.logger.error(
                f"Max retries exceeded for product_id={meta['product_id']} "
                f"url={meta['product_url']}"
            )
            if self.pipeline:
                self.pipeline.mark_product_pending_by_product_id(meta["product_id"])
