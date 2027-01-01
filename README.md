<div align="center">
  <img src="assets/bluepeak_logo.svg" width="76" alt="BluePeak mountain logo">
  <h1>BluePeak · Enterprise Knowledge Copilot V2</h1>
  <p>Ask about company policies, follow up in the same conversation and check the sources behind each answer.</p>
  <p><strong>Python 3.12</strong> &nbsp;·&nbsp; LangGraph &nbsp;·&nbsp; FastAPI &nbsp;·&nbsp; Streamlit &nbsp;·&nbsp; PostgreSQL &nbsp;·&nbsp; Chroma</p>
  <p><a href="#how-it-works">Architecture</a> &nbsp; / &nbsp; <a href="#quick-start">Quick start</a> &nbsp; / &nbsp; <a href="#maintenance-mode">Administration</a> &nbsp; / &nbsp; <a href="#try-the-api">API</a> &nbsp; / &nbsp; <a href="#evaluation">Evaluation</a></p>
</div>

BluePeak is a retrieval-augmented generation (RAG) assistant for a fictional company. The [sample knowledge base](Business_documents/BluePeak%20_Solutions/) contains 37 synthetic Markdown documents across 12 departments. You can sign in with different roles to see how access permissions change what the assistant can retrieve.

### A conversation you can try

> **Employee** · I have 15 unused annual leave days at the end of March. Can I carry all of them forward?
>
> **BluePeak** · You can carry forward 8 days. The remaining 7 cannot transfer to the next leave year.
>
> **Employee** · How many days did I say I had left?
>
> **BluePeak** · You said you had 15 unused days.
>
> **Employee** · What if those were sick days?
>
> **BluePeak** · Sick leave expires at the end of the leave year. You cannot carry it forward.

The first question needs [HR-101 · Employee leave](Business_documents/BluePeak%20_Solutions/HR-101.md). The second can be answered from memory. The third uses the conversation to understand “those” and looks up a different rule. These are illustrative responses.

## What changed in V2

| V1 limitation | V2 implementation |
|---|---|
| All employees searched the same collection | JWT authentication and role-based access control restrict both search methods before ranking. |
| A fixed-size passage could lose its section context | Structure-aware chunking includes the heading hierarchy in the text used for retrieval. |
| Every subquery ran in parallel | A dependency graph schedules independent work together and waits for prerequisite answers. |
| A fixed number of results could include duplicates or miss evidence | Dynamic Top-K, chunk deduplication and selective retries adjust the evidence for each question. |
| Ambiguous questions and requests to recall earlier messages could trigger unnecessary searches | The router can ask for clarification, answer from memory or rewrite a follow-up for retrieval. |
| Policy changes required manual index maintenance | A separate admin app manages documents, versions, employee accounts and access levels. |

## How it works

```mermaid
flowchart TD
    A[Sign in and send a question] --> B[Verify token and conversation ownership]
    B --> C[Check input and load recent history]
    C --> D{What does the user need?}
    D -->|Recall or conversation| E[Reply using chat context]
    D -->|Ambiguous| F[Ask for clarification]
    D -->|Restricted| G[Explain the limitation]
    D -->|Company knowledge| H[Plan dependent and independent queries]
    H --> I[Search authorized chunks and rerank]
    I --> J{Enough evidence?}
    J -->|Missing evidence and retry available| K[Keep useful chunks and rewrite gaps]
    K --> I
    J -->|Ready or retry exhausted| L[Answer with sources and flag gaps]
    L --> M[Check output and grounding]
```

### Who can retrieve which documents?

The API verifies the JWT on each protected request. PostgreSQL uses the account's permissions, department and active document versions to select the chunk IDs available for retrieval.

| Document access level | Employee | Manager | Admin |
|---|---|---|---|
| General | Yes | Yes | Yes |
| Department | Own department | Own department | All |
| Confidential | No | Own department | All |
| Admin-only | No | No | Yes |

For example, an HR employee can read a general travel policy owned by Finance. A confidential Finance report is outside that employee's scope. Asking about Finance does not expand the employee's permissions.

- **Chroma** applies a `chunk_id` metadata filter to dense search.
- **BM25** builds its in-memory index from the same authorized chunks. The cache key uses the sorted set of active, authorized IDs. A different question can reuse the index when that set stays the same.
- **Reranking** receives candidates from these two filtered searches. The model never needs to decide which documents a user may open.

### Structure-aware chunking and contextual retrieval

[The Markdown chunker](RAG_system/heading_chunking.py) tracks headings and subheadings, splitting long sections into smaller passages. It keeps the original passage in metadata and prepends its heading path to the searchable text before embedding.

For example, a passage from HR-101 enters the index with its section context.

```text
Employee leave > Annual leave > Carry forward at year end

At the end of March, employees can transfer up to 8 unused
annual leave days into the next leave year.
```

