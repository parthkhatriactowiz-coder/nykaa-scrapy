import scrapy
import random
import time
from pathlib import Path
from nykaa.database.connection import get_connection
from nykaa.database.category import GET_PENDING_CATEGORY_URLS
from nykaa.utils.preloaded_state import PreloadedStateExtractor
from nykaa.utils.product_parser import ProductParser
from nykaa.utils.url_builder import URLBuilder
from nykaa.utils.proxy_manager import ProxyManager
from nykaa.utils.proxy_loader import ProxyLoader
from nykaa.utils.cookie_manager import CookieManager


class GetProductUrlsSpider(scrapy.Spider):
    name = "get_product_urls"
    allowed_domains = ["nykaa.com"]
    handle_httpstatus_list = [403, 429, 500, 502, 503]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.proxy_manager = ProxyManager()
        self.cookie_manager = CookieManager()
        self.load_proxies_from_json()
        self.requests_count = 0
        self.domain = "nykaa.com"
        self.success_count = 0
        self.blocked_count = 0
        self.start_time = time.time()
        self.max_retries = 5
        self.concurrent_requests = 50

    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super().from_crawler(crawler, *args, **kwargs)
        spider.max_retries = crawler.settings.getint("RETRY_TIMES", 5)
        spider.concurrent_requests = crawler.settings.getint("CONCURRENT_REQUESTS", 50)
        return spider

    def load_proxies_from_json(self):
        """Load proxies from your JSON file"""
        proxy_file_path = (
            r"C:\Users\parth.khatri\Desktop\github\nykaa-scrapy\nykaa\proxyList.json"
        )

        proxies = ProxyLoader.load_from_json_file(proxy_file_path)

        if proxies:
            loaded = self.proxy_manager.load_proxies(proxies)
            self.logger.info(
                f"✅ Successfully loaded {loaded} proxies from {proxy_file_path}"
            )
            sample = proxies[:3]
            self.logger.info(f"Sample proxies: {sample}")
            estimated_pages = loaded * 60
            self.logger.info(f"📊 Estimated capacity: ~{estimated_pages} pages/hour")
        else:
            self.logger.error(f"❌ Failed to load proxies from {proxy_file_path}")

    def get_headers(self):
        """Get headers from cookie manager"""
        return self.cookie_manager.get_headers()

    def get_headers_with_cookies(self):
        """Get headers with cookies"""
        cookies = self.cookie_manager.get_cookies()
        cookie_string = self.cookie_manager.get_cookie_string(cookies)
        headers = self.cookie_manager.get_full_headers(cookie_string)
        return headers

    def get_refresh_headers(self):
        """Get refreshed headers with fresh cookies"""
        cookies, headers = self.cookie_manager.refresh_cookies_and_headers()
        cookie_string = self.cookie_manager.get_cookie_string(cookies)
        return self.cookie_manager.get_full_headers(cookie_string)

    async def start(self):
        """Initialize spider with database categories - SCRAPE ALL"""
        headers = self.get_headers_with_cookies()
        self.logger.info(f"🍪 Got headers with cookies")

        connection = get_connection("nykaa_scrapy")
        cursor = connection.cursor(dictionary=True)
        cursor.execute(GET_PENDING_CATEGORY_URLS)
        category_urls = cursor.fetchall()
        cursor.close()
        connection.close()

        self.logger.info(f"🎯 Found {len(category_urls)} categories in database")

        if not category_urls:
            self.logger.warning("⚠️ No categories found!")
            return

        self.logger.info(f"🚀 Starting scraping ALL {len(category_urls)} categories")

        for category in category_urls:
            proxy = self.proxy_manager.get_proxy()
            self.logger.info(
                f"📂 Category: {category['child']} | Proxy: {proxy[:50] if proxy else 'None'}..."
            )

            yield scrapy.Request(
                url=category["child_url"],
                headers=headers,
                callback=self.parse,
                meta={
                    "parent": category["parent"],
                    "parent_url": category["parent_url"],
                    "child": category["child"],
                    "child_url": category["child_url"],
                    "page": 1,
                    "retry_count": 0,
                    "proxy": proxy,
                    "proxy_attempts": 0,
                },
                errback=self.handle_error,
                dont_filter=True,
            )

    def parse(self, response):
        parent = response.meta["parent"]
        parent_url = response.meta["parent_url"]
        child = response.meta["child"]
        child_url = response.meta["child_url"]
        current_page = response.meta["page"]
        retry_count = response.meta.get("retry_count", 0)
        proxy = response.meta.get("proxy")
        proxy_attempts = response.meta.get("proxy_attempts", 0)

        self.requests_count += 1

        if self.requests_count % 10 == 0:
            elapsed = time.time() - self.start_time
            rate = self.requests_count / elapsed if elapsed > 0 else 0
            stats = (
                self.proxy_manager.get_stats() if hasattr(self, "proxy_manager") else {}
            )
            self.logger.info(
                f"📊 Progress: {self.requests_count} requests | "
                f"Rate: {rate:.1f} req/s | "
                f"Healthy proxies: {stats.get('healthy', 0)}"
            )

        if proxy and response.status < 400:
            self.proxy_manager.report_success(proxy, 0)
            self.success_count += 1

        if response.status in [403, 429]:
            self.blocked_count += 1
            if proxy:
                self.proxy_manager.report_error(proxy, f"status_{response.status}")

            if retry_count < self.max_retries:
                new_proxy = self.proxy_manager.get_proxy()
                wait_time = 2**retry_count

                self.logger.warning(
                    f"🚫 BLOCKED - Retry {retry_count+1}/{self.max_retries} | "
                    f"Child: {child} | Page: {current_page} | Waiting {wait_time}s"
                )

                time.sleep(wait_time)

                # Get fresh headers
                headers = self.get_refresh_headers()

                yield scrapy.Request(
                    url=response.url,
                    headers=headers,
                    callback=self.parse,
                    meta={
                        "parent": parent,
                        "parent_url": parent_url,
                        "child": child,
                        "child_url": child_url,
                        "page": current_page,
                        "retry_count": retry_count + 1,
                        "proxy": new_proxy,
                        "proxy_attempts": proxy_attempts + 1,
                    },
                    dont_filter=True,
                    errback=self.handle_error,
                )
            else:
                self.logger.error(
                    f"❌ MAX RETRIES EXCEEDED | Child: {child} | Page: {current_page} | URL: {response.url}"
                )
            return

        if response.status >= 500:
            if proxy:
                self.proxy_manager.report_error(proxy, f"status_{response.status}")

            if retry_count < self.max_retries:
                new_proxy = self.proxy_manager.get_proxy()
                headers = self.get_refresh_headers()

                self.logger.warning(
                    f"Server Error {response.status} - Retrying | Child: {child} | Page: {current_page}"
                )

                yield scrapy.Request(
                    url=response.url,
                    headers=headers,
                    callback=self.parse,
                    meta={
                        "parent": parent,
                        "parent_url": parent_url,
                        "child": child,
                        "child_url": child_url,
                        "page": current_page,
                        "retry_count": retry_count + 1,
                        "proxy": new_proxy,
                        "proxy_attempts": proxy_attempts + 1,
                    },
                    dont_filter=True,
                    errback=self.handle_error,
                )
            return

        self.logger.info(
            f"✅ Parsing | Parent: {parent} | Child: {child} | Page: {current_page} | Status: {response.status}"
        )

        state_data = PreloadedStateExtractor.extract(response.text)
        if state_data is None:
            self.logger.warning(f"No __PRELOADED_STATE__ found for: {child}")
            return

        products = ProductParser.parse_products(state_data)
        self.logger.info(
            f"📦 Found {len(products)} products | Child: {child} | Page: {current_page}"
        )

        for product in products:
            product_url = product["url"]
            product_id = ProductParser.extract_product_id(product_url)

            if not product_id:
                self.logger.warning(
                    f"Could not extract product ID | URL: {product_url}"
                )
                continue

            yield {
                "product_id": product_id,
                "product_url": product_url,
                "parent": parent,
                "parent_url": parent_url,
                "child": child,
                "child_url": child_url,
                "page": current_page,
            }

        total_pages = PreloadedStateExtractor.get_total_pages(state_data)
        self.logger.info(f"📄 Child: {child} | Page {current_page} of {total_pages}")

        if current_page < total_pages:
            next_page = current_page + 1
            next_url = URLBuilder.build_page_url(response.url, next_page)
            next_proxy = self.proxy_manager.get_proxy()

            headers = self.get_headers_with_cookies()

            self.logger.info(f"➡️ Next page | Child: {child} | Page: {next_page}")

            yield scrapy.Request(
                url=next_url,
                headers=headers,
                callback=self.parse,
                meta={
                    "parent": parent,
                    "parent_url": parent_url,
                    "child": child,
                    "child_url": child_url,
                    "page": next_page,
                    "retry_count": 0,
                    "proxy": next_proxy,
                    "proxy_attempts": 0,
                },
                errback=self.handle_error,
            )

    def handle_error(self, failure):
        """Handle request errors"""
        request = failure.request
        proxy = request.meta.get("proxy")
        child = request.meta.get("child", "Unknown")

        self.logger.error(f"❌ Request failed: {failure.value} | Child: {child}")

        if proxy:
            self.proxy_manager.report_error(proxy, str(failure.value))

        retry_count = request.meta.get("retry_count", 0)
        if retry_count < self.max_retries:
            new_proxy = self.proxy_manager.get_proxy()
            headers = self.get_refresh_headers()

            self.logger.info(f"🔄 Retrying with new proxy")

            yield scrapy.Request(
                url=request.url,
                headers=headers,
                callback=self.parse,
                meta={
                    "parent": request.meta.get("parent"),
                    "parent_url": request.meta.get("parent_url"),
                    "child": child,
                    "child_url": request.meta.get("child_url"),
                    "page": request.meta.get("page", 1),
                    "retry_count": retry_count + 1,
                    "proxy": new_proxy,
                    "proxy_attempts": request.meta.get("proxy_attempts", 0) + 1,
                },
                dont_filter=True,
                errback=self.handle_error,
            )

    def closed(self, reason):
        """Spider closed - log final stats"""
        elapsed = time.time() - self.start_time
        stats = self.proxy_manager.get_stats() if hasattr(self, "proxy_manager") else {}

        self.logger.info("=" * 60)
        self.logger.info("📊 FINAL STATS")
        self.logger.info(f"⏱️  Time elapsed: {elapsed:.2f} seconds")
        self.logger.info(f"📝 Total Requests: {self.requests_count}")
        self.logger.info(f"✅ Successful: {self.success_count}")
        self.logger.info(f"🚫 Blocked: {self.blocked_count}")
        self.logger.info(f"⚡ Requests/Second: {self.requests_count/elapsed:.2f}")
        self.logger.info(
            f"📈 Success Rate: {(self.success_count/self.requests_count*100) if self.requests_count > 0 else 0:.1f}%"
        )
        self.logger.info(f"🌐 Proxy Stats: {stats}")
        self.logger.info("=" * 60)
