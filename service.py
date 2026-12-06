import logging
from concurrent.futures import ThreadPoolExecutor, as_completed
from time import perf_counter

from sqlalchemy import select

from classifier import SentimentClassifier
from database import SessionLocal
from models import Article
from scraper import extract_article


logger = logging.getLogger(__name__)

MAX_WORKERS = 10


def process_article(
    url: str,
    classifier: SentimentClassifier,
) -> int:
    extracted = extract_article(url)

    sentiment = classifier.classify(extracted["main_text"])

    article = Article(
        **extracted,
        sentiment=sentiment,
    )

    with SessionLocal.begin() as session:
        session.add(article)
        session.flush()
        article_id = article.id

    return article_id


def process_batch(
    urls: list[str],
    classifier: SentimentClassifier,
    max_workers: int = MAX_WORKERS,
) -> int:
    total = len(urls)
    failed = 0
    start = perf_counter()

    logger.info(
        f"Processing {total} articles with up to {max_workers} workers"
    )

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(process_article, url, classifier): url
            for url in urls
        }

        for completed, future in enumerate(
            as_completed(futures), start=1
        ):
            url = futures[future]

            try:
                future.result()
            except Exception:
                logger.exception(
                    f"Article processing failed for URL: {url!r}"
                )
                failed += 1

            logger.info(
                f"Completed {completed}/{total} articles "
                f"({completed / total:.1%}); "
                f"successful: {completed - failed}; "
                f"failed: {failed}"
            )

    elapsed = perf_counter() - start

    logger.info(
        f"Batch finished in {elapsed:.2f} seconds; "
        f"successful: {total - failed}; failed: {failed}"
    )

    return failed


def get_articles() -> list[dict]:
    with SessionLocal() as session:
        statement = select(
            Article.id,
            Article.url,
            Article.source,
            Article.title,
            Article.publication_date,
            Article.sentiment,
        ).order_by(Article.id.desc())

        return [
            dict(row)
            for row in session.execute(statement).mappings()
        ]