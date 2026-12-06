import logging

from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from classifier import OpenAIClassifier
from service import get_articles, process_article


app = FastAPI()
templates = Jinja2Templates(directory="templates")
logger = logging.getLogger(__name__)


@app.get("/", response_class=HTMLResponse)
def index(request: Request, failed: int = 0, empty: bool = False):
    errors = []

    if empty:
        errors.append("Please submit at least one URL.")

    if failed > 0:
        errors.append(f"Failed to process {failed} article(s).")

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "articles": get_articles(),
            "errors": errors,
        },
    )


@app.post("/articles")
def submit_articles(urls: str = Form(...)):
    url_list = [
        url.strip()
        for url in urls.splitlines()
        if url.strip()
    ]

    if not url_list:
        return RedirectResponse(url="/?empty=true", status_code=303)

    classifier = OpenAIClassifier()
    failed = 0

    for url in url_list:
        try:
            process_article(url, classifier)
        except Exception:
            logger.exception(f"Article processing failed for URL: {url!r}")
            failed += 1

    if failed:
        return RedirectResponse(
            url=f"/?failed={failed}",
            status_code=303,
        )

    return RedirectResponse(url="/", status_code=303)


@app.get("/api/articles")
def list_articles():
    return get_articles()