from typing import Literal
from pydantic import BaseModel, Field

Quality = Literal["best", "1080", "720", "480", "mp3", "m4a"]


class DownloadRequest(BaseModel):
    urls: list[str] = Field(min_length=1, max_length=30)
    quality: Quality = "best"
    playlist: bool = False
    subtitles: bool = False
    adult_confirmed: bool = False
