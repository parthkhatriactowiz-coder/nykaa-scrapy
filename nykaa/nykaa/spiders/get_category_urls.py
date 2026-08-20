import scrapy
from DrissionPage import Chromium
from parsel import Selector
from urllib.parse import urljoin

from nykaa.items import NykaaItem


class GetCategoryUrlsSpider(scrapy.Spider):
    name = "get_category_urls"

    custom_settings = {
        "FEEDS": {
            "categories.json": {
                "format": "json",
                "encoding": "utf8",
                "indent": 2,
                "overwrite": True,
            }
        },
    }

    async def start(self):
        base_url = "https://www.nykaa.com"

        browser = Chromium()
        tab = browser.latest_tab

        tab.get(base_url)

        html = tab.html
        selector = Selector(text=html)

        parents = selector.xpath('//li[contains(@class, "MegaDropdownHeadingbox")]')

        for parent in parents:
            parent_name = parent.xpath("normalize-space(./a)").get("")

            parent_href = parent.xpath("./a/@href").get("")

            parent_url = urljoin(base_url, parent_href.strip())

            for child in parent.xpath(
                './/h2[contains(@class, "MegaDropdown-ContentHeading")]/a'
            ):
                child_name = child.xpath("normalize-space(.)").get("")

                child_href = child.xpath("./@href").get("")

                child_href = child_href.strip()

                child_url = urljoin(base_url, child_href)

                yield NykaaItem(
                    parent=parent_name,
                    parent_url=parent_url,
                    child=child_name,
                    child_url=child_url,
                )

        browser.quit()
