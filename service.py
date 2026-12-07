import logging
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from threading import Lock
from time import perf_counter

from sqlalchemy import select

from classifier import SentimentClassifier
from database import SessionLocal
from models import Article
from scraper import extract_article

from dataclasses import dataclass, replace
from datetime import date

from typing import Literal


logger = logging.getLogger(__name__)

MAX_WORKERS = 10

@dataclass
class BatchStatus:
    status: Literal["idle", "running", "completed", "failed"] = "idle"
    total: int = 0
    completed: int = 0
    failed: int = 0
    skipped: int = 0


_batch_lock = Lock()
_batch_state = BatchStatus()

def get_batch_status() -> BatchStatus:
    with _batch_lock:
        return replace(_batch_state)


def try_start_batch(batch_size: int) -> bool:
    with _batch_lock:
        if _batch_state.status == "running":
            return False

        _batch_state.status = "running"
        _batch_state.total = batch_size
        _batch_state.completed = 0
        _batch_state.failed = 0
        _batch_state.skipped = 0

        return True

def get_unprocessed_urls(urls: list[str]) -> list[str]:
    """Return URLs not already stored in the database, preserving submission order."""
    with SessionLocal() as session:
        statement = select(Article.url).where(
            Article.url.in_(urls)
        )

        existing_urls = set(session.scalars(statement))

    return [
        url for url in urls
        if url not in existing_urls
    ]

def update_batch_progress(
    completed: int,
    failed: int,
) -> None:
    with _batch_lock:
        _batch_state.completed = completed
        _batch_state.failed = failed


def process_article(
    url: str,
    classifier: SentimentClassifier,
) -> int:
    extracted = extract_article(url)

    sentiment = classifier.classify(extracted.main_text)

    article = Article(
        url=extracted.url,
        source=extracted.source,
        title=extracted.title,
        publication_date=extracted.publication_date,
        main_text=extracted.main_text,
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
    # Optional callback: on_progress(handled, failed)
    on_progress: Callable[[int, int], None] | None = None,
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

            if on_progress is not None:
                on_progress(completed, failed)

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

def run_batch(
    urls: list[str],
    classifier: SentimentClassifier,
) -> None:
    try:
        unprocessed_urls = get_unprocessed_urls(urls)

        skipped = len(urls) - len(unprocessed_urls)

        with _batch_lock:
            _batch_state.skipped = skipped
            _batch_state.completed = skipped

        logger.info(
            f"Skipping {skipped} previously processed articles; "
            f"{len(unprocessed_urls)} new articles to process"
        )

        def report_progress(
            completed: int,
            failed: int,
        ) -> None:
            update_batch_progress(
                completed=skipped + completed,
                failed=failed,
            )

        if unprocessed_urls:
            process_batch(
                unprocessed_urls,
                classifier,
                on_progress=report_progress,
            )

    except Exception:
        logger.exception("Batch processing terminated unexpectedly")

        with _batch_lock:
            _batch_state.status = "failed"

    else:
        with _batch_lock:
            _batch_state.status = "completed"

@dataclass(frozen=True)
class ArticleSummary:
    id: int
    url: str
    source: str
    title: str | None
    publication_date: date | None
    sentiment: str

def get_articles() -> list[ArticleSummary]:
    with SessionLocal() as session:
        statement = select(
            Article.id,
            Article.url,
            Article.source,
            Article.title,
            Article.publication_date,
            Article.sentiment,
        ).order_by(
            Article.publication_date.desc().nulls_last(),
            Article.id.desc(),
        )

        return [
            ArticleSummary(**row)
            for row in session.execute(statement).mappings()
        ]