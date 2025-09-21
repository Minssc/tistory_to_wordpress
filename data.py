from dataclasses import dataclass, fields
import html
from typing import Any, Literal, Type, TypeVar

from settings import API_POSTS, API_MEDIA


T = TypeVar('T', bound='From_JSON')
@dataclass
class From_JSON:
    @classmethod
    def from_json(cls: Type[T], data: dict[str, Any]) -> T:
        """Drops all unknown keys from provided json data."""

        known_keys = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known_keys})
    
@dataclass
class Media_JSON(From_JSON):
    source_url: str
    id: int
    api:str = API_MEDIA

@dataclass
class Post_JSON(From_JSON):
    link: str
    id: int
    content: str
    title: str
    date_gmt: str
    api:str = API_POSTS

    @classmethod
    def from_json(cls, data: dict[str, Any]): # wp resp is shaped {'rendered':'content', 'protected':False}, peel it off. 
        data_copy = data.copy()
        if 'title' in data_copy and isinstance(data_copy['title'], dict):
            data_copy['title'] = html.unescape(data_copy['title'].get('rendered', '')).replace('–', '-')
        if 'content' in data_copy and isinstance(data_copy['content'], dict):
            data_copy['content'] = html.unescape(data_copy['content'].get('rendered', ''))
        return super().from_json(data_copy)

@dataclass
class Post_Data:
    title: str
    content: str
    status: Literal['publish', 'future', 'draft', 'pending'] = 'publish'
    date_gmt: str | None = None
    author: str | None = None
    featured_media: int | None = None
    categories: list[int] | None = None
    meta: dict | None = None
