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


logger = logging.getLogger(__name__)

MAX_WORKERS = 10

_batch_lock = Lock()

_batch_state = {
    "status": "idle",
    "total": 0,
    "completed": 0,
    "failed": 0,
    "skipped": 0,
}

# TODO: dataclass over dict
def get_batch_status() -> dict:
    with _batch_lock:
        return _batch_state.copy()


def try_start_batch(total: int) -> bool:
    with _batch_lock:
        if _batch_state["status"] == "running":
            return False

        _batch_state.update(
            status="running",
            total=total,
            completed=0,
            failed=0,
            skipped=0,
        )

        return True

def get_unprocessed_urls(urls: list[str]) -> list[str]:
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
        _batch_state.update(
            completed=completed,
            failed=failed,
        )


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
    # TODO: this might not be clear enough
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
            _batch_state.update(
                skipped=skipped,
                completed=skipped,
            )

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
            _batch_state["status"] = "failed"

    else:
        with _batch_lock:
            _batch_state["status"] = "completed"


def get_articles() -> list[dict]:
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
            dict(row)
            for row in session.execute(statement).mappings()
        ]