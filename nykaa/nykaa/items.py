from dataclasses import dataclass, field


@dataclass
class NykaaItem:
    parent: str = field(default="")
    parent_url: str = field(default="")
    child: str = field(default="")
    child_url: str = field(default="")
    status: str = field(default="pending")
