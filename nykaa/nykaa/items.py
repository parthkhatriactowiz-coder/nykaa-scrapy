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
