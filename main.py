import logging

from fastapi import BackgroundTasks, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from classifier import OpenAIClassifier
from service import (
    get_articles,
    get_batch_status,
    run_batch,
    try_start_batch,
)

from fastapi.staticfiles import StaticFiles

logging.basicConfig(level=logging.INFO)

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


@app.get("/", response_class=HTMLResponse)
def index(
    request: Request,
    empty: bool = False,
    busy: bool = False,
):
    errors = []

    if empty:
        errors.append("Please submit at least one URL.")

    if busy:
        errors.append("A batch is already being processed.")

    batch = get_batch_status()

    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "articles": get_articles(),
            "batch": batch,
            "errors": errors,
        },
    )


@app.post("/articles")
def submit_articles(
    background_tasks: BackgroundTasks,
    urls: str = Form(...),
):
    url_list = [
        url.strip()
        for url in urls.splitlines()
        if url.strip()
    ]

    if not url_list:
        return RedirectResponse(url="/?empty=true", status_code=303)

    classifier = OpenAIClassifier()

    if not try_start_batch(len(url_list)):
        return RedirectResponse(url="/?busy=true", status_code=303)

    background_tasks.add_task(
        run_batch,
        url_list,
        classifier,
    )

    return RedirectResponse(url="/", status_code=303)


@app.get("/api/articles")
def list_articles():
    return get_articles()


@app.get("/api/batch")
def batch_status():
    batch = get_batch_status()

    return {
        "batch": batch,
        "articles": get_articles(),
    }