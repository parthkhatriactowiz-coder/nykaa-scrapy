import re


class URLBuilder:
    @staticmethod
    def build_page_url(current_url, page):
        url = re.sub(r"([?&])page_no=\d+", "", current_url)
        url = re.sub(r"[?&]$", "", url)
        separator = "&" if "?" in url else "?"
        return f"{url}{separator}page_no={page}"
