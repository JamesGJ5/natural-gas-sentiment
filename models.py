from datetime import date

from sqlalchemy import Date, String, Text, Index
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class Article(Base):
    __tablename__ = "articles"
    __table_args__ = (
        Index("ux_articles_url", "url", unique=True),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    url: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    publication_date: Mapped[date | None] = mapped_column(Date)
    main_text: Mapped[str] = mapped_column(Text)
    sentiment: Mapped[str] = mapped_column(String(4))

    # Future fields:
    # authors
    # access_date
    # tags