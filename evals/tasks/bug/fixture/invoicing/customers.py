from dataclasses import dataclass, field


@dataclass
class Customer:
    name: str
    rules: list = field(default_factory=list)  # negotiated discounts
