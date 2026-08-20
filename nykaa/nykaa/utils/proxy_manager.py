# nykaa/utils/proxy_manager.py

import random
import threading
from collections import defaultdict
from datetime import datetime, timedelta
import logging
from urllib.parse import urlparse

logger = logging.getLogger(__name__)


class ProxyManager:
    def __init__(self):
        self.proxies = []
        self.proxy_stats = defaultdict(
            lambda: {
                "success_count": 0,
                "error_count": 0,
                "last_used": None,
                "consecutive_errors": 0,
                "blocked_until": None,
                "response_times": [],
                "avg_response_time": 0,
                "active": True,
                "last_status": "unknown",
            }
        )
        self.current_index = 0
        self.lock = threading.Lock()
        self.error_limit = 3
        self.block_duration = 300
        self.healthy_proxies = []
        self.initialized = False
        self.total_requests = 0
        self.successful_requests = 0
        self.failed_requests = 0

    def load_proxies(self, proxy_list):
        """Load and validate proxies"""
        with self.lock:
            self.proxies = []
            for proxy in proxy_list:
                proxy = proxy.strip()
                if proxy and self._validate_proxy(proxy):
                    self.proxies.append(proxy)
                    self.proxy_stats[proxy] = {
                        "success_count": 0,
                        "error_count": 0,
                        "last_used": None,
                        "consecutive_errors": 0,
                        "blocked_until": None,
                        "response_times": [],
                        "avg_response_time": 0,
                        "active": True,
                        "last_status": "unknown",
                    }

            self.healthy_proxies = self.proxies.copy()
            self.initialized = True
            logger.info(f"✅ Loaded {len(self.proxies)} proxies")

            # Calculate estimated capacity
            estimated_pages_per_hour = (
                len(self.proxies) * 60
            )  # 1 page per minute per proxy
            logger.info(
                f"📊 Estimated capacity: ~{estimated_pages_per_hour} pages/hour"
            )

            return len(self.proxies)

    def _validate_proxy(self, proxy):
        """Validate proxy format"""
        try:
            parsed = urlparse(proxy)
            if parsed.scheme in ["http", "https"]:
                return True
        except:
            pass
        return False

    def get_proxy(self):
        """Get best available proxy"""
        if not self.initialized:
            logger.error("Proxy manager not initialized")
            return None

        with self.lock:
            self.total_requests += 1

            # Try to get healthy proxy
            for _ in range(10):
                proxy = self._select_best_proxy()
                if proxy and self._is_proxy_usable(proxy):
                    self.proxy_stats[proxy]["last_used"] = datetime.now()
                    return proxy

            # Fallback: any usable proxy
            proxy = self._get_any_usable_proxy()
            if proxy:
                self.proxy_stats[proxy]["last_used"] = datetime.now()
                return proxy

            # Last resort: force reset and use round-robin
            self._force_reset_blocked_proxies()
            proxy = self._get_round_robin_proxy()
            if proxy:
                return proxy

            logger.error("❌ No proxies available!")
            return None

    def _select_best_proxy(self):
        """Select best performing proxy"""
        available = []

        for proxy in self.healthy_proxies:
            stats = self.proxy_stats[proxy]

            if not stats["active"]:
                continue
            if stats["blocked_until"] and datetime.now() < stats["blocked_until"]:
                continue
            if stats["consecutive_errors"] >= self.error_limit:
                continue

            # Calculate score
            score = 1.0

            total = stats["success_count"] + stats["error_count"]
            if total > 10:
                success_rate = stats["success_count"] / total
                score *= success_rate

            if stats["avg_response_time"] > 0:
                score /= stats["avg_response_time"] / 1000

            if stats["last_used"]:
                time_since = (datetime.now() - stats["last_used"]).seconds
                if time_since < 30:
                    score *= 0.5

            available.append((proxy, score))

        if not available:
            return None

        available.sort(key=lambda x: x[1], reverse=True)
        top_n = max(1, int(len(available) * 0.2))
        top_proxies = available[:top_n]

        return random.choice(top_proxies)[0]

    def _get_any_usable_proxy(self):
        """Get any usable proxy"""
        for proxy in self.proxies:
            if self._is_proxy_usable(proxy):
                return proxy
        return None

    def _get_round_robin_proxy(self):
        """Get proxy using round-robin"""
        if not self.proxies:
            return None

        start_index = self.current_index
        for _ in range(len(self.proxies)):
            proxy = self.proxies[self.current_index]
            self.current_index = (self.current_index + 1) % len(self.proxies)
            if self._is_proxy_usable(proxy):
                return proxy

        return self.proxies[0] if self.proxies else None

    def _is_proxy_usable(self, proxy):
        """Check if proxy is usable"""
        stats = self.proxy_stats.get(proxy, {})

        if not stats.get("active", False):
            return False

        blocked_until = stats.get("blocked_until")
        if blocked_until and datetime.now() < blocked_until:
            return False

        consecutive_errors = stats.get("consecutive_errors", 0)
        if consecutive_errors >= self.error_limit:
            return False

        return True

    def _force_reset_blocked_proxies(self):
        """Force reset all blocked proxies"""
        with self.lock:
            for proxy in self.proxies:
                stats = self.proxy_stats[proxy]
                if stats["consecutive_errors"] >= self.error_limit:
                    stats["consecutive_errors"] = 0
                    stats["blocked_until"] = None
                    stats["active"] = True
            self._update_healthy_proxies()
            logger.warning("🔄 Force reset all blocked proxies")

    def report_success(self, proxy, response_time=0):
        """Report successful request"""
        with self.lock:
            if proxy not in self.proxy_stats:
                return

            self.successful_requests += 1
            stats = self.proxy_stats[proxy]
            stats["success_count"] += 1
            stats["consecutive_errors"] = 0
            stats["active"] = True
            stats["blocked_until"] = None
            stats["last_status"] = "success"

            if response_time > 0:
                stats["response_times"].append(response_time)
                if len(stats["response_times"]) > 100:
                    stats["response_times"] = stats["response_times"][-100:]
                stats["avg_response_time"] = sum(stats["response_times"]) / len(
                    stats["response_times"]
                )

            self._update_healthy_proxies()

    def report_error(self, proxy, error_type="unknown"):
        """Report error for proxy"""
        with self.lock:
            if proxy not in self.proxy_stats:
                return

            self.failed_requests += 1
            stats = self.proxy_stats[proxy]
            stats["error_count"] += 1
            stats["consecutive_errors"] += 1
            stats["last_status"] = f"error_{error_type}"

            if stats["consecutive_errors"] >= self.error_limit:
                stats["blocked_until"] = datetime.now() + timedelta(
                    seconds=self.block_duration
                )
                stats["active"] = False
                logger.warning(
                    f"⛔ Proxy blocked for {self.block_duration}s | "
                    f"Consecutive errors: {stats['consecutive_errors']} | "
                    f"Proxy: {proxy[:50]}..."
                )

            if stats["error_count"] > 50 and stats["success_count"] < 5:
                stats["active"] = False
                logger.warning(
                    f"⚠️ Proxy permanently disabled | "
                    f"Success: {stats['success_count']}, Errors: {stats['error_count']} | "
                    f"Proxy: {proxy[:50]}..."
                )

            self._update_healthy_proxies()

    def _update_healthy_proxies(self):
        """Update list of healthy proxies"""
        self.healthy_proxies = []
        for proxy in self.proxies:
            if self._is_proxy_usable(proxy):
                self.healthy_proxies.append(proxy)

        # Log if healthy proxies are low
        if len(self.healthy_proxies) < len(self.proxies) * 0.2:
            logger.warning(
                f"⚠️ Only {len(self.healthy_proxies)} healthy proxies out of {len(self.proxies)} "
                f"({len(self.healthy_proxies)/len(self.proxies)*100:.1f}%)"
            )

    def get_stats(self):
        """Get comprehensive statistics"""
        with self.lock:
            stats = {
                "total": len(self.proxies),
                "healthy": len(self.healthy_proxies),
                "blocked": 0,
                "active": 0,
                "total_requests": self.total_requests,
                "successful_requests": self.successful_requests,
                "failed_requests": self.failed_requests,
                "success_rate": 0,
                "proxy_stats": {},
            }

            if self.total_requests > 0:
                stats["success_rate"] = (
                    self.successful_requests / self.total_requests
                ) * 100

            for proxy, stat in self.proxy_stats.items():
                if stat["blocked_until"] and datetime.now() < stat["blocked_until"]:
                    stats["blocked"] += 1
                if stat["active"]:
                    stats["active"] += 1

                total = stat["success_count"] + stat["error_count"]
                stats["proxy_stats"][proxy[:40]] = {
                    "success_rate": (
                        (stat["success_count"] / total * 100) if total > 0 else 0
                    ),
                    "total_requests": total,
                    "consecutive_errors": stat["consecutive_errors"],
                    "avg_response_time": stat["avg_response_time"],
                    "active": stat["active"],
                    "last_status": stat["last_status"],
                }

            return stats
