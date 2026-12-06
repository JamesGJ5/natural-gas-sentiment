from datetime import date

import httpx
from trafilatura import bare_extraction


ALLOWED_HOSTS = {"www.eia.gov", "eia.gov"}


def extract_article(url: str) -> dict:
    parsed_url = httpx.URL(url)

    if (
        parsed_url.scheme != "https"
        or parsed_url.host not in ALLOWED_HOSTS
        or parsed_url.port not in (None, 443)
        or parsed_url.userinfo
    ):
        raise ValueError("URL is not permitted")

    response = httpx.get(
        parsed_url,
        timeout=15.0,
        follow_redirects=False,
    )
    response.raise_for_status()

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

    return {
        "url": url,
        "source": parsed_url.host.removeprefix("www."),
        "title": article.title,
        "publication_date": publication_date,
        "main_text": article.text,
    }