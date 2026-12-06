from classifier import SentimentClassifier
from database import SessionLocal
from models import Article
from scraper import extract_article
from sqlalchemy import select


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