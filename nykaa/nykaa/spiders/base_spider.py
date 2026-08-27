import time
import scrapy
from twisted.internet import reactor, defer
from nykaa.utils import ProxyManager, ProxyLoader, CookieManager


class NykaaBaseSpider(scrapy.Spider):
    allowed_domains = ["nykaa.com"]
    handle_httpstatus_list = [403, 429, 500, 502, 503]
    default_max_retries = 3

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
        self.max_retries = self.default_max_retries
        self.headers = None
        self.cookie_refresh_count = 0
        self.max_cookie_refresh = 3

    @classmethod
    def from_crawler(cls, crawler, *args, **kwargs):
        spider = super().from_crawler(crawler, *args, **kwargs)
        spider.max_retries = crawler.settings.getint("RETRY_TIMES", cls.default_max_retries)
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

    def parse(self, response):
        """Generic parse handler that dispatches based on response status"""
        meta = response.meta
        self.stats["requests"] += 1

        self.logger.info(
            f"[REQUEST {self.stats['requests']}] Response received: status={response.status} "
            f"{self.get_log_identifier(meta)} retry_count={meta.get('retry_count', 0)} "
            f"url={response.url}"
        )

        self.pre_parse(response)

        if response.status == 200:
            return self.parse_success(response)
        elif response.status in [403, 429]:
            return self._handle_blocked(response, meta)
        elif response.status >= 500:
            return self._handle_server_error(response, meta)
        else:
            return self.parse_unhandled(response)

    def pre_parse(self, response):
        """Hook called at the start of parse. Subclasses can override."""
        pass

    def parse_success(self, response):
        """Handle 200 OK responses. Must be implemented by subclasses."""
        raise NotImplementedError

    def parse_unhandled(self, response):
        """Handle other statuses. Subclasses can override."""
        self.logger.warning(
            f"Unhandled status {response.status} for {self.get_log_identifier(response.meta)} "
            f"- marking pending"
        )
        self.mark_item_pending(response.meta)

    def get_log_identifier(self, meta):
        """Return a string identifying the current item for logging purposes."""
        raise NotImplementedError

    def mark_item_pending(self, meta):
        """Mark the current item as pending in the database. Must be implemented by subclasses."""
        raise NotImplementedError

    def get_retry_wait_time(self, retry_count):
        """Calculate wait time using exponential backoff."""
        return 2 ** (retry_count + 1)

    def _handle_blocked(self, response, meta):
        """Handle blocked requests (403, 429)"""
        self.stats["blocked"] += 1
        retry_count = meta.get("retry_count", 0)

        if retry_count >= self.max_retries:
            self.logger.error(
                f"Max retries ({self.max_retries}) exceeded for {self.get_log_identifier(meta)} "
                f"url={response.url} - giving up, marking pending"
            )
            self.mark_item_pending(meta)
            return

        wait_time = self.get_retry_wait_time(retry_count)
        self.logger.warning(
            f"Blocked (status {response.status}) {self.get_log_identifier(meta)} "
            f"- retry {retry_count + 1}/{self.max_retries} after {wait_time}s"
        )

        # Only refresh cookies on first retry, then use cached
        refresh = retry_count == 0
        headers = self._get_headers(refresh_cookies=refresh)

        return self._deferred_retry(response.url, headers, meta, retry_count, wait_time)

    def _handle_server_error(self, response, meta):
        """Handle server errors (500+)"""
        retry_count = meta.get("retry_count", 0)

        if retry_count >= self.max_retries:
            self.logger.error(
                f"Max retries ({self.max_retries}) exceeded for {self.get_log_identifier(meta)} "
                f"url={response.url} - giving up, marking pending"
            )
            self.mark_item_pending(meta)
            return

        wait_time = self.get_retry_wait_time(retry_count)
        self.logger.warning(
            f"Server error (status {response.status}) {self.get_log_identifier(meta)} "
            f"- retry {retry_count + 1}/{self.max_retries} after {wait_time}s"
        )

        return self._deferred_retry(response.url, self.headers, meta, retry_count, wait_time)

    def handle_error(self, failure):
        """Handle request failures"""
        request = failure.request
        meta = request.meta
        retry_count = meta.get("retry_count", 0)

        self.logger.error(
            f"Request failed for {self.get_log_identifier(meta)} "
            f"url={request.url}: {failure.value}"
        )

        if retry_count < self.max_retries:
            wait_time = self.get_retry_wait_time(retry_count)
            self.logger.info(
                f"Retrying (attempt {retry_count + 1}/{self.max_retries}) for "
                f"{self.get_log_identifier(meta)} in {wait_time}s"
            )
            return self._deferred_retry(request.url, self.headers, meta, retry_count, wait_time)
        else:
            self.logger.error(
                f"Max retries exceeded for {self.get_log_identifier(meta)} "
                f"url={request.url} - marking pending"
            )
            self.mark_item_pending(meta)

    def _deferred_retry(self, url, headers, meta, retry_count, wait_time):
        """Helper to create a deferred retry request using Twisted reactor"""
        d = defer.Deferred()
        reactor.callLater(wait_time, d.callback, None)

        def create_request(_):
            return scrapy.Request(
                url=url,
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
        return [d]

    def closed(self, reason):
        """Spider shutdown handler"""
        elapsed = time.time() - self.stats["start_time"]

        self.logger.info("=" * 60)
        self.logger.info(f"SCRAPING COMPLETED - {self.__class__.__name__.upper()} FINAL STATISTICS")
        self.logger.info("=" * 60)
        self.logger.info(f"Total requests processed: {self.stats['requests']}")
        self.logger.info(f"Items scraped successfully: {self.stats['success']}")
        self.logger.info(f"Blocked requests: {self.stats['blocked']}")
        self.logger.info(f"Request rate: {self.stats['requests']/elapsed:.2f} req/s")
        self.logger.info(f"Elapsed time: {elapsed:.2f} seconds")
        self.logger.info("=" * 60)
