from scrapy import signals
from scrapy.exceptions import NotConfigured
import logging

logger = logging.getLogger(__name__)


class ProxyMiddleware:
    """Middleware to rotate proxies"""

    def __init__(self, proxy_manager, settings):
        self.proxy_manager = proxy_manager
        self.enabled = settings.getbool("PROXY_ENABLED", True)
        self.force_proxy = settings.getbool("FORCE_PROXY", False)

    @classmethod
    def from_crawler(cls, crawler):
        proxy_manager = (
            crawler.spider.proxy_manager
            if hasattr(crawler.spider, "proxy_manager")
            else None
        )

        if not proxy_manager and crawler.settings.get("PROXY_ENABLED", True):
            raise NotConfigured("Proxy manager not available")

        middleware = cls(proxy_manager, crawler.settings)
        crawler.signals.connect(middleware.spider_closed, signals.spider_closed)
        return middleware

    def process_request(self, request, spider):
        if not self.enabled:
            return None

        if not hasattr(spider, "proxy_manager"):
            return None

        # Skip if request already has proxy
        if request.meta.get("proxy") and not self.force_proxy:
            return None

        # Get proxy
        proxy = spider.proxy_manager.get_proxy()

        if proxy:
            request.meta["proxy"] = proxy
            logger.debug(f"Using proxy: {proxy[:30]}...")

            # If proxy has auth, add to request
            if "@" in proxy:
                # Proxy already has auth in URL format
                pass
        else:
            logger.warning("No proxy available")

    def process_response(self, request, response, spider):
        if not self.enabled or not hasattr(spider, "proxy_manager"):
            return response

        proxy = request.meta.get("proxy")
        if not proxy:
            return response

        # Report success
        if response.status < 400:
            spider.proxy_manager.report_success(
                proxy, response.meta.get("response_time", 0)
            )
        else:
            spider.proxy_manager.report_error(proxy, f"status_{response.status}")

        return response

    def process_exception(self, request, exception, spider):
        if not self.enabled or not hasattr(spider, "proxy_manager"):
            return None

        proxy = request.meta.get("proxy")
        if proxy:
            spider.proxy_manager.report_error(proxy, str(exception))

        return None

    def spider_closed(self, spider):
        if hasattr(spider, "proxy_manager"):
            stats = spider.proxy_manager.get_stats()
            logger.info(f"Proxy stats: {stats}")
