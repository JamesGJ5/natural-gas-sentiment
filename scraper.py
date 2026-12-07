from datetime import date
import os
import httpx
from trafilatura import bare_extraction

import logging

from constants import MAX_URL_LENGTH

from dataclasses import dataclass

logger = logging.getLogger(__name__)


ALLOWED_HOSTS = {"www.eia.gov", "eia.gov"}

def validate_url(url: str) -> httpx.URL:
    if len(url) > MAX_URL_LENGTH:
        raise ValueError("URL exceeds maximum permitted length")

    # Ord < 32 => ASCII control characters 0-31 (e.g. ESC), 127 => DEL
    if any(char.isspace() or ord(char) < 32 or ord(char) == 127
           for char in url):
        raise ValueError("URL contains invalid characters")

    try:
        parsed_url = httpx.URL(url)
    except httpx.InvalidURL as exc:
        raise ValueError("URL could not be parsed by HTTPX") from exc

    if parsed_url.scheme != "https":
        raise ValueError("URL must use HTTPS")

    if parsed_url.host not in ALLOWED_HOSTS:
        raise ValueError("Hostname is not permitted")

    if parsed_url.port not in (None, 443):
        raise ValueError("Port is not permitted")

    if parsed_url.userinfo:
        raise ValueError("URL must not contain credentials")

    return parsed_url

@dataclass(frozen=True)
class ExtractedArticle:
    url: str
    source: str
    title: str | None
    publication_date: date | None
    main_text: str

def extract_article(url: str) -> ExtractedArticle:
    parsed_url = validate_url(url)

    response = httpx.get(
        parsed_url,
        timeout=15.0,
        follow_redirects=False,
        headers={
            "User-Agent": os.environ["SCRAPER_USER_AGENT"],
        },
    )

    response.raise_for_status()

    content_type = (
        response.headers.get("content-type", "")
        .split(";", 1)[0]
        .strip()
        .lower()
    )

    if content_type not in {"text/html", "application/xhtml+xml"}:
        raise ValueError("Response is not HTML")

    article = bare_extraction(
        response.content,
        url=url,
        with_metadata=True,
        include_comments=False,
        include_tables=False,
    )

    if article is None or not article.text:
        raise ValueError("Article text could not be extracted")

    publication_date = (
        date.fromisoformat(article.date)
        if article.date
        else None
    )

    return ExtractedArticle(
        url=url,
        source=parsed_url.host.removeprefix("www."),    # For standardisation with other input URLs which may not include this
        title=article.title,
        publication_date=publication_date,
        main_text=article.text,
    )