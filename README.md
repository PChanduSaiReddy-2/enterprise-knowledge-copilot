<div align="center">
  <img src="assets/bluepeak_logo.svg" width="76" alt="BluePeak mountain logo">
  <h1>BluePeak · Enterprise Knowledge Copilot</h1>
  <p>Ask a question across company policies, follow up in the same conversation, and check the sources behind the answer.</p>
  <p><strong>Python 3.12</strong> &nbsp;·&nbsp; LangGraph &nbsp;·&nbsp; FastAPI &nbsp;·&nbsp; Streamlit &nbsp;·&nbsp; PostgreSQL</p>
  <p><a href="#how-it-works">Architecture</a> &nbsp; / &nbsp; <a href="#quick-start">Quick start</a> &nbsp; / &nbsp; <a href="#try-the-api">API</a> &nbsp; / &nbsp; <a href="#evaluation">Evaluation</a></p>
</div>

BluePeak is a retrieval-augmented generation (RAG) assistant for a fictional company. It searches 16 Markdown documents covering HR, finance, sales, customer support, engineering, security and operations. The [sample knowledge base](Business_documents/BluePeak%20_Solutions/) is synthetic, so you can inspect the policies and check the answers yourself.

### A conversation you can try

> **Employee** · I have 15 unused annual leave days at the end of March. Can I carry all of them forward?
>
> **BluePeak** · You can carry forward up to 8 days. The remaining 7 cannot be carried into the next leave year.
>
> **Employee** · What if those were sick days?
>
> **BluePeak** · Sick leave expires at the end of the leave year. You cannot carry those days forward.

Illustrative answers based on [HR-101 · Employee leave](Business_documents/BluePeak%20_Solutions/HR-101.md). The follow-up tests whether the assistant can resolve “those” using the conversation history.

## How it works

A question like *“Compare Growth and Enterprise on pricing, API limits and outage recovery”* spans three policies. LangGraph can split it into up to four independent queries and search for them concurrently. Each query gets its own ranked results.

```mermaid
flowchart TD
    A[Streamlit chat] --> B[FastAPI]
    B --> C{Input checks}
    C -->|Blocked| D[Return explanation]
    C -->|Accepted| E[Load history from PostgreSQL]
    E --> F{Classify question}
    F -->|Out of scope| G[Explain supported topics]
    F -->|Conversation| H[Generate reply]
    F -->|Business| I[Build up to four parallel queries]
    I --> J[Chroma vector search]
    I --> K[BM25 keyword search]
    J --> L[Weighted rank fusion]
    K --> L
    L --> M[Cohere reranking]
    M --> H
    H --> N{Output checks}
    N -->|Blocked| O[Safe fallback]
    N -->|Conversation passes| P[Save turn and reply]
    N -->|Business passes| Q{Grounded in sources?}
    Q -->|Yes| P
    Q -->|First failure| H
    Q -->|Retry exhausted| O
```

### Retrieval settings

| Stage | Current configuration | Purpose |
|---|---|---|
| [Ingestion](RAG_system/injestion.py) | 400 characters per chunk, 60 overlap | Preserve context across chunk boundaries |
| [Dense search](RAG_system/retriever_hybrid.py) | Gemini embeddings, Chroma, top 6 | Find passages with similar meaning |
| [Keyword search](RAG_system/retriever_hybrid.py) | BM25, top 4 | Match exact terms such as plan names and policy IDs |
| Rank fusion | 65% dense, 35% BM25, RRF constant 60 | Combine rankings without comparing raw scores |
| [Reranking](RAG_system/rag_subGraph.py) | Cohere Rerank v3.5 returns up to 3, the graph keeps 2 | Select evidence for each subquery |

**Top 2 applies per subquery.** Four subqueries can contribute up to eight chunks to the final prompt. The workflow concatenates the results, so the same passage can appear more than once.

### Reliability and memory

- **Input checks** validate the request, use Microsoft Presidio to detect sensitive data, and run a NeMo Guardrails safety check before routing.
- **Answer checks** screen generated text for personal data and secrets. A separate Gemini call checks business answers against the retrieved evidence. Unsupported claims trigger one regeneration attempt before a fallback.
- **Conversation history** lives in PostgreSQL. The router uses up to four recent messages to interpret follow-ups. Reusing a thread ID continues the conversation.

