const POLL_INTERVAL_MS = 3000;
const PAGE_SIZE = 50;

const initialBatch = JSON.parse(
    document.getElementById("initial-batch").textContent
);

const submitButton = document.getElementById("submit-button");
const batchStatus = document.getElementById("batch-status");
const batchProgress = document.getElementById("batch-progress");
const articlesBody = document.getElementById("articles-body");
const pollError = document.getElementById("poll-error");

const articleForm = document.getElementById("article-form");
const urlsInput = document.getElementById("urls");
const validationError = document.getElementById("validation-error");

const MAX_BATCH_SIZE = Number(articleForm.dataset.maxBatchSize);

const previousPageButton = document.getElementById("previous-page");
const nextPageButton = document.getElementById("next-page");
const pageInfo = document.getElementById("page-info");

let currentPage = 1;
let articleRows = Array.from(articlesBody.rows);


articleForm.addEventListener("submit", (event) => {
    const urlCount = urlsInput.value
        .split(/\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/)
        .map(url => url.trim())
        .filter(Boolean)
        .length;

    validationError.hidden = true;

    if (urlCount === 0) {
        event.preventDefault();

        validationError.textContent =
            "Please submit at least one URL.";

        validationError.hidden = false;

    } else if (urlCount > MAX_BATCH_SIZE) {
        event.preventDefault();

        validationError.textContent =
            `You submitted ${urlCount.toLocaleString()} URLs. ` +
            `The maximum is ${MAX_BATCH_SIZE.toLocaleString()}.`;

        validationError.hidden = false;
    }
});


urlsInput.addEventListener("input", () => {
    validationError.hidden = true;
});


function renderBatch(batch) {
    submitButton.disabled = batch.status === "running";
    batchProgress.hidden = batch.status !== "running";

    batchProgress.max = Math.max(batch.total, 1);
    batchProgress.value = batch.completed;

    const successful =
        batch.completed - batch.failed - batch.skipped;

    const summary =
        `${batch.completed}/${batch.total} articles handled; ` +
        `${successful} successful; ` +
        `${batch.failed} failed; ` +
        `${batch.skipped} previously processed (skipped).`;

    switch (batch.status) {
        case "idle":
            batchStatus.textContent = "No active batch.";
            break;

        case "running":
            batchStatus.textContent = `Processing: ${summary}`;
            break;

        case "completed":
            batchStatus.textContent = `Batch completed: ${summary}`;
            break;

        case "failed":
            batchStatus.textContent =
                `Batch terminated unexpectedly: ${summary}`;
            break;
    }
}


function renderArticles(articles) {
    articleRows = articles.map(article => {
        const row = document.createElement("tr");

        const urlCell = row.insertCell();
        const link = document.createElement("a");

        link.href = article.url;
        link.textContent = article.url;

        urlCell.appendChild(link);

        row.insertCell().textContent = article.source;
        row.insertCell().textContent = article.title || "Unknown";
        row.insertCell().textContent =
            article.publication_date || "Unknown";
        row.insertCell().textContent = article.sentiment;

        return row;
    });

    renderPage();
}


async function pollBatch() {
    try {
        const response = await fetch("/api/batch", {
            cache: "no-store"
        });

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }

        const data = await response.json();

        renderArticles(data.articles);
        renderBatch(data.batch);

        pollError.hidden = true;

        if (data.batch.status === "running") {
            setTimeout(pollBatch, POLL_INTERVAL_MS);
        }

    } catch (error) {
        console.error("Polling failed:", error);

        pollError.hidden = false;

        setTimeout(pollBatch, POLL_INTERVAL_MS);
    }
}

function renderPage() {
    const totalArticles = articleRows.length;
    const totalPages = Math.max(
        1, Math.ceil(totalArticles / PAGE_SIZE)
    );

    currentPage = Math.min(currentPage, totalPages);

    const start = (currentPage - 1) * PAGE_SIZE;
    const end = start + PAGE_SIZE;

    articlesBody.replaceChildren(
        ...articleRows.slice(start, end)
    );

    pageInfo.textContent =
        `Page ${currentPage} of ${totalPages} ` +
        `(${totalArticles.toLocaleString()} articles)`;

    previousPageButton.disabled = currentPage === 1;
    nextPageButton.disabled = currentPage === totalPages;
}

previousPageButton.addEventListener("click", () => {
    currentPage--;
    renderPage();
});


nextPageButton.addEventListener("click", () => {
    currentPage++;
    renderPage();
});

renderPage();

renderBatch(initialBatch);

if (initialBatch.status === "running") {
    pollBatch();
}