This gives both semantic and keyword search the policy name and section, even when the passage itself uses shorthand. The context comes directly from the Markdown headings without an extra LLM call.

### Hybrid search and corrective retrieval

| Stage | Configuration per retrieval query |
|---|---|
| Dense search | Hosted BGE embeddings and Chroma, up to 6 candidates |
| Keyword search | BM25, up to 4 candidates |
| Weighted reciprocal rank fusion | 65% dense and 35% keyword, merged by chunk ID |
| Cohere reranking | Up to 6 ranked candidates |
| Dynamic Top-K | Keep up to 2, 4 or 6 chunks for simple, moderate or complex queries |

The router can plan up to four subqueries as a directed acyclic graph (DAG). Independent queries run concurrently. For *“Who approves a ₹65,000 travel reimbursement, and who currently holds that position?”* the first lookup identifies the required role. The second uses that role to look up the person.

After retrieval, one evaluator call per round checks the combined evidence against the subqueries. If part of the question remains unanswered, the workflow keeps useful chunks, rewrites the incomplete queries and retries them once. It deduplicates evidence by chunk ID before answer generation.

### Guardrails and memory

- Input checks validate the request, screen for personal information with Microsoft Presidio and apply NeMo Guardrails safety checks.
- The router uses recent PostgreSQL conversation history to resolve references. With no relevant history, “What is the deadline?” should trigger a clarification question.
- Output checks screen for sensitive data and secrets. A separate groundedness check compares business answers with their sources. Unsupported claims can trigger one regeneration attempt before a fallback.

## Quick start

Use Windows PowerShell, Python 3.12, Git and Docker Desktop. Docker runs PostgreSQL. The API, Streamlit apps and Chroma run locally. Hosted model calls require internet access and provider credentials.

### 1. Install the application

```powershell
git clone https://github.com/PChanduSaiReddy-2/enterprise-knowledge-copilot.git
cd enterprise-knowledge-copilot
py -3.12 -m venv .nv312
.\.nv312\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install streamlit nemoguardrails "psycopg[binary,pool]" PyJWT argon2-cffi python-multipart
python -m pip check
```

If `annoy` fails to compile on Windows, install the Visual Studio C++ build tools and retry.

### 2. Start PostgreSQL

For a new database, replace `replace_me` with a local development password. Use the same credentials in the database URL.

```powershell
docker run -d --name bluepeak-postgres -p 127.0.0.1:5442:5432 -e POSTGRES_USER=bluepeak -e POSTGRES_PASSWORD=replace_me -e POSTGRES_DB=bluepeak -v bluepeak_pgdata:/var/lib/postgresql/data postgres:16
docker exec bluepeak-postgres pg_isready -U bluepeak -d bluepeak
```

If the container already exists, run `docker start bluepeak-postgres` and use its original database name and credentials.

### 3. Configure the environment

Create a private `.env` file in the repository root. Check [model configuration](config/models.py) and [authentication settings](authentication/) for the variable names used by your checkout.

```dotenv
DATABASE_URL=postgresql://bluepeak:replace_me@127.0.0.1:5442/bluepeak
GOOGLE_API_KEY=your_google_api_key
CLOUDFLARE_ACCOUNT_ID=your_cloudflare_account_id
CLOUDFLARE_API_TOKEN=your_cloudflare_api_token
COHERE_API_KEY=your_cohere_api_key
JWT_SECRET_KEY=replace_with_a_random_secret
LANGSMITH_TRACING=false
```

Generate a local signing secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Keep credentials, original uploads, local indexes and runtime lock files out of Git.

### 4. Prepare the first account and knowledge base

Keep the chat server stopped during setup. From the repository root, initialize roles and permissions, create the first account with the `admin` role, then import the sample documents.

```powershell
python -m authentication.seed
python -m authentication.create_user
python -m RAG_system.injestion
```

The module name `injestion` matches the repository spelling. Check [the ingestion script](RAG_system/injestion.py) for a machine-specific data path. The sample directory has a space before the underscore in `BluePeak _Solutions`.

If a local path is required, use this repository-relative expression in the script.

```python
from pathlib import Path

DATA_PATH = Path(__file__).resolve().parents[1] / "Business_documents" / "BluePeak _Solutions"
```

Verify that documents have active versions in PostgreSQL and matching chunks in Chroma. The managed index persists between launches. BM25 loads on demand when a user searches.

### 5. Launch chat

Start the API in one terminal.

```powershell
python run_server.py
```

In a second terminal, open the repository root and start Streamlit.

```powershell
.\.nv312\Scripts\Activate.ps1
python -m streamlit run frontend.py
```