## Quick start

These commands use **Windows PowerShell**, Python 3.12, Git and Docker Desktop. Docker runs PostgreSQL. The Python services and local Chroma index run on your computer.

### 1. Install the application

```powershell
git clone https://github.com/PChanduSaiReddy-2/enterprise-knowledge-copilot.git
cd enterprise-knowledge-copilot
py -3.12 -m venv .nv312
.\.nv312\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install streamlit nemoguardrails "psycopg[binary,pool]"
python -m pip check
```

The second install command adds runtime dependencies missing from the current requirements file. If the installer reports a native build error for `annoy`, install the C++ build tools for Visual Studio and retry.

### 2. Start PostgreSQL

Choose a local development password and use the same value in the database URL below. The following example binds PostgreSQL to the loopback interface and stores data in a named Docker volume.

```powershell
docker run -d --name bluepeak-postgres -p 127.0.0.1:5442:5432 -e POSTGRES_USER=bluepeak -e POSTGRES_PASSWORD=replace_me -e POSTGRES_DB=bluepeak -v bluepeak_pgdata:/var/lib/postgresql/data postgres:16
docker exec bluepeak-postgres pg_isready -U bluepeak -d bluepeak
```

On later starts, run `docker start bluepeak-postgres`. If you already have PostgreSQL, point `DATABASE_URL` at your existing database instead.

### 3. Configure credentials

