import scrapy
import time
from nykaa.database.connection import get_connection
from nykaa.database.category import (
    GET_PENDING_CATEGORY_URLS,
    GET_PROCESSING_CATEGORY_URLS,
)
from nykaa.utils import (
    PreloadedStateExtractor,
    ProductParser,
    URLBuilder,
    ProxyManager,
    ProxyLoader,
    CookieManager,
)
from nykaa.items import NykaaProductItem


class GetProductUrlsSpider(scrapy.Spider):
    name = "get_product_urls"
    allowed_domains = ["nykaa.com"]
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
        self.max_retries = 3  # Reduced from 5 to 3
        self.headers = None  # Cache headers
        self.cookie_refresh_count = 0
        self.max_cookie_refresh = 3  # Only refresh cookies 3 times

    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super().from_crawler(crawler, *args, **kwargs)
        spider.max_retries = crawler.settings.getint("RETRY_TIMES", 3)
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

    def parse(self, response):
        meta = response.meta
        self.stats["requests"] += 1

        if response.status == 200:
            return self._extract_products(response, meta)
        elif response.status in [403, 429]:
            return self._handle_blocked(response, meta)
        elif response.status >= 500:
            return self._handle_server_error(response, meta)

    def _extract_products(self, response, meta):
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

    def _handle_blocked(self, response, meta):
        self.stats["blocked"] += 1
        retry_count = meta.get("retry_count", 0)

        if retry_count >= self.max_retries:
            self.logger.error(
                f"Max retries exceeded for {meta['child']} page {meta['page']}"
            )
            if self.pipeline:
                self.pipeline.mark_category_pending(meta["child_url"])
            return

        wait_time = 2**retry_count
        self.logger.warning(
            f"Request blocked (status {response.status}) for {meta['child']} "
            f"page {meta['page']} - retry {retry_count + 1}/{self.max_retries} in {wait_time}s"
        )

        time.sleep(wait_time)

        # Only refresh cookies on first retry, then use cached
        refresh = retry_count == 0
        headers = self._get_headers(refresh_cookies=refresh)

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

    def _handle_server_error(self, response, meta):
        """Handle server errors"""
        retry_count = meta.get("retry_count", 0)

        if retry_count >= self.max_retries:
            self.logger.error(
                f"Max retries exceeded for {meta['child']} page {meta['page']}"
            )
            if self.pipeline:
                self.pipeline.mark_category_pending(meta["child_url"])
            return

        wait_time = 2**retry_count
        self.logger.warning(
            f"Server error (status {response.status}) for {meta['child']} "
            f"page {meta['page']} - retry {retry_count + 1}/{self.max_retries} in {wait_time}s"
        )

        time.sleep(wait_time)

        return scrapy.Request(
            url=response.url,
            headers=self.headers,  # Use cached headers, don't refresh
            callback=self.parse,
            meta={
                **meta,
                "retry_count": retry_count + 1,
                "proxy": self.proxy_manager.get_proxy(),
            },
            dont_filter=True,
            errback=self.handle_error,
        )

    def _build_next_page_request(self, response, meta, next_page):
        """Build request for next page"""
        next_url = URLBuilder.build_page_url(response.url, next_page)

        return scrapy.Request(
            url=next_url,
            headers=self.headers,  # Use cached headers
            callback=self.parse,
            meta={
                **meta,
                "page": next_page,
                "retry_count": 0,
                "proxy": self.proxy_manager.get_proxy(),
            },
            errback=self.handle_error,
        )

    def handle_error(self, failure):
        """Handle request failures"""
        request = failure.request
        meta = request.meta
        retry_count = meta.get("retry_count", 0)

        self.logger.error(
            f"Request failed for {meta['child']} page {meta['page']}: {failure.value}"
        )

        if retry_count < self.max_retries:
            return scrapy.Request(
                url=request.url,
                headers=self.headers,  # Use cached headers
                callback=self.parse,
                meta={
                    **meta,
                    "retry_count": retry_count + 1,
                    "proxy": self.proxy_manager.get_proxy(),
                },
                dont_filter=True,
                errback=self.handle_error,
            )
        else:
            self.logger.error(
                f"Max retries exceeded for {meta['child']} page {meta['page']}"
            )
            if self.pipeline:
                self.pipeline.mark_category_pending(meta["child_url"])

    def closed(self, reason):
        """Spider shutdown handler"""
        elapsed = time.time() - self.stats["start_time"]

        self.logger.info("=" * 60)
        self.logger.info("SCRAPING COMPLETED - FINAL STATISTICS")
        self.logger.info("=" * 60)
        self.logger.info(f"Total requests processed: {self.stats['requests']}")
        self.logger.info(f"Products scraped: {self.stats['success']}")
        self.logger.info(f"Blocked requests: {self.stats['blocked']}")
        self.logger.info(f"Request rate: {self.stats['requests']/elapsed:.2f} req/s")
        self.logger.info(f"Elapsed time: {elapsed:.2f} seconds")
        self.logger.info("=" * 60)
