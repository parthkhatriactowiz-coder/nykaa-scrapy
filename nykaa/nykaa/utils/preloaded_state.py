import json
import re
from parsel import Selector
import logging

logger = logging.getLogger(__name__)


class PreloadedStateExtractor:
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
    def get_total_pages_from_html(html):
        """
        Extract total pages from pagination HTML.
        Multiple methods to handle different formats.
        """
        selector = Selector(text=html)
        pagination_text = selector.xpath(
            '//nav[@role="navigation"][@aria-label="Pagination"]//span/text()'
        ).get()

        if pagination_text:
            match = re.search(
                r"Page\s+\d+\s+of\s+(\d+)", pagination_text, re.IGNORECASE
            )
            if match:
                total_pages = int(match.group(1))
                logger.debug(f"Found total pages from pagination text: {total_pages}")
                return total_pages

        page_links = selector.xpath(
            '//nav[@role="navigation"]//a[contains(@aria-label, "Page")]/text()'
        ).getall()

        if page_links:
            page_numbers = []
            for text in page_links:
                match = re.search(r"(\d+)", text)
                if match:
                    page_numbers.append(int(match.group(1)))

            if page_numbers:
                # Check if next button exists and is enabled
                next_button = selector.xpath(
                    '//nav[@role="navigation"]//a[@aria-label="Next page"]'
                ).get()

                if next_button and "disabled" not in next_button.lower():
                    # If next button exists, there are more pages
                    total_pages = max(page_numbers) + 1 if page_numbers else 1
                else:
                    total_pages = max(page_numbers) if page_numbers else 1

                logger.debug(
                    f"Calculated total pages from pagination links: {total_pages}"
                )
                return total_pages

        script_text = selector.xpath('//script[contains(., "totalPages")]/text()').get()

        if script_text:
            match = re.search(r'"totalPages"\s*:\s*(\d+)', script_text)
            if match:
                total_pages = int(match.group(1))
                logger.debug(f"Found total pages from JSON script: {total_pages}")
                return total_pages

        page_elements = selector.xpath(
            '//nav[@role="navigation"]//li//a[contains(@aria-label, "Page")]/text()'
        ).getall()

        if page_elements:

            page_numbers = [
                int(re.search(r"(\d+)", p).group(1))
                for p in page_elements
                if re.search(r"(\d+)", p)
            ]
            if page_numbers:
                next_exists = selector.xpath(
                    '//nav[@role="navigation"]//a[@aria-label="Next page"]'
                ).get()
                if next_exists and "disabled" not in next_exists.lower():
                    total_pages = max(page_numbers) + 1
                else:
                    total_pages = max(page_numbers)

                logger.debug(
                    f"Estimated total pages from visible page numbers: {total_pages}"
                )
                return total_pages

        logger.warning("Could not find pagination information, defaulting to 1 page")
        return 1

    @staticmethod
    def get_total_pages(datalayer, html=None):
        """
        Get total pages - first try HTML, then JSON fallback.
        """
        if html:
            total_pages = PreloadedStateExtractor.get_total_pages_from_html(html)
            if total_pages > 1:
                return total_pages

        if not isinstance(datalayer, dict):
            return 1

        category_listing = datalayer.get("categoryListing", {})
        if isinstance(category_listing, dict):
            listing_data = category_listing.get("listingData", {})
            if isinstance(listing_data, dict):
                total_pages = listing_data.get("totalPages")
                if total_pages:
                    return int(total_pages)

        data_layer = datalayer.get("dataLayer", {})
        if isinstance(data_layer, dict):
            total_found = data_layer.get("totalFound")
            if total_found:
                products_per_page = 48
                total_pages = (
                    int(total_found) + products_per_page - 1
                ) // products_per_page
                return total_pages

        return 1

    @staticmethod
    def get_products_per_page(datalayer, html=None):
        """
        Detect how many products are shown per page.
        """
        if html:
            selector = Selector(text=html)
            product_elements = selector.xpath('//a[contains(@href, "/p/")]').getall()
            if product_elements:
                return len(product_elements)

        if isinstance(datalayer, dict):
            category_listing = datalayer.get("categoryListing", {})
            if isinstance(category_listing, dict):
                listing_data = category_listing.get("listingData", {})
                if isinstance(listing_data, dict):
                    products = listing_data.get("products", [])
                    if products:
                        return len(products)

        return 48

    @staticmethod
    def get_total_products(datalayer):
        """Get total products count"""
        data_layer = datalayer.get("dataLayer", {})
        if isinstance(data_layer, dict):
            total_found = data_layer.get("totalFound")
            if total_found:
                return int(total_found)
        return 0