Create a file named `.env` in the repository root. Get credentials from [Google AI Studio](https://aistudio.google.com/apikey) and [Cohere](https://dashboard.cohere.com/api-keys).

```dotenv
GOOGLE_API_KEY=your_google_api_key
COHERE_API_KEY=your_cohere_api_key
DATABASE_URL=postgresql://bluepeak:replace_me@127.0.0.1:5442/bluepeak
LANGSMITH_TRACING=false
```

The current [model configuration](config/models.py) uses `gemini-3.1-flash-lite` for chat and `gemini-embedding-001` for embeddings. Changing the embedding model requires a fresh index.

### 4. Build the knowledge base

**Before the first run**, replace the machine-specific `DATA_PATH` assignment in [RAG_system/injestion.py](RAG_system/injestion.py) with the following line. The space before the underscore in the directory name is intentional.

```python
DATA_PATH = Path(__file__).resolve().parents[1] / "Business_documents" / "BluePeak _Solutions"
```

Run from the repository root. The module name matches the spelling in the repository.

```powershell
python -m RAG_system.injestion
```

This creates the `business_knowledge` collection under `chroma_db/`. The app builds its in-memory BM25 index from these chunks at startup. When changing chunk size or overlap, stop the app and move the old index to a backup location before rebuilding.

### 5. Launch the app

In the first terminal, start FastAPI. It initializes the connection pool and chat history table.

```powershell
python run_server.py
```

In a second terminal, open the same repository root and start Streamlit.

```powershell
.\.nv312\Scripts\Activate.ps1
python -m streamlit run frontend.py
```

Open [BluePeak Chat](http://localhost:8501) or explore the [interactive API docs](http://127.0.0.1:8000/docs).

## Try the API

Create a conversation with `POST /conversations`, then send its UUID with each `POST /chat` request.

```powershell
$api = "http://127.0.0.1:8000"
$thread = Invoke-RestMethod -Method Post -Uri "$api/conversations"

function Send-BluePeakQuestion([string]$Question) {
    $body = @{ thread_id = $thread.thread_id; query = $Question } | ConvertTo-Json
    Invoke-RestMethod -Method Post -Uri "$api/chat" -ContentType "application/json" -Body $body
}

Send-BluePeakQuestion "How much annual leave can I carry forward?"
Send-BluePeakQuestion "What about sick leave?"
```

The response contains `thread_id`, `response` and `memory_saved`. If `memory_saved` is false, the answer was generated but the turn could not be saved.

## Tracing

To inspect a request in LangSmith, update the tracing setting in `.env`, add your project credentials and restart the API.

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your_langsmith_key
LANGSMITH_PROJECT=BluePeak-Enterprise-RAG
```

Set `LANGSMITH_ENDPOINT` to your workspace's regional endpoint if needed. Open **BluePeak Chat** to compare time spent on safety checks, routing, retrieval, generation and groundedness. Trace metadata includes the conversation's `thread_id`.

> [!IMPORTANT]
> The root trace records the original query before PII filtering. Use synthetic inputs when tracing. Hosted model and reranking calls also send data outside your machine. The API uses thread IDs for conversation continuity and does not implement user authentication or document-level access control.

## Evaluation

The [evaluation suite](evaluations/) runs separately from the live chatbot. It uses DeepEval with a Cloudflare Workers AI judge, `@cf/zai-org/glm-4.7-flash`. The chatbot itself continues to use Gemini.

| Run | What it measures |
|---|---|
| [Single-turn](evaluations/single_turn.py) | Answer relevancy, correctness, completeness and faithfulness. Blocked or context-free responses skip faithfulness. |
| [Retrieval](evaluations/retrieval_eval.py) | Contextual precision, recall and relevancy on reranked chunks. This calls the retrieval subgraph directly, bypassing query decomposition and answer generation. |

Install the evaluation dependencies and add the following two values to the root `.env` file. The [judge](evaluations/judge.py) reads that file directly.

```powershell
python -m pip install "deepeval==4.3.7" "portalocker[win32]"
```

```dotenv
CLOUDFLARE_ACCOUNT_ID=your_cloudflare_account_id
CLOUDFLARE_API_TOKEN=your_workers_ai_token
```

For hosted experiment reports, optionally run `deepeval login` before evaluating. Run either command from the repository root.

```powershell
python -m evaluations.retrieval_eval
python -m evaluations.single_turn
```

Single-turn evaluation uses PostgreSQL and saves test conversations. Use a separate development database if you want to keep them out of chat history. Both scripts call hosted services and consume provider quotas.

### What the first retrieval experiment revealed

An earlier 10-question run used 800-character chunks, 130 characters of overlap and three final chunks per query. The judge gave high marks for ranking and coverage, yet found that much of the retrieved text was unrelated to the question.

| Metric | Mean score | What it tells us |
|---|---:|---|
| Contextual precision | 0.98 | Useful chunks generally appeared early. |
| Contextual recall | 0.90 | The retrieved evidence covered most expected facts. |
| Contextual relevancy | 0.32 | Many statements in those chunks were unrelated to the question. |

One relevancy evaluation errored, leaving nine valid relevancy scores. These are historical results. The current smaller chunks and lower retrieval limit still need a comparable run to establish whether they improved the trade-off.

<details>
<summary><strong>Reproducing and interpreting the experiments</strong></summary>

- The current [dataset](evaluations/dataset.py) contains nine active examples. The retrieval script selects the first seven. Keep the question set and judge fixed when comparing configurations.
- The retrieval script currently logs `top_k=3`, while the graph passes up to two chunks per query. Set the logged value to `2` before comparing runs.
- Ingestion indexes Markdown only. Questions about open tickets or at-risk accounts rely on CSV records that this index cannot retrieve. Label those as unavailable-information tests or add CSV ingestion before scoring them as factual lookups.
- Review errors separately from low scores. A judge timeout produces no quality measurement.

</details>

## Code guide

| File or directory | Responsibility |
|---|---|
| [frontend.py](frontend.py) · [api.py](api.py) | Streamlit interface, FastAPI routes and request tracing |
| [workflow.py](workflow.py) · [prompts.py](prompts.py) | LangGraph routing, generation, grounding and retry logic |
| [RAG_system/](RAG_system/) | Indexing, hybrid search and Cohere reranking |
| [Guardrails/](Guardrails/) | Validation, PII checks, safety classification and output checks |
| [memory/](memory/) · [config/](config/) | Chat history, database connections and model configuration |
| [evaluations/](evaluations/) | Golden examples, judge configuration and evaluation scripts |
