import json
import re
import os
import hashlib
import zipfile
from parsel import Selector
import logging

logger = logging.getLogger(__name__)

# Anchored to this file's location, NOT the process's current working
# directory. A relative path resolves against wherever `scrapy crawl`
# happened to be launched from - easy to get wrong, and makes the output
# folder impossible to find reliably. Adjust the "../.." below if this file
# isn't at nykaa/nykaa/utils/ relative to your project root.
_THIS_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.normpath(os.path.join(_THIS_DIR, "..", ".."))

PRODUCT_PAGES_DIR = os.path.join(_PROJECT_ROOT, "product_pages")


def _safe_name(value):
    """Turn any value into something safe to use in a filename."""
    return re.sub(r"[^\w\-.]", "_", str(value))


class ProductDetailPreloadedStateExtractor:
    @staticmethod
    def extract(html):
        selector = Selector(text=html)
        script_text = "\n".join(
            selector.xpath(
                '//script[contains(., "__PRELOADED_STATE__")]/text()'
            ).getall()
        )
        if not script_text:
            return None

        match = re.search(
            r"window\.__PRELOADED_STATE__\s*=\s*(\{.*\})\s*;?", script_text, re.S
        )
        if not match:
            return None

        raw_json = match.group(1).strip()
        try:
            return json.loads(raw_json)
        except json.JSONDecodeError:
            return None

    @staticmethod
    def extract_product_details(data):
        product = (data or {}).get("dataLayer", {}).get("product", {}) or {}

        return {
            "brand_name": product.get("brandName"),
            "name": product.get("name"),
            "mrp": product.get("mrp"),
            "offer_price": product.get("offerPrice"),
            "sku": product.get("sku"),
            "rating": product.get("rating"),
            "discount": product.get("discount"),
            "review_count": product.get("reviewCount"),
            "rating_count": product.get("ratingCount"),
            "image": product.get("image"),
            "pack_size": product.get("packSize"),
        }

    @staticmethod
    def save_page_html(html, slug, product_id=None):
        safe_id = _safe_name(slug)

        page_dir = os.path.join(PRODUCT_PAGES_DIR)
        os.makedirs(page_dir, exist_ok=True)

        combined_string = f"{slug}_{product_id}" if product_id else slug
        combined_hash = hashlib.md5(combined_string.encode("utf-8")).hexdigest()

        zip_filename = f"{safe_id}__{combined_hash[:12]}.zip"
        zip_path = os.path.join(page_dir, zip_filename)

        counter = 1
        original_path = zip_path
        while os.path.exists(zip_path):
            name, ext = os.path.splitext(original_path)
            zip_path = f"{name}_{counter}{ext}"
            counter += 1

        try:
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zip_file:
                zip_file.writestr(f"{safe_id}.html", html)

            original_size = len(html.encode("utf-8"))
            compressed_size = os.path.getsize(zip_path)
            compression_ratio = (1 - compressed_size / original_size) * 100

            logger.info(
                f"Saved compressed HTML to: {zip_path} "
                f"(original: {original_size:,} bytes, compressed: {compressed_size:,} bytes, "
                f"saved: {compression_ratio:.1f}%)"
            )
            return zip_path, combined_hash[:12]

        except Exception as e:
            logger.error(f"Failed to compress HTML: {e}")
            html_filename = f"{safe_id}__{combined_hash[:12]}.html"
            html_path = os.path.join(page_dir, html_filename)
            with open(html_path, "w", encoding="utf-8") as file:
                file.write(html)
            logger.info(f"Saved uncompressed HTML to: {html_path} (fallback)")
            return html_path, combined_hash[:12]
