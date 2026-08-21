BOT_NAME = "nykaa"

SPIDER_MODULES = ["nykaa.spiders"]

NEWSPIDER_MODULE = "nykaa.spiders"

ADDONS = {}

CONCURRENT_REQUESTS = 32
CONCURRENT_REQUESTS_PER_DOMAIN = 16

DOWNLOAD_DELAY = 0.3
RANDOMIZE_DOWNLOAD_DELAY = True

AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = 0.5
AUTOTHROTTLE_MAX_DELAY = 5.0
AUTOTHROTTLE_TARGET_CONCURRENCY = 8
AUTOTHROTTLE_DEBUG = False

RETRY_ENABLED = False
RETRY_TIMES = 5
RETRY_HTTP_CODES = [403, 429, 500, 502, 503, 504]

DOWNLOAD_TIMEOUT = 30
CONNECT_TIMEOUT = 15

PROXY_ENABLED = True
FORCE_PROXY = True
COOKIES_ENABLED = False

DOWNLOADER_MIDDLEWARES = {
    #  "nykaa.middlewares.proxy_middleware.ProxyMiddleware": 100,
    "scrapy.downloadermiddlewares.httpproxy.HttpProxyMiddleware": 110,
    "scrapy.downloadermiddlewares.retry.RetryMiddleware": 500,
}

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

COOKIES_DEBUG = False

ITEM_PIPELINES = {
    "nykaa.pipelines.NykaaPipeline": 300,
}

# LOG_LEVEL = "INFO"
# LOG_FILE = "scraping.log"

FEED_EXPORT_ENCODING = "utf-8"

TWISTED_REACTOR = "twisted.internet.selectreactor.SelectReactor"

MEMDEBUG_ENABLED = False

STATS_DUMP = True
STATS_DUMP_INTERVAL = 60

DEPTH_LIMIT = 0

TELNETCONSOLE_ENABLED = False

HTTPCACHE_ENABLED = False
