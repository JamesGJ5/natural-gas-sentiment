const POLL_INTERVAL_MS = 3000;

const initialBatch = JSON.parse(
    document.getElementById("initial-batch").textContent
);

const submitButton = document.getElementById("submit-button");
const batchStatus = document.getElementById("batch-status");
const batchProgress = document.getElementById("batch-progress");
const articlesBody = document.getElementById("articles-body");
const pollError = document.getElementById("poll-error");


function renderBatch(batch) {
    submitButton.disabled = batch.status === "running";
    batchProgress.hidden = batch.status !== "running";

    batchProgress.max = Math.max(batch.total, 1);
    batchProgress.value = batch.completed;

    const successful = batch.completed - batch.failed;

    const summary =
        `${batch.completed}/${batch.total} articles processed; ` +
        `${successful} successful; ${batch.failed} failed.`;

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
    const fragment = document.createDocumentFragment();

    for (const article of articles) {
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

        fragment.appendChild(row);
    }

    articlesBody.replaceChildren(fragment);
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


renderBatch(initialBatch);

if (initialBatch.status === "running") {
    pollBatch();
}