Open [BluePeak Chat](http://localhost:8501) and sign in. Use the [interactive API docs](http://127.0.0.1:8000/docs) to inspect the available routes.

## Maintenance mode

**Stop the chat server before starting administration. Keep PostgreSQL running.** The local mode lock prevents simultaneous chat and maintenance sessions using the same project copy.

```powershell
python run_admin.py
```

Open the local URL printed by Streamlit and sign in as an administrator. Manage employee accounts, roles, document access levels and Markdown documents here. Stop the admin process with Ctrl+C before restarting the chat server.

| Operation | What happens to the knowledge base |
|---|---|
| Add | Save the original Markdown, assign a document ID, embed the chunks and activate version 1. |
| Update | Compare document and indexing hashes. When an update is needed, keep the document ID and create a new version. Reuse unchanged chunk embeddings when the indexing configuration is compatible. |
| Delete | Deactivate the document so it is excluded from retrieval and remove its vectors from Chroma. |

PostgreSQL tracks the active version and chunk IDs. SHA-256 hashes detect content changes. The stable document ID identifies which policy an update replaces, even when every paragraph changes.

## Try the API

Use the login route in [FastAPI Docs](http://127.0.0.1:8000/docs) to obtain an access token. In PowerShell, enter the token without the `Bearer` prefix. Use the same account and thread for follow-ups.

```powershell
$api = "http://127.0.0.1:8000"
$token = Read-Host "Access token"
$headers = @{ Authorization = "Bearer $token" }
$thread = Invoke-RestMethod -Method Post -Uri "$api/conversations" -Headers $headers

function Send-BluePeakQuestion([string]$Question) {
    $body = @{ thread_id = $thread.thread_id; query = $Question } | ConvertTo-Json
    Invoke-RestMethod -Method Post -Uri "$api/chat" -Headers $headers -ContentType "application/json" -Body $body
}

Send-BluePeakQuestion "I have 15 days of annual leave left. How many can I carry forward?"
Send-BluePeakQuestion "How many unused days did I mention?"
Send-BluePeakQuestion "What about sick leave?"
```

## Evaluation

The [evaluation scripts](evaluations/) use DeepEval to measure retrieval quality and answer quality separately. Compare contextual precision, recall and relevancy with correctness, completeness, faithfulness and answer relevancy. V2 benchmark results are pending.

### Manual checks

| Test | Expected behavior |
|---|---|
| Ask “What is the deadline?” in a fresh thread | Ask which deadline the user means. |
| Ask an HR employee and a Finance manager about a confidential Finance report | Only the authorized manager can retrieve that report. Check the source IDs in both runs. |
| Ask who approves a claim and who holds that role | Resolve the approver role before searching for the person. |
| Update one section of a test policy in maintenance mode | A fresh chat cites the active version. Unchanged sections can reuse embeddings. |
| Ask a user to open another account's conversation | Reject the request before running the chat workflow. |

## Tracing and privacy

To inspect routing, retrieval, reranking and generation in LangSmith, set the following values in `.env` and restart the API.

```dotenv
LANGSMITH_TRACING=true
LANGSMITH_API_KEY=your_langsmith_key
LANGSMITH_PROJECT=BluePeak-Enterprise-RAG
```

Set `LANGSMITH_ENDPOINT` if your workspace uses a regional endpoint.

> [!IMPORTANT]
> Use synthetic inputs for tracing. The root trace can capture the original query before PII filtering. Hosted providers also receive data for embedding, reranking or generation. Review stored conversation history after permission changes before using real company data.

## Roadmap

- Redact sensitive data in logs and traces and test memory access after role changes.
- Calibrate reranking thresholds and run retrieval, end-to-end and access-control evaluations.
- Measure latency and cost, test concurrent requests and add rate limiting.
- Automate tests and builds, containerize the application and deploy with monitoring and alerts.

## Code guide

| Path | Responsibility |
|---|---|
| [frontend.py](frontend.py) · [api.py](api.py) | Chat interface, protected routes and request tracing |
| [authentication/](authentication/) | Accounts, password handling, JWT verification, roles and permissions |
| [workflow.py](workflow.py) · [prompts.py](prompts.py) | Routing, query planning, answer generation and retries |
| [RAG_system/](RAG_system/) | Ingestion, contextual chunking, hybrid retrieval and reranking |
| [document_management/](document_management/) | Document versions, hashes, chunk registration and embedding reuse |
| [run_admin.py](run_admin.py) · [admin/](admin/) | Maintenance interface for accounts and documents |
| [bluepeak_mode.py](bluepeak_mode.py) | Local chat and maintenance mode lock |
| [Guardrails/](Guardrails/) | Input safety, PII screening and output validation |
| [memory/](memory/) · [config/](config/) | Conversation history, database connections and model configuration |
| [evaluations/](evaluations/) | Test examples, judges and evaluation scripts |
