from typing import Optional


class Asset:
    name: str
    type: str
    media: Optional[str]


class Review:
    status: str
    reviewer: Optional[str]
    comment: Optional[str]


class Version:
    number: int
    storage_key: str
    usd_format: str
    author: str
