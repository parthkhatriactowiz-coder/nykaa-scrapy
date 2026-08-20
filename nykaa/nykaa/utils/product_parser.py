class ProductParser:
    @staticmethod
    def parse_products(datalayer):
        products = []
        if not isinstance(datalayer, dict):
            return products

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

            for key in ("products", "productList", "items"):
                items = source.get(key, [])
                if not isinstance(items, list):
                    continue

                for item in items:
                    if not isinstance(item, dict):
                        continue

                    product_id = (
                        item.get("productId") or item.get("id") or item.get("sku")
                    )
                    if not product_id:
                        continue

                    name = (
                        item.get("name")
                        or item.get("title")
                        or item.get("productTitle")
                    )

                    slug = item.get("slug")
                    if slug:
                        product_url = f"https://www.nykaa.com/{slug}"
                    else:
                        product_url = f"https://www.nykaa.com/p/{product_id}"

                    products.append(
                        {
                            "product_id": str(product_id),
                            "name": name,
                            "url": product_url,
                        }
                    )

                if products:
                    return products

        return products

    @staticmethod
    def extract_product_id(product_url):
        import re

        match = re.search(r"/p/(\d+)", product_url)
        if match:
            return match.group(1)
        return None
