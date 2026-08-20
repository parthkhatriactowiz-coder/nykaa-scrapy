import json
import re
from parsel import Selector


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
    def get_total_pages(datalayer):
        if not isinstance(datalayer, dict):
            return 1

        candidate_sources = []

        # Category listing
        category_listing = datalayer.get("categoryListing", {})
        if isinstance(category_listing, dict):
            listing_data = category_listing.get("listingData", {})
            if isinstance(listing_data, dict):
                candidate_sources.append(listing_data)

        # Search listing
        search_listing_page = datalayer.get("searchListingPage", {})
        if isinstance(search_listing_page, dict):
            listing_data = search_listing_page.get("listingData", {})
            if isinstance(listing_data, dict):
                candidate_sources.append(listing_data)

        # Data layer
        data_layer = datalayer.get("dataLayer", {})
        if isinstance(data_layer, dict):
            search_listing = data_layer.get("searchListing", {})
            if isinstance(search_listing, dict):
                candidate_sources.append(search_listing)

        for source in candidate_sources:
            if not isinstance(source, dict):
                continue

            # Direct pagination values
            for key in ("totalPages", "totalPage", "pageCount", "total_pages"):
                value = source.get(key)
                if value:
                    try:
                        return int(value)
                    except (TypeError, ValueError):
                        pass

            # Nested pagination
            pagination = source.get("pagination")
            if isinstance(pagination, dict):
                for key in ("totalPages", "totalPage", "pageCount", "total_pages"):
                    value = pagination.get(key)
                    if value:
                        try:
                            return int(value)
                        except (TypeError, ValueError):
                            pass

        return 1
