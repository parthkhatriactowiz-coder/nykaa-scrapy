# monitor.py
import time
import sys
from nykaa.utils.proxy_loader import ProxyLoader
from nykaa.utils.proxy_manager import ProxyManager


def monitor_proxies():
    """Monitor proxy health"""
    proxy_file = (
        r"C:\Users\parth.khatri\Desktop\github\nykaa-scrapy\nykaa\proxyList.json"
    )

    print("📊 Loading proxies...")
    proxies = ProxyLoader.load_from_json_file(proxy_file)

    if not proxies:
        print("❌ No proxies loaded")
        return

    pm = ProxyManager()
    pm.load_proxies(proxies)

    print(f"\n✅ Loaded {len(proxies)} proxies")
    print("\n🔄 Testing proxy rotation...")

    # Test getting 50 proxies
    for i in range(50):
        proxy = pm.get_proxy()
        if proxy:
            print(f"  {i+1}. {proxy[:60]}...")
            pm.report_success(proxy, 0)
        else:
            print(f"  {i+1}. ❌ No proxy available")

        time.sleep(0.1)

    stats = pm.get_stats()
    print(f"\n📊 Proxy Stats:")
    print(f"  Total: {stats['total']}")
    print(f"  Healthy: {stats['healthy']}")
    print(f"  Active: {stats['active']}")
    print(f"  Blocked: {stats['blocked']}")


if __name__ == "__main__":
    monitor_proxies()
