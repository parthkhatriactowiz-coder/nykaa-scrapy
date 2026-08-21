# nykaa/utils/cookie_manager.py
import time
import logging
import random
from DrissionPage import ChromiumPage

logger = logging.getLogger(__name__)


class CookieManager:
    def __init__(self):
        self.cookies = {}
        self.headers = {}
        self.user_agent = None
        self.cookie_cache = {}  # Cache for cookies
        self.last_fetch_time = 0
        self.cache_ttl = 300  # 5 minutes cache TTL

    def _is_cache_valid(self):
        """Check if cached cookies are still valid"""
        if not self.cookie_cache:
            return False
        return (time.time() - self.last_fetch_time) < self.cache_ttl

    def fetch_nykaa_cookies_and_headers(self, force_refresh=False):
        """Fetch fresh cookies and headers using DrissionPage"""
        # Return cached cookies if valid
        if not force_refresh and self._is_cache_valid() and self.cookie_cache:
            logger.debug("Using cached cookies")
            return self.cookie_cache, self.get_full_headers()

        page = None
        try:
            logger.info("Opening browser to fetch fresh cookies...")

            page = ChromiumPage()
            page.get("https://www.nykaa.com/")
            time.sleep(3)  # Reduced from 5 to 3 seconds

            # Get cookies
            cookies_dict = self._extract_cookies(page)

            # Get User-Agent
            self.user_agent = self._extract_user_agent(page)

            # Get headers
            self.headers = self._extract_headers(page)

            self.cookies = cookies_dict
            self.cookie_cache = cookies_dict  # Cache the cookies
            self.last_fetch_time = time.time()

            logger.info(f"Fetched {len(cookies_dict)} fresh cookies")
            return cookies_dict, self.get_full_headers()

        except Exception as e:
            logger.error(f"Failed to fetch cookies: {e}")
            return self.get_static_cookies(), self.get_static_headers()

        finally:
            if page:
                try:
                    page.close()
                    logger.debug("Browser closed")
                except:
                    pass

    def _extract_cookies(self, page):
        """Extract cookies from page"""
        cookies_obj = page.cookies()
        cookies_dict = {}

        if hasattr(cookies_obj, "__iter__"):
            for cookie in cookies_obj:
                if hasattr(cookie, "name") and hasattr(cookie, "value"):
                    cookies_dict[cookie.name] = cookie.value
                elif isinstance(cookie, dict):
                    cookies_dict[cookie.get("name", "")] = cookie.get("value", "")

        if not cookies_dict:
            try:
                cookies_js = page.run_js("return document.cookie")
                if cookies_js:
                    for cookie in cookies_js.split("; "):
                        if "=" in cookie:
                            key, value = cookie.split("=", 1)
                            cookies_dict[key] = value
            except:
                pass

        return cookies_dict

    def _extract_user_agent(self, page):
        """Extract User-Agent from page"""
        try:
            ua = page.run_js("return navigator.userAgent")
            if ua:
                return ua
        except:
            pass
        return "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36"

    def _extract_headers(self, page):
        """Extract headers from page"""
        try:
            return {
                "accept": page.run_js(
                    "return 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7'"
                ),
                "accept-language": page.run_js(
                    "return navigator.language || 'en-US,en;q=0.9'"
                ),
                "accept-encoding": "gzip, deflate, br",
                "sec-ch-ua": page.run_js(
                    'return navigator.userAgentData ? navigator.userAgentData.brands.map(b => `${b.brand};v="${b.version}"`).join(\', \') : \'"Not=A?Brand";v="99", "Google Chrome";v="151", "Chromium";v="151"\''
                ),
                "sec-ch-ua-mobile": page.run_js(
                    "return navigator.userAgentData ? navigator.userAgentData.mobile ? '?1' : '?0' : '?0'"
                ),
                "sec-ch-ua-platform": page.run_js(
                    "return navigator.userAgentData ? navigator.userAgentData.platform : '\"Windows\"'"
                ),
                "sec-fetch-dest": "document",
                "sec-fetch-mode": "navigate",
                "sec-fetch-site": "none",
                "sec-fetch-user": "?1",
                "upgrade-insecure-requests": "1",
                "cache-control": "no-cache",
                "pragma": "no-cache",
                "priority": "u=0, i",
                "dnt": "1",
                "connection": "keep-alive",
                "referer": "https://www.nykaa.com/",
            }
        except:
            return {}

    def get_full_headers(self, cookie_string=None):
        """Get full headers dynamically"""
        headers = {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "accept-language": "en-US,en;q=0.9",
            "accept-encoding": "gzip, deflate, br",
            "cache-control": "no-cache",
            "pragma": "no-cache",
            "priority": "u=0, i",
            "sec-ch-ua": '"Not=A?Brand";v="99", "Google Chrome";v="151", "Chromium";v="151"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "none",
            "sec-fetch-user": "?1",
            "upgrade-insecure-requests": "1",
            "user-agent": self.user_agent or self._get_random_user_agent(),
            "dnt": "1",
            "connection": "keep-alive",
            "referer": "https://www.nykaa.com/",
        }

        if self.headers:
            for key, value in self.headers.items():
                if key not in ["cookie"]:
                    headers[key] = value

        if cookie_string:
            headers["Cookie"] = cookie_string
        elif self.cookies:
            cookie_string = self.get_cookie_string(self.cookies)
            if cookie_string:
                headers["Cookie"] = cookie_string

        return headers

    def get_cookie_string(self, cookies):
        """Convert cookies to string"""
        if not cookies:
            return None

        if isinstance(cookies, dict):
            return "; ".join([f"{k}={v}" for k, v in cookies.items()])
        elif isinstance(cookies, list):
            cookie_parts = []
            for cookie in cookies:
                if hasattr(cookie, "name") and hasattr(cookie, "value"):
                    cookie_parts.append(f"{cookie.name}={cookie.value}")
                elif isinstance(cookie, dict):
                    name = cookie.get("name", "")
                    value = cookie.get("value", "")
                    if name and value:
                        cookie_parts.append(f"{name}={value}")
            return "; ".join(cookie_parts) if cookie_parts else None
        return None

    def get_static_cookies(self):
        """Fallback static cookies"""
        logger.info("Using static cookies as fallback")
        cookie_string = """run=75; EXP_REVIEW_COLLECTION=1; D_LST=1; D_PDP=1; bcookie=d62314e2-1f7f-4fbb-b370-ea861a643340; EXP_OL=DEFAULT; EXP_AB_NEW_SHOPPING_BAG=A; PHPSESSID=b4NWWUSz5i5iaAJ1784007754538; PRIVE_TIER=null; pro=false; EXP_H_F_M_M_S_P=1; EXP_C_W_P_M=1; EXP_H_F_M_W=1; EXP_H_F_M_S=1; EXP_H_F_M_P_S=1; countryCode=IN; storeId=nykaa; _ga=GA1.2.651158749.1784007756; SITE_VISIT_COUNT=14; EXP_SSR_CACHE=75b23fbc8d7939ddae5ad338ee87ac4d; EXP_UPDATED_AT=1786956493492"""

        cookies = {}
        for cookie in cookie_string.split("; "):
            if "=" in cookie:
                key, value = cookie.split("=", 1)
                cookies[key] = value
        return cookies

    def get_static_headers(self):
        """Fallback static headers"""
        return {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "accept-language": "en-US,en;q=0.9",
            "accept-encoding": "gzip, deflate, br",
            "cache-control": "no-cache",
            "pragma": "no-cache",
            "priority": "u=0, i",
            "sec-ch-ua": '"Not=A?Brand";v="99", "Google Chrome";v="151", "Chromium";v="151"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "none",
            "sec-fetch-user": "?1",
            "upgrade-insecure-requests": "1",
            "user-agent": self._get_random_user_agent(),
            "dnt": "1",
            "connection": "keep-alive",
            "referer": "https://www.nykaa.com/",
        }

    def _get_random_user_agent(self):
        """Get random user agent"""
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36",
        ]
        return random.choice(user_agents)

    def get_cookies(self, force_refresh=False):
        """Get cookies"""
        if force_refresh or not self.cookies:
            cookies, headers = self.fetch_nykaa_cookies_and_headers(force_refresh)
            return cookies
        return self.cookies

    def get_headers(self, force_refresh=False):
        """Get full headers"""
        if force_refresh or not self.headers:
            cookies, headers = self.fetch_nykaa_cookies_and_headers(force_refresh)
            return headers
        return self.get_full_headers()

    def refresh_cookies_and_headers(self):
        """Force refresh both cookies and headers"""
        return self.fetch_nykaa_cookies_and_headers(force_refresh=True)
