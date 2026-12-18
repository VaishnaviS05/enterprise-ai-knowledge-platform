# Enterprise AI Knowledge Management Platform

An enterprise document-management and knowledge platform. It provides
authenticated document workflows, OCR and text extraction, PostgreSQL
full-text search, optional OpenAI embeddings and grounded chat through
ChromaDB/LangChain, summaries, analytics, audit records, and in-app
notifications. Docker, Kubernetes, and AWS deployment configurations are
provided; deploying them to production still requires environment-specific
secrets, infrastructure, review, and operational validation.

## What is implemented now

- FastAPI application with OpenAPI/Swagger documentation.
- Responsive React workspace with registration, login, navigation, document
  upload/list/text preview/download/delete, and account settings.
- JWT-based authentication and user/role APIs.
- Role checks that allow only administrators to manage users and administrators
  or owners to access documents; inactive users cannot log in or continue using
  existing access tokens.
- PostgreSQL persistence through SQLAlchemy and Alembic.
- Named database constraints for valid roles, document types, processing
  states, and positive file sizes; indexes support document listing by owner and
  upload date.
- Authenticated document upload, listing, download, and deletion. Administrators
  can access all documents; regular users are limited to their own documents.
- PDF, DOCX, TXT, CSV, and XLSX validation and text extraction.
- OCR fallback for image-only PDF pages and a separate image OCR service.
- Text normalization that removes NULs, normalizes Unicode and line endings,
  reduces excess whitespace, and preserves paragraph boundaries.
- Per-document processing status (`processing`, `completed`, or `failed`) and
  timestamps/errors for text extraction.
- Authenticated endpoint for reading a user's extracted document text.
- Configurable overlapping text chunks with source metadata, page references,
  OCR status, and embedding-index status.
- Optional OpenAI embedding/chat integration with model-specific Chroma
  collections, document-scoped retrieval, source citations, and a
  no-relevant-context response. AI is off unless explicitly enabled.
- Authenticated conversation history and document-scoped short/detailed
  summaries with persistent results.
- PostgreSQL full-text document search with type, date, category, department,
  owner, sorting, and pagination filters.
- Role-scoped analytics, audit events, and in-app notifications.
- Optional S3 original-file storage using the AWS credential provider chain.
- Security controls including JWT revocation, login/logout audit events,
  request limits, host/CORS allowlists, and response security headers.
- Docker Compose, Kubernetes examples, AWS Terraform configuration, and
  operational/backup documentation.

The default local setup validates, stores, and extracts each upload
synchronously. Docker Compose instead enables a Redis-backed RQ queue and
worker; the upload response then reports `processing`, and the website polls
until the worker finishes. An accepted file can still fail extraction: check
its processing status and non-sensitive error field. Processing errors are
logged on the server for diagnosis.

## Architecture

### Current implementation

```text
User / Swagger UI
        |
        | React workspace or Swagger; HTTPS in deployment
        v
FastAPI application
  |-- JWT authentication and role checks
  |-- User APIs
  |-- Document APIs
        |
        +--> React workspace via same-origin /api proxy in development
        |
        +--> Validate PDF/DOCX/TXT/CSV/XLSX, structure, encoding, and 10 MB limit
        |
        +--> Store original file under backend/uploads/
        |
        +--> Local sync mode: extract in the API
        |
        `--> RQ mode: Redis queue -> background worker
               `-- Extract PDF/DOCX/TXT/CSV/XLSX; OCR image-only PDF pages
        |
        +--> Normalize extracted text
        |
        +--> Create overlapping chunks with page offsets
        |
        +--> PostgreSQL: metadata, extracted text, chunks, status
```

### AI-enabled architecture

```text
React client
    |
    v
FastAPI API ---- JWT / RBAC ---- PostgreSQL
    |                              |  users, documents, chunks, chats,
    |                              |  summaries, audit, notifications
    v                              |
Document upload and processing     |
    |                              |
    v                              |
Clean text -> chunks -> OpenAI embeddings -> ChromaDB
    |                                      |
    +-- search                             v
                              scoped retrieval -> LangChain prompt -> OpenAI LLM
                                                        |
                                                        v
                                            answer with source references
Original files: local upload directory or optional S3 bucket
```

