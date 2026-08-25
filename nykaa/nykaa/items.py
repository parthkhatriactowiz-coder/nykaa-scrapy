from dataclasses import dataclass, field


@dataclass
class NykaaItem:
    parent: str = field(default="")
    parent_url: str = field(default="")
    child: str = field(default="")
    child_url: str = field(default="")
    status: str = field(default="pending")


@dataclass
class NykaaProductItem:
    product_id: str = field(default="")
    product_url: str = field(default="")
    parent: str = field(default="")
    parent_url: str = field(default="")
    child: str = field(default="")
    child_url: str = field(default="")
    page: int = field(default=1)
    status: str = field(default="pending")


@dataclass
class NykaaProductDetailsItem:
    product_id: str = field(default="")
    product_url: str = field(default="")
    child: str = field(default="")
    child_url: str = field(default="")
    brand_name: str = field(default="")
    product_name: str = field(default="")
    sku: str = field(default="")
    mrp: float = field(default=0.0)
    offer_price: float = field(default=0.0)
    rating: float = field(default=0.0)
    discount: float = field(default=0.0)
    review_count: int = field(default=0)
    rating_count: int = field(default=0)
    image: str = field(default="")
    pack_size: str = field(default="")
    file_path: str = field(default="")
    file_hash: str = field(default="")
    status: str = field(default="completed")
    scraped_at: str = field(default="")
