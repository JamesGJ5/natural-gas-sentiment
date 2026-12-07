# import logging

# from fastapi import BackgroundTasks, FastAPI, Form, Request
# from fastapi.responses import HTMLResponse, RedirectResponse
# from fastapi.templating import Jinja2Templates

# from classifier import OpenAIClassifier
# from service import (
#     get_articles,
#     get_batch_status,
#     run_batch,
#     try_start_batch,
# )

# from fastapi.staticfiles import StaticFiles

# logging.basicConfig(level=logging.INFO)

# app = FastAPI()
# app.mount("/static", StaticFiles(directory="static"), name="static")
# templates = Jinja2Templates(directory="templates")


# @app.get("/", response_class=HTMLResponse)
# def index(
#     request: Request,
#     empty: bool = False,
#     busy: bool = False,
# ):
#     errors = []

#     if empty:
#         errors.append("Please submit at least one URL.")

#     if busy:
#         errors.append("A batch is already being processed.")

#     batch = get_batch_status()

#     return templates.TemplateResponse(
#         request=request,
#         name="index.html",
#         context={
#             "articles": get_articles(),
#             "batch": batch,
#             "errors": errors,
#         },
#     )


# @app.post("/articles")
# def submit_articles(
#     background_tasks: BackgroundTasks,
#     urls: str = Form(...),
# ):
#     url_list = [
#         url.strip()
#         for url in urls.splitlines()
#         if url.strip()
#     ]

#     if not url_list:
#         return RedirectResponse(url="/?empty=true", status_code=303)

#     classifier = OpenAIClassifier()

#     if not try_start_batch(len(url_list)):
#         return RedirectResponse(url="/?busy=true", status_code=303)

#     background_tasks.add_task(
#         run_batch,
#         url_list,
#         classifier,
#     )

#     return RedirectResponse(url="/", status_code=303)


# @app.get("/api/articles")
# def list_articles():
#     return get_articles()


# @app.get("/api/batch")
# def batch_status():
#     batch = get_batch_status()

#     return {
#         "batch": batch,
#         "articles": get_articles(),
#     }

import logging

from fastapi import BackgroundTasks, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from classifier import OpenAIClassifier
from constants import MAX_BATCH_SIZE
from scraper import validate_url
from service import (
    get_articles,
    get_batch_status,
    run_batch,
    try_start_batch,
)


logging.basicConfig(level=logging.INFO)

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")


def render_index(
    request: Request,
    errors: list[str] | None = None,
    url_errors: list[dict] | None = None,
    urls: str = "",
    status_code: int = 200,
):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "articles": get_articles(),
            "batch": get_batch_status(),
            "errors": errors or [],
            "url_errors": url_errors or [],
            "urls": urls,
            "max_batch_size": MAX_BATCH_SIZE,
        },
        status_code=status_code,
    )


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return render_index(request)


@app.post("/articles")
def submit_articles(
    request: Request,
    background_tasks: BackgroundTasks,
    urls: str = Form(""),
):
    url_list = [
        url.strip()
        for url in urls.splitlines()
        if url.strip()
    ]

    if not url_list:
        return render_index(
            request,
            errors=["Please submit at least one URL."],
            urls=urls,
            status_code=422,
        )

    if len(url_list) > MAX_BATCH_SIZE:
        return render_index(
            request,
            errors=[
                f"A maximum of {MAX_BATCH_SIZE:,} URLs may be submitted."
            ],
            urls=urls,
            status_code=422,
        )

    url_errors = []

    for url in url_list:
        try:
            validate_url(url)
        except ValueError as exc:
            url_errors.append({
                "url": url,
                "reason": str(exc),
            })

    if url_errors:
        return render_index(
            request,
            errors=[
                f"Batch rejected: {len(url_errors)} invalid URL(s)."
            ],
            url_errors=url_errors,
            urls=urls,
            status_code=422,
        )

    # Remove duplicate URLs while preserving submission order.
    url_list = list(dict.fromkeys(url_list))

    classifier = OpenAIClassifier()

    if not try_start_batch(len(url_list)):
        return render_index(
            request,
            errors=["A batch is already being processed."],
            urls=urls,
            status_code=409,
        )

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