PostgreSQL is the source of truth for identity, document metadata and text,
chunks, chat history, summaries, audits, notifications, and revoked tokens.
ChromaDB stores derived vectors and can be rebuilt from PostgreSQL chunks; it
does not replace PostgreSQL. OpenAI API access is an optional external service
and sends the selected text chunks and questions to the configured endpoint.
Review the provider's data-retention terms and your organization's data
handling requirements before enabling it.

## Document processing flow

1. The client sends a multipart upload with a Bearer access token.
2. The API checks that a filename is present and accepts only `.pdf`, `.docx`,
   `.txt`, `.csv`, and `.xlsx`. The file is streamed to a generated
   server-side filename, with a 10 MB maximum. The client filename is never
   used as a storage path.
3. The server validates the saved file's structure or text encoding.
4. A PostgreSQL document row is created with `processing_status=processing`.
5. Text extraction runs by file type. PDFs use embedded text when present and
   OCR for image-only pages. DOCX extracts paragraphs and tables. TXT and CSV
   are read as UTF-8 (with an optional UTF-8 BOM). XLSX reads cell values and
   cached formula results in read-only mode; it does not calculate formulas.
6. Extracted text is normalized and saved in `documents.extracted_text`.
7. Cleaned text is split into at-most-1,000-character chunks with 150 characters
   of overlap. PDF pages are chunked independently and keep their 1-based page
   number and page-relative character offsets. DOCX and TXT chunks have no page
   number because those formats do not provide reliable page boundaries; their
   offsets refer to the cleaned extracted text.
8. Chunks and the document's `completed` status are committed together.
   Extraction and chunking failures receive safe public messages; details are
   logged.
9. When AI is enabled with a valid provider key, chunks are embedded and
   indexed. Indexing failure is recorded separately from successful text
   extraction. Re-indexing is available through the document index endpoint.
10. Search reads PostgreSQL; chat and summaries retrieve only documents the
    caller is authorized to access and can further restrict retrieval to
    selected documents.
11. The uploader or an administrator can read the stored text. Listing an
    employee's documents only returns that employee's files.

Local development defaults to synchronous processing and does not require
Redis. Set `PROCESSING_MODE=rq` when a Redis service and RQ worker are running;
the provided Docker Compose stack configures both and the frontend polls
processing status. SMTP status email is optional and disabled by default.

## Technology choices

| Technology | Purpose | Why it is used |
| --- | --- | --- |
| Python | Backend language | Mature document and AI ecosystem |
| FastAPI | HTTP API and OpenAPI docs | Typed request handling and interactive Swagger UI |
| SQLAlchemy | ORM and database access | Maps Python models to relational records |
| PostgreSQL | Relational system of record | Stores users, document metadata, extracted text, chunks, and status |
| Alembic | Schema migrations | Applies versioned database changes safely |
| PyMuPDF | PDF parsing and rendering | Reads embedded text and renders scanned pages for OCR |
| python-docx | DOCX extraction | Reads Word paragraphs and tables |
| Pillow + pytesseract | Image/OCR processing | Prepares image content and calls the Tesseract OCR engine |
| React + TypeScript + Vite | User interface | Responsive authenticated workspace for document management |
| OpenAI embeddings and chat models | Embedding and generation provider | Configurable semantic vectors and language-model answers; disabled by default |
| ChromaDB | Vector storage | Similarity search over chunk vectors, separate from the relational source of truth |
| LangChain | Retrieval and prompt composition | Reusable embedding, retriever, and grounded generation components |
| Redis + RQ (optional) | Background document processing and rate-limit state | Compose runs a worker; local sync mode does not require Redis |
| Docker/Kubernetes/Terraform | Deployment configuration | Repeatable local/container and example cluster/cloud infrastructure |

Tesseract is a separate system executable, not installed by the Python package.
Install it on the machine that runs the backend. If it is not on `PATH`, set
`TESSERACT_CMD` to its executable path. OCR is needed only for scanned/image
content; text-based PDFs and DOCX/TXT extraction do not call it.

## Running locally

Use Python and PostgreSQL versions compatible with
[`backend/requirements.txt`](backend/requirements.txt). For AI/vector
capabilities, configure a compatible Chroma service and an OpenAI API key;
neither is required for basic document processing.

For the beginner-friendly Windows walkthrough, including PostgreSQL setup,
first administrator creation, AI configuration, and troubleshooting, see
[First run on Windows](docs/first-run-windows.md).

1. Create a PostgreSQL database and a private `backend/.env` file. Configure
   `DATABASE_HOST`,
   `DATABASE_PORT`, `DATABASE_NAME`, `DATABASE_USER`, `DATABASE_PASSWORD`,
   `SECRET_KEY`, `ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES`, `APP_NAME`,
   `APP_VERSION`, and `DEBUG`. Set `AI_ENABLED=true` and `OPENAI_API_KEY` only
   when enabling OpenAI integration. For non-local deployments, configure
   `CORS_ORIGINS`, `ALLOWED_HOSTS`, and shared rate-limit storage. Do not commit
   credentials.
2. From the `backend` directory, create/activate a virtual environment and
   install dependencies:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

3. Apply database migrations and start the API:

   ```powershell
   alembic upgrade head
   python -m uvicorn app.main:app --reload
   ```

4. Local `PROCESSING_MODE` defaults to `sync`; Redis and the worker are not
   needed. Open `http://127.0.0.1:8000/docs`, register or authenticate, then
   use the returned Bearer token to call protected document endpoints.

The application settings load `.env` relative to the process working
directory; run Alembic and Uvicorn from `backend`. To start the configured
container stack, install Docker Desktop, copy `.env.example` to `.env`, replace
example secrets, and run `docker compose up --build`. Compose uses Redis/RQ for
processing and exposes the frontend at `http://localhost:8080`; its PostgreSQL
container publishes port `5433` by default to avoid conflicting with a local
PostgreSQL server on `5432`. See the [Windows first-run guide](docs/first-run-windows.md)
for step-by-step instructions. Review the Compose file before using it:
published service ports and example credentials are not production defaults.

To run the React workspace, keep the API running and use a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open the Vite URL (normally `http://localhost:5173`). In development, Vite
proxies `/api` requests to `http://127.0.0.1:8000`. For deployment, configure
the frontend host to proxy `/api` to FastAPI or set `VITE_API_BASE_URL` to the
API URL and configure the API's allowed CORS origins accordingly. The access
token is held in browser `sessionStorage` and cleared on sign-out. The workspace
uses `/`, `/documents`, `/settings`, `/login`, and `/register` browser routes;
production web hosting must send these paths back to the React app entry point.
Document-processing updates and server notifications are loaded from
authenticated API endpoints. The browser does not persist authentication
tokens beyond its session storage.

Run frontend tests, Playwright browser tests, and the production build from
`frontend` with `npm test`, `npx playwright install chromium`,
`npm run test:e2e`, and `npm run build`.

Run the live PostgreSQL workflow tests from `backend` after configuring the
database and OCR engine:

```powershell
$env:RUN_POSTGRES_INTEGRATION_TESTS = "1"
python -m unittest tests.test_document_workflow_integration -v
Remove-Item Env:\RUN_POSTGRES_INTEGRATION_TESTS
```

These tests use an outer database transaction and a temporary upload directory
so generated test rows/files are rolled back or removed. Scanned-PDF OCR is
skipped only if Tesseract cannot be located.

### Main API routes

| Method | Route | Purpose |
| --- | --- | --- |
| `GET` | `/` | API welcome/availability response |
| `GET` | `/health/live`, `/health/ready`, `/health/features` | Process, database, and optional AI status |
| `POST` | `/auth/register` | Register a user |
| `POST` | `/auth/login`, `/auth/logout` | Authenticate, issue, and revoke a JWT |
| `POST` | `/documents/upload` | Validate, extract, clean, and store a document |
| `GET` | `/documents/`, `/documents/search` | List or filter/search accessible documents |
| `POST` | `/documents/{document_id}/index` | Index the document's chunks when AI is enabled |
| `GET` | `/documents/{document_id}/text` | Read completed extracted text |
| `GET` | `/documents/{document_id}/download` | Download the original document |
| `DELETE` | `/documents/{document_id}` | Delete an owned document or any document as admin |
| `GET`, `POST`, `DELETE` | `/chat/conversations*`, `/chat/message` | Retrieve history, ask grounded questions, and remove a conversation |
| `POST` | `/documents/{document_id}/summary` | Create/retrieve a short or detailed summary |
| `GET` | `/analytics/overview` | Retrieve role-scoped activity and usage aggregates |
| `GET` | `/audit-logs/`, `/notifications/` | Read authorized audit records and notifications |
| `PATCH`, `POST` | `/notifications/{id}/read`, `/notifications/read-all` | Update notification read state |

Swagger at `/docs` is the authoritative API schema if route details change.

## Database model

The relational entities include users, documents, ordered document chunks,
chat conversations/messages, cached summaries, audit logs, notifications, and
revoked JWT identifiers. Each document belongs to its uploader and stores:

- Generated stored filename, original filename, extension, size, and path.
- `extracted_text`: cleaned text used by search and AI features.
- `processing_status`: `pending`, `processing`, `completed`, or `failed`.
- `processing_error`: safe diagnostic message for unsuccessful processing.
- `created_at` and `processed_at` timestamps.
- Ordered `document_chunks` rows with a document foreign key, page number when
  available, source-text character offsets, section metadata, and embedding
  status maintained on the document.

Apply the current schema with `alembic upgrade head`. The Alembic history
includes migrations for chunk persistence, document constraints/indexes, and
AI/search/audit/notification data. Documents processed before chunking was
introduced are not automatically reprocessed or indexed; use the supported
document index endpoint or a reviewed backfill procedure.

The schema constrains user roles, supported document types, processing
statuses, and positive upload sizes. Named indexes support owner/date lists and
document full-text search. See [database backup and restore
procedures](docs/database-operations.md) before operating on important data.

The [contribution guide](CONTRIBUTING.md) documents the branch/PR workflow and
local validation commands. GitHub Actions runs backend unit and PostgreSQL/OCR
integration tests, migration checks, dependency audits, frontend unit and
browser tests, and a production build for pull requests to `main`. Repository maintainers still
need to enable the documented `main` branch protection rules in GitHub
settings.

## Project roadmap and completion status

These are the original 30 project phases, not Document Processing subtasks.
“Implemented” describes code/configuration in the repository; it does not
mean every production integration has been deployed. Unit and frontend tests
passed in the current validation; live PostgreSQL workflow tests, provider
calls, and infrastructure deployment require separate configuration.

| Phase | Scope | Status |
| --- | --- | --- |
| 1-3 | Requirements, system design, architecture | Prepared as project documentation |
| 4 | Development environment | Completed |
| 5 | Git and GitHub | Branch/PR guidance, ignore rules, and CI configuration present; repository branch protection is a maintainer action |
| 6 | Database design | Entities, constraints, indexes, migrations, and backup/restore procedure present; live restore drills remain operational work |
| 7-8 | FastAPI and authentication | Implemented; see backend auth tests |
| 9 | RBAC | Owner/admin boundaries and invalid, expired, inactive-user cases implemented and tested |
| 10-11 | React frontend and dashboard | Authentication, responsive workspace, navigation, documents, settings, search, chat, analytics, and notifications implemented; frontend unit tests/build pass; Playwright browser test is included |
| 12-14 | Upload, OCR, document processing | Implemented; PDF/DOCX/TXT/CSV/XLSX, OCR, cleaning, persistence, statuses, and workflow tests are present |
| 15 | Text chunking | Configurable chunks, overlap, section/table/page metadata, and tests implemented |
| 16-17 | Embeddings and ChromaDB | Optional OpenAI embeddings, persistent/remote Chroma configuration, indexing, deletion, and scoped retrieval implemented |
| 18-20 | RAG, LangChain, chatbot | Grounded retrieval, source references, conversation history, access checks, and insufficient-context handling implemented; live OpenAI verification requires a key |
| 21 | AI summary | Short/detailed summaries and persisted cache/source metadata implemented; live provider verification requires a key |
| 22 | Search and filters | PostgreSQL full-text search, metadata filters, ordering, and pagination implemented |
| 23 | Analytics | Role-scoped document, processing, OCR, embedding, storage, and chat aggregates implemented |
| 24 | Audit logs | Login/logout and supported activity audit records/API implemented; review event coverage and retention for each deployment |
| 25 | Notifications | In-app persistence, list, unread/read actions, and frontend display implemented; optional SMTP status email is configurable but requires a provider |
| 26 | Security | Core upload/auth/authorization/rate-limit/host/CORS/header/secret-configuration controls implemented; dependency audit found a ChromaDB issue with no fixed release yet, so it is isolated and must not be externally exposed; independent security testing and production secret rotation still required |
| 27 | Docker | Backend/frontend Dockerfiles and Compose stack implemented; container runtime validation required |
| 28 | Kubernetes | Example manifests for application, dependencies, health checks, and scaling present; cluster deployment and environment-specific review remain |
| 29 | AWS | Terraform and deployment guidance are configuration only; no AWS resources were created or deployed |
| 30 | Testing and documentation | Backend unit tests, frontend tests/build, and a Playwright browser workflow are included; PostgreSQL workflow tests are opt-in; setup, architecture, backup, and deployment docs are present; production load/security testing remains |

## Important limitations and production checklist

- Local document extraction is synchronous; Docker Compose uses Redis/RQ with
  retries and a worker. Higher-volume production still needs queue capacity,
  monitoring, and operational tuning.
- Chunk limits are character-based, not tokenizer-based. Revisit sizing and
  backfill old documents when changing embedding models.
- AI is disabled by default. Enabling it sends selected document chunks and user
  questions to the configured OpenAI-compatible provider. Confirm approval,
  privacy terms, region, retention, access, and cost controls first.
- Existing extracted documents may require explicit vector re-indexing.
  PostgreSQL remains the source of truth if Chroma data must be rebuilt.
- OCR quality depends on scan quality and installed Tesseract language packs.
  Spreadsheet extraction supports CSV and XLSX cell values; formula results
  must already be cached in the workbook.
- SMTP email is disabled by default. Configure a trusted SMTP provider and
  store its credentials only in the private environment file when enabling it.
- Redis should be used for shared rate-limit state across multiple API workers;
  the in-memory default is process-local.
- The latest ChromaDB release available to this audit (`1.5.9`) is affected by
  [CVE-2026-45829](https://nvd.nist.gov/vuln/detail/CVE-2026-45829),
  [CVE-2026-45830](https://nvd.nist.gov/vuln/detail/CVE-2026-45830),
  [CVE-2026-45831](https://nvd.nist.gov/vuln/detail/CVE-2026-45831), and
  [CVE-2026-45833](https://nvd.nist.gov/vuln/detail/CVE-2026-45833). Compose
  keeps it off published ports and on a data-only network; Kubernetes includes
  an API-only ingress NetworkPolicy. Do not expose ChromaDB outside a trusted,
  isolated network. Re-run the dependency audit and upgrade to a fixed release
  before production. CI explicitly exempts only these four ChromaDB advisories;
  it continues to fail the dependency audit for other known vulnerabilities.
- Passwords use bcrypt and are limited to 72 UTF-8 bytes to prevent silent
  truncation. Plan migration to Argon2id with legacy-hash verification before
  changing the password policy.
- S3, AWS, Kubernetes, and Docker configurations have not been treated as
  deployed until validated against the target account/cluster. Terraform
  should be reviewed for cost, IAM, networking, data residency, and lifecycle
  requirements before apply.
- Enable GitHub branch protection in repository settings, rotate deployment
  secrets, set retention/backup targets, test disaster recovery, and perform
  independent security, accessibility, end-to-end, and load testing before
  production.
- The upload endpoint currently accepts a 10 MB maximum. Raise it only after
  reviewing proxy/API limits, processing capacity, malware scanning, storage
  policy, and denial-of-service protections.
