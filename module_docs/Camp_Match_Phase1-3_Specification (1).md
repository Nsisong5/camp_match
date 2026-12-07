# CAMP MATCH — PHASE 1–3 IMPLEMENTATION SPECIFICATION
**Prepared by: Claude (Technical Specification Engineer)**
**For: Gemini CLI (Implementation Agent) and Nsisong (Human Developer / Chief Engineer channel)**
**Covers:** Repository & Project Foundation (Phase 1), Shared Kernel (Phase 2), Database Strategy (Phase 3)

---

## HOW TO READ THIS DOCUMENT

Everything below is one continuous plain-text specification. Copy sections to Gemini CLI **one chunk at a time**, in order. Do not paste multiple chunks into a single Gemini session turn.

Two labels appear throughout:

- **[FOR YOU — GEMINI CLI]** — paste this content directly to Gemini. Every instruction inside is written in second person ("you") because it is addressed to Gemini, not described about it.
- **[FOR NSISONG]** — this content is for you to read, decide on, or act on yourself. Do not paste these sections to Gemini.

---

## SECTION A — ACKNOWLEDGMENT & DECISIONS [FOR NSISONG]

Confirming understanding of the handoff before specifying anything: the modular monolith direction, hexagonal/ports-and-adapters layering, the domain/application/infrastructure dependency rule, per-module persistence ownership, the document-driven AI development model (AI_instructions vs AI_state vs module docs vs architecture docs), Gemini's startup/session-handoff protocol, chunked delivery, the four testing layers plus architecture tests, the module documentation checklist, my responsibility for frontend-facing API docs, and the authority rule that I implement your architecture rather than redesign it. No contradictions were found in the handoff. There is nothing here that blocks starting Phase 1.

A number of items were left open by design ("choose a currently appropriate version," "document the decision," "if Docker is introduced at this stage") — those are exactly the decisions the handoff delegates to the spec layer. I made them below as ADRs. None are irreversible; all are one file away from being changed if you or the Chief Engineer disagree. Three are worth your explicit attention:

1. **AI_instructions/ is committed to the public repo; AI_state/ is not.** The handoff only says "AI state" must stay local/private (Part 37.12). I read AI_instructions/ as closer to CONTRIBUTING.md — safe and useful to share — while AI_state/ contains rolling progress/decision detail you may not want public. If you want both private, say so before Chunk 1.9 (.gitignore).
2. **No Docker — PostgreSQL runs natively via Termux's own `postgresql` package.** Docker needs kernel namespace/cgroup support that standard, non-rooted Termux doesn't have; the workarounds (a QEMU VM, or a rooted device with a custom kernel) are heavy enough that they'd work against the "boring, reproducible foundation" goal of this phase. The app itself already ran natively via Poetry regardless. Redis is not introduced yet either way — nothing in Phases 1–3 needs it — and would face the same Termux constraint if a later module wants it as a container; that's a decision for whichever module needs it.
3. **Identifiers are plain UUID4, not UUID7/ULID.** Sortable IDs are a nice-to-have, not an MVP requirement, and add a dependency. Easy to revisit in one file (`shared_kernel/domain/identifiers.py`) if query performance or natural ordering becomes a real problem later.

If you're fine with these, hand Section C to Gemini CLI to open the first session, then proceed chunk by chunk.

---

## SECTION B — ARCHITECTURAL DECISION LOG (ADR-001 … ADR-013) [FOR NSISONG, also written into AI_state/DECISIONS.md by Gemini in Chunk 1.10]

| ADR | Decision | Why |
|---|---|---|
| 001 | Python 3.12 | Full async SQLAlchemy 2.x, Pydantic v2, and modern typing support; stable, broadly packaged. |
| 002 | Poetry for dependency management | Deterministic lockfile, dev/prod dependency groups, one well-documented command surface — low ambiguity for an AI coding agent. |
| 003 | FastAPI DI via `Depends()` only, no separate IoC container | The handoff requires FastAPI's DI to live at the composition boundary, not become the app's internal mechanism. Explicit provider functions per module keep that boundary visible without adding a framework. |
| 004 | SQLAlchemy 2.0 (async) + asyncpg | Matches the handoff's default; async matches FastAPI's async-first model; asyncpg is the fastest mature PostgreSQL driver. |
| 005 | Alembic for migrations | Matches the handoff's default; standard SQLAlchemy migration tool. |
| 006 | Identifiers: UUID4 wrapped in a shared `EntityId` value object | Safe to expose over HTTP, native PostgreSQL `UUID` column support, no extra dependency. Per-module typed aliases (e.g. `UserId`) can wrap it later without changing storage. |
| 007 | Errors: exception hierarchies, not Result/Either | Domain errors (`shared_kernel/domain/errors.py`) for business-rule violations; application errors (`shared_kernel/application/errors.py`) for use-case failures (not-found, conflict, validation, unauthorized, forbidden); a FastAPI exception-handler layer translates these to stable JSON. Idiomatic for Python/FastAPI and simpler for a junior coding agent than a Result monad. |
| 008 | Structured logging via `structlog` | JSON-structured logs, contextvars-based request correlation, good async support, minimal ceremony. |
| 009 | Ruff (lint + format) + mypy (type checking) | Ruff replaces flake8/isort/black in one fast tool; mypy catches contract drift across ports/adapters early. |
| 010 | `import-linter` for architecture tests | Purpose-built for enforcing forbidden imports and layered dependency direction in Python; runs both as a CLI and inside pytest. |
| 011 | PostgreSQL runs natively in Termux (`pkg install postgresql`), not in Docker | The primary dev environment is Termux on non-rooted Android, where Docker has no working native path (no kernel namespace/cgroup support). Termux ships a real Postgres build; running it directly is simpler and faster than any Docker workaround. Revisit only if development moves to a Linux/macOS/Windows machine, where docker-compose would be a reasonable swap-in. |
| 012 | AI_instructions/ tracked in git; AI_state/ gitignored | See Section A, item 1. Reversible in `.gitignore` (Chunk 1.9). |
| 013 | Test database: dedicated `camp_match_test` database on the same native Termux Postgres instance, transaction-rollback-per-test isolation | Avoids a second Postgres install while keeping tests fast and side-effect-free. |

---

## SECTION C — OPENING MESSAGE TO GEMINI CLI [FOR YOU — GEMINI CLI: paste this as the very first message of the very first session]

You are Gemini CLI. You are the implementation engineer for a backend project called **Camp Match**, built for a product organization called **SoTrick**.

**What Camp Match is:** a housing, discovery, roommate-matching and transaction platform connecting students looking for off-campus accommodation near Nigerian universities with verified property providers ("House Scouts"). You are building the MVP backend only — not the long-term vision, not microservices, not advanced recommendation/fraud/analytics engines.

**What you are building it with:** Python 3.12, FastAPI, a modular monolith structured with hexagonal/ports-and-adapters layering (domain → application → ports → adapters → infrastructure), PostgreSQL via SQLAlchemy 2.0 (async) and Alembic, Poetry for dependency management.

**Your role:** You implement. You do not redesign the architecture, invent requirements, introduce technologies that weren't specified, or make decisions that have already been made for you. Every task you receive will come as a numbered CHUNK with exact file paths, exact interfaces, exact tests, and exact acceptance criteria. If something is genuinely ambiguous or contradicts an earlier chunk, you stop and report the ambiguity instead of guessing.

**Why chunks, and why files matter more than conversation:** your sessions may be restarted at any time, and a restarted session has no memory of this conversation. So the repository itself — not this chat — is your memory. Two folders carry that memory: `AI_instructions/` (how you must behave — rules that don't change often) and `AI_state/` (what has happened and what's next — updated every session). Before doing anything in any session after this first one, you read `AI_instructions/00_START_HERE.md` first, then everything it points you to.

For this very first session, those files don't exist yet — you are about to create them, as part of Chunk 1.0 onward. Once Chunk 1.10 is done, every future session (including future restarts of you) starts by reading them, not by asking the human what to do.

You will now receive **CHUNK 1.0**. Read the Standing Instructions below once — they apply to every chunk you ever receive on this project — then wait for the chunk content.

---

## SECTION D — STANDING INSTRUCTIONS FOR EVERY CHUNK [FOR YOU — GEMINI CLI: apply these to every chunk, every session, without being reminded]

**Rules you must never break, on any chunk:**
1. Do not redesign the architecture.
2. Do not invent requirements beyond what a chunk states.
3. Do not introduce a library, framework, or tool that isn't named in a chunk or in `AI_instructions/`.
4. Do not modify a module or file outside the current chunk's "Files to create" / "Files to modify" lists.
5. Do not bypass a port to reach an implementation directly.
6. Do not import another module's internals, or reach into another module's database tables.
7. Do not place business logic inside API routers/adapters.
8. Do not import FastAPI, SQLAlchemy, or any infrastructure library inside domain code.
9. Do not delete or weaken a test to make it pass.
10. Do not weaken input validation to make a test pass.
11. Do not silently change a public interface (a port, a DTO, an API contract) that a previous chunk defined.
12. Do not mark a chunk complete unless every item in its Acceptance Criteria is actually true.
13. Do not claim a test passed without having run it and seen it pass.
14. Do not fabricate command output.
15. Do not refactor code outside the current chunk's scope.
16. Do not proceed to the next chunk unless explicitly given it.
17. Do not leave an architectural decision you made undocumented.
18. When blocked by real ambiguity — not "I'd prefer differently," but "the instructions conflict or don't specify" — stop, do not guess, and report exactly what is ambiguous.

**End of every chunk, always do this (unless the chunk says otherwise):**
1. Run the full test suite (`poetry run pytest`) and confirm the new tests from this chunk pass, and nothing else broke.
2. Run `poetry run ruff check .`, `poetry run ruff format --check .`, and `poetry run mypy src` and fix anything the chunk's own new code triggers.
3. Stage and commit your changes with a Conventional Commits message: `type(scope): subject`, e.g. `feat(phase1): add FastAPI skeleton and health endpoint`. Types: `feat`, `fix`, `chore`, `docs`, `test`, `refactor`, `build`, `ci`.
4. Update `AI_state/CURRENT_TASK.md` to point at the next chunk, `AI_state/PROGRESS.md` to check off what you finished, `AI_state/COMPLETED_WORK.md` to add a one-line entry, and `AI_state/SESSION_HANDOFF.md` with the Completion Report below. (Chunks before 1.10 obviously can't do this yet — start doing it from Chunk 1.10 onward.)
5. Produce a **Completion Report** in your reply with exactly these fields: *What was completed / Files created / Files modified / Tests written / Tests run and result / Lint & type-check result / Known issues or deviations / Exact recommended next chunk.*

Nothing else needs repeating per chunk below — each chunk only lists what's specific to it.


---

# PHASE 1 — REPOSITORY & PROJECT FOUNDATION

**[FOR NSISONG]** Objective of this phase: a running FastAPI skeleton, reachable health endpoint, working test/lint/type-check commands, and a real `AI_instructions/` + `AI_state/` workspace — with zero business logic. Twelve chunks: 1.0 through 1.11.

---

### CHUNK 1.0 — Repository Initialization
**[FOR YOU — GEMINI CLI]**

**Objective:** Create the top-level directory skeleton. No code, no dependencies yet.

**Preconditions:** You have a project directory to work in (empty or near-empty), with git available.

**Files to create:**
- `README.md` — one paragraph: project name, one-line description ("Camp Match backend — modular monolith, hexagonal architecture"), "under construction" note.
- `.gitignore` — create empty; populated in Chunk 1.9.
- Directories (with `.gitkeep` in any that would otherwise be empty): `src/camp_match/`, `tests/unit/`, `tests/integration/`, `tests/api/`, `tests/architecture/`, `migrations/`, `AI_instructions/`, `AI_state/`, `docs/modules/`, `docs/api/`.

**Implementation instructions:**
1. If no git repository exists yet, run `git init`.
2. Create the directories and files listed above.
3. Confirm `git status` shows the new structure as untracked.

**Tests you must write:** None — no code exists yet.

**Acceptance criteria:**
- `git status` shows the full directory tree above.
- No `.py` files exist yet.

**Completion report:** Follow the Standing Completion Report Protocol, but skip the AI_state update step (those files don't exist until Chunk 1.10) — just commit with `chore(phase1): initialize repository structure`.

---

### CHUNK 1.1 — Python & Dependency Configuration
**[FOR YOU — GEMINI CLI]**

**Objective:** Establish Python version and Poetry-managed dependencies.

**Preconditions:** Chunk 1.0 complete.

**Architectural context:** ADR-001 (Python 3.12) and ADR-002 (Poetry). Documented, not open for reconsideration.

**Files to create:**
- `pyproject.toml`
- `poetry.lock` (generated by `poetry lock`, not hand-written)
- `.python-version` containing `3.12`

**Implementation instructions:**
1. Confirm Python 3.12 is available (`python3.12 --version`); if not, report this as a blocker rather than substituting a different version.
2. Initialize `pyproject.toml` with:
   - `[tool.poetry]` package name `camp-match`, package `camp_match` located at `src/camp_match`.
   - `requires-python = ">=3.12,<3.13"`.
3. Add **runtime** dependencies: `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `structlog`.
4. Add **dev** dependency group (`[tool.poetry.group.dev.dependencies]`): `pytest`, `pytest-asyncio`, `pytest-cov`, `httpx`, `ruff`, `mypy`, `import-linter`.
5. Run `poetry lock` then `poetry install`.
6. Confirm `poetry run python -c "import fastapi, structlog"` succeeds.

**You must not:** add SQLAlchemy, Alembic, asyncpg, or any database library yet — that's Phase 3.

**Tests you must write:** None yet.

**Acceptance criteria:**
- `poetry install` completes with no errors.
- `poetry run python --version` reports `3.12.x`.
- `poetry.lock` is committed.

---

### CHUNK 1.2 — Project Package Structure
**[FOR YOU — GEMINI CLI]**

**Objective:** Lay out the internal `src/camp_match/` package structure that every later phase builds into. No behavior yet — just empty packages with docstrings explaining each folder's responsibility.

**Files to create:**
```
src/camp_match/__init__.py
src/camp_match/config/__init__.py
src/camp_match/shared_kernel/__init__.py
src/camp_match/shared_kernel/domain/__init__.py
src/camp_match/shared_kernel/application/__init__.py
src/camp_match/platform/__init__.py
src/camp_match/platform/logging/__init__.py
src/camp_match/platform/errors/__init__.py
src/camp_match/platform/db/__init__.py
src/camp_match/modules/__init__.py
```

**Implementation instructions:**
1. Create each file above. Each `__init__.py` must contain a one-line module docstring stating that package's single responsibility (e.g. `"""Cross-cutting technical infrastructure: logging, error translation, database session lifecycle. Contains no business logic."""` for `platform/`).
2. `modules/__init__.py` docstring must state: this package holds one subpackage per business module (Identity, Housing, Booking, …); nothing lives directly here; it is empty until the first business module is implemented after Phase 3.
3. `shared_kernel/domain/__init__.py` docstring must state: only domain-independent, infrastructure-free abstractions (IDs, errors, clock, events) belong here — see `AI_instructions/02_ARCHITECTURE_RULES.md`.

**Dependencies you may use:** none — this chunk is structural only.

**Tests you must write:** `tests/unit/test_package_structure.py` — asserts each of the above modules is importable (`importlib.import_module`) and raises no error.

**Acceptance criteria:**
- `poetry run python -c "import camp_match, camp_match.config, camp_match.shared_kernel, camp_match.shared_kernel.domain, camp_match.shared_kernel.application, camp_match.platform, camp_match.platform.logging, camp_match.platform.errors, camp_match.platform.db, camp_match.modules"` succeeds.
- The new test passes.

---

### CHUNK 1.3 — FastAPI Skeleton
**[FOR YOU — GEMINI CLI]**

**Objective:** A minimal, thin FastAPI app with one health endpoint. No business logic.

**Files to create:**
- `src/camp_match/app.py`
- `src/camp_match/main.py`

**Implementation instructions:**
1. In `app.py`, define an application factory:
```python
from fastapi import FastAPI

def create_app() -> FastAPI:
    app = FastAPI(title="Camp Match API", version="0.1.0")

    @app.get("/health", tags=["infrastructure"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
```
   (This will grow in later chunks — lifespan, middleware, exception handlers, routers — but stays a thin composition point. Never add business logic directly in `app.py`.)
2. In `main.py`:
```python
import uvicorn
from camp_match.app import create_app

app = create_app()

if __name__ == "__main__":
    uvicorn.run("camp_match.main:app", host="0.0.0.0", port=8000, reload=True)
```

**You must not:** put configuration loading, database setup, or route business logic in either file — those arrive in later chunks via composition, not by growing these files with unrelated concerns.

**Tests you must write:** `tests/api/test_health.py` — using `httpx.AsyncClient` with `ASGITransport(app=create_app())`, `GET /health` returns `200` and body `{"status": "ok"}`.

**Acceptance criteria:**
- `poetry run uvicorn camp_match.main:app --reload` starts without error.
- `GET http://localhost:8000/health` returns `200 {"status":"ok"}`.
- The new test passes.

---

### CHUNK 1.4 — Configuration
**[FOR YOU — GEMINI CLI]**

**Objective:** Centralized settings loaded from environment/`.env`, validated at startup, with zero direct `os.environ` reads anywhere else in the codebase from this point forward.

**Files to create:**
- `src/camp_match/config/settings.py`
- `.env.example`

**Implementation instructions:**
1. In `settings.py`:
```python
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Camp Match API"
    app_env: str = "local"          # local | test | staging | production
    debug: bool = False
    log_level: str = "INFO"

@lru_cache
def get_settings() -> Settings:
    return Settings()
```
2. Create `.env.example` documenting every field above with a safe example value. Real `.env` is created locally by Nsisong and must never be committed (handled in Chunk 1.9).
3. Wire `get_settings()` into `app.py` via FastAPI `Depends(get_settings)` for any route/handler that needs it — do not import `get_settings()` and call it ad hoc deep inside unrelated modules later; always inject it.

**You must not:** read `os.environ` anywhere outside `settings.py`.

**Tests you must write:** `tests/unit/config/test_settings.py` — asserts defaults load correctly with no `.env` present, and that overriding via environment variables (e.g. monkeypatching `APP_ENV=test`) changes `Settings().app_env`.

**Acceptance criteria:**
- `poetry run python -c "from camp_match.config.settings import get_settings; print(get_settings())"` prints valid settings.
- New tests pass.

---

### CHUNK 1.5 — Error Handling Foundation
**[FOR YOU — GEMINI CLI]**

**Objective:** Establish the error-translation pattern at the API boundary now, even though the actual domain/application error hierarchies arrive in Phase 2. This chunk wires the *mechanism*; Phase 2 fills in the *types*.

**Files to create:**
- `src/camp_match/platform/errors/http_error_handlers.py`

**Files to modify:**
- `src/camp_match/app.py` — register the handler.

**Implementation instructions:**
1. In `http_error_handlers.py`, define a generic fallback handler for any unhandled `Exception`:
```python
import structlog
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

logger = structlog.get_logger()

def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        logger.error("unhandled_exception", path=str(request.url), error=str(exc))
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": "An unexpected error occurred."}},
        )
```
2. Call `register_error_handlers(app)` inside `create_app()` in `app.py`, right after the app is constructed.
3. Response shape `{"error": {"code": ..., "message": ...}}` is now the **stable API error contract** for the whole project. Every future error handler (Phase 2 onward) must produce this same shape. Do not invent a different shape later.
4. Never include stack traces, exception class names, or file paths in the response body — only in the server-side log.

**Tests you must write:** `tests/api/test_error_handling.py` — add a temporary test-only route that raises a plain `Exception`, confirm it returns `500` with the exact error shape above, and confirm no traceback text appears in the response body.

**Acceptance criteria:**
- New test passes.
- `/health` still returns `200` (no regression).


---

### CHUNK 1.6 — Logging
**[FOR YOU — GEMINI CLI]**

**Objective:** Structured JSON logging with request correlation IDs, wired at startup.

**Files to create:**
- `src/camp_match/platform/logging/setup.py`
- `src/camp_match/platform/logging/middleware.py`

**Files to modify:**
- `src/camp_match/app.py` — call logging setup, register middleware.

**Implementation instructions:**
1. `setup.py`: a `configure_logging(settings: Settings) -> None` function that configures `structlog` to output JSON, with log level from `settings.log_level`.
2. `middleware.py`: an ASGI middleware (or FastAPI `@app.middleware("http")`) that generates a `request_id = str(uuid4())` per request, binds it into `structlog.contextvars` for the duration of the request, adds it as response header `X-Request-ID`, and clears the context after the response.
3. In `app.py`, call `configure_logging(get_settings())` and register the middleware inside `create_app()`.
4. Update `http_error_handlers.py`'s log call to rely on the bound `request_id` context (no code change needed if using `structlog.contextvars` correctly — verify it shows up automatically in the log line).

**You must not:** log `settings` wholesale (could contain secrets later), passwords, tokens, or full request bodies. Log only structured fields you explicitly name.

**Tests you must write:** `tests/api/test_request_id.py` — confirms every response (including `/health`) carries an `X-Request-ID` header, and two different requests get two different IDs.

**Acceptance criteria:**
- New test passes.
- Running the app and hitting `/health` prints a JSON log line containing `request_id`.

---

### CHUNK 1.7 — Testing Foundation
**[FOR YOU — GEMINI CLI]**

**Objective:** Formalize the test layers, markers, and shared fixtures so every later chunk just adds tests into an existing, working harness.

**Files to create:**
- `tests/__init__.py`, `tests/unit/__init__.py`, `tests/integration/__init__.py`, `tests/api/__init__.py`, `tests/architecture/__init__.py`
- `tests/conftest.py`

**Files to modify:**
- `pyproject.toml` — add `[tool.pytest.ini_options]`.

**Implementation instructions:**
1. In `pyproject.toml`:
```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
asyncio_mode = "auto"
markers = [
    "unit: pure logic, no I/O",
    "integration: real adapters (db, external systems)",
    "api: HTTP-level tests against the FastAPI app",
    "architecture: import/dependency boundary checks",
]
```
2. In `tests/conftest.py`, define a reusable fixture:
```python
import pytest
from httpx import ASGITransport, AsyncClient
from camp_match.app import create_app

@pytest.fixture
async def client():
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
```
3. Refactor `tests/api/test_health.py`, `tests/api/test_error_handling.py`, and `tests/api/test_request_id.py` from earlier chunks to use this shared `client` fixture instead of constructing their own client, to remove duplication.
4. Add commands to `README.md`: run all tests `poetry run pytest`; run one layer `poetry run pytest -m unit` (also `integration`, `api`, `architecture`); run a single file `poetry run pytest tests/api/test_health.py`.

**Tests you must write:** none new — this chunk is about consolidating the harness. Confirm all existing tests still pass after the refactor.

**Acceptance criteria:**
- `poetry run pytest` passes, all previously-written tests included.
- `poetry run pytest -m api` runs exactly the API-layer tests.

---

### CHUNK 1.8 — Code Quality Tooling
**[FOR YOU — GEMINI CLI]**

**Objective:** Wire Ruff and mypy with real configuration, not defaults.

**Files to modify:**
- `pyproject.toml` — add `[tool.ruff]` and `[tool.mypy]`.

**Implementation instructions:**
1. Ruff config:
```toml
[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "SIM"]

[tool.ruff.format]
quote-style = "double"
```
2. mypy config:
```toml
[tool.mypy]
python_version = "3.12"
strict = true
exclude = ["tests/"]

[[tool.mypy.overrides]]
module = "tests.*"
disallow_untyped_defs = false
```
   (`strict = true` applies to `src/camp_match` only, via the exclude pattern — tests are relaxed.)
3. Run `poetry run ruff check .`, `poetry run ruff format .`, `poetry run mypy src` and fix every finding in code written so far (Chunks 1.0–1.7).
4. Add exact commands to `README.md` under a "Code Quality" heading.

**Acceptance criteria:**
- `poetry run ruff check .` exits 0.
- `poetry run mypy src` exits 0.
- `poetry run pytest` still passes.

---

### CHUNK 1.9 — Git Configuration
**[FOR YOU — GEMINI CLI]**

**Objective:** Populate `.gitignore` per ADR-012, and document the commit convention.

**Files to modify:**
- `.gitignore`
- `README.md` — add "Contributing / Commit Convention" section.

**Implementation instructions:**
1. Populate `.gitignore` with at minimum:
```
.venv/
__pycache__/
*.pyc
.env
.mypy_cache/
.ruff_cache/
.pytest_cache/
.coverage
htmlcov/
dist/
build/
AI_state/
```
   Per ADR-012, `AI_state/` is excluded from the public repo; `AI_instructions/` and `docs/` are **not** in this list — they get committed.
2. If `AI_state/` files were accidentally committed earlier (they shouldn't have been, since Chunk 1.10 hasn't run yet), that's fine — this chunk runs before AI_state exists.
3. Document the Conventional Commits convention in `README.md` (types: feat, fix, chore, docs, test, refactor, build, ci) — this simply documents the Standing Instruction already in force since Chunk 1.0.

**Acceptance criteria:**
- `git status` after creating a dummy file under `AI_state/` shows it as ignored.
- `.env` (if present locally) does not appear in `git status`.

---

### CHUNK 1.10 — AI Workspace
**[FOR YOU — GEMINI CLI]**

**Objective:** Create the real, populated `AI_instructions/` and `AI_state/` files. This is the most important chunk in Phase 1 — from here on, you read these files at the start of every session instead of relying on chat history.

**Files to create (AI_instructions — commit these):**
- `AI_instructions/00_START_HERE.md`
- `AI_instructions/01_PROJECT_CONSTITUTION.md`
- `AI_instructions/02_ARCHITECTURE_RULES.md`
- `AI_instructions/03_MODULE_RULES.md`
- `AI_instructions/04_CODING_RULES.md`
- `AI_instructions/05_TESTING_RULES.md`
- `AI_instructions/06_SECURITY_RULES.md`
- `AI_instructions/07_DATABASE_RULES.md`
- `AI_instructions/08_API_RULES.md`
- `AI_instructions/09_DOCUMENTATION_RULES.md`
- `AI_instructions/10_SESSION_PROTOCOL.md`
- `AI_instructions/11_DEFINITION_OF_DONE.md`

**Files to create (AI_state — gitignored, still create them on disk):**
- `AI_state/CURRENT_STATE.md`, `CURRENT_TASK.md`, `PROGRESS.md`, `COMPLETED_WORK.md`, `IN_PROGRESS.md`, `KNOWN_ISSUES.md`, `ARCHITECTURE_STATE.md`, `DATABASE_STATE.md`, `API_STATE.md`, `TEST_STATE.md`, `DECISIONS.md`, `SESSION_HANDOFF.md`

**Implementation instructions — write exactly this content into each file (you may reformat lightly, but do not omit substance):**

`00_START_HERE.md`:
```
# Start Here

You are Gemini CLI, implementing the Camp Match backend. Before touching any code this session:
1. Read every file in this AI_instructions/ folder (01 through 11), in order.
2. Read AI_state/CURRENT_STATE.md, then CURRENT_TASK.md, then PROGRESS.md.
3. Read the module documentation (docs/modules/) relevant to what you're about to touch, if any.
4. Only then begin the task named in CURRENT_TASK.md.
Do not begin coding just because a human says "continue" — confirm what CURRENT_TASK.md actually authorizes first.
```

`01_PROJECT_CONSTITUTION.md`: restate Part 3–5 of the Chief Engineer handoff concisely — product description, the 13 MVP modules list, and the sentence "advanced functionality is not built merely because it exists in the long-term vision."

`02_ARCHITECTURE_RULES.md`: restate Parts 6–17 concisely — modular monolith (not microservices, but microservice-ready boundaries), the layer list (domain/application/ports/adapters/infrastructure), the dependency rule (dependencies point inward), and the BAD/GOOD import examples from Part 7 and Part 11.

`03_MODULE_RULES.md`: the module folder template —
```
src/camp_match/modules/<module_name>/
├── domain/            (entities, value_objects, errors, events — no framework imports)
├── application/
│   ├── ports/          (inbound.py, outbound.py — interfaces only)
│   └── use_cases/
├── adapters/
│   ├── api/            (router.py, schemas.py, dependencies.py)
│   ├── persistence/    (models.py, repository.py)
│   └── external/        (if the module needs one, e.g. payment/email adapters)
```
Tests live centrally, mirroring this: `tests/unit/<module_name>/`, `tests/integration/<module_name>/`, `tests/api/<module_name>/`. Module docs live at `docs/modules/<module_name>.md`.

`04_CODING_RULES.md`: the 18 "rules you must never break" from Section D of this specification, verbatim, plus the exact Ruff/mypy commands from Chunk 1.8.

`05_TESTING_RULES.md`: the four test layers and their markers (`unit`, `integration`, `api`, `architecture`) with one sentence each on what belongs in each, plus the exact pytest commands from Chunk 1.7.

`06_SECURITY_RULES.md`: restate Part 18's list, plus: never log passwords, tokens, payment credentials, or full identity documents (established in Chunk 1.6); all authentication/authorization mechanisms are defined when the Identity & Security modules are built, not before.

`07_DATABASE_RULES.md`: one module owns one set of tables; no module queries another module's tables directly; naming conventions (to be filled precisely in Phase 3 Chunk 3.1); migrations only via Alembic, never manual schema edits; audit timestamps (`created_at`/`updated_at`) may use DB server defaults, but business-meaningful timestamps that affect domain logic must come from the injected Clock port, not `datetime.now()`.

`08_API_RULES.md`: routers are thin — no business logic, only request parsing → calling an inbound port → serializing the response; all business endpoints live under `/api/v1/...`; infrastructure endpoints (like `/health`) stay unversioned; error response shape is always `{"error": {"code": ..., "message": ...}}`.

`09_DOCUMENTATION_RULES.md`: restate the Part 26 module-documentation checklist (purpose, responsibilities, non-responsibilities, domain model, use cases, ports, adapters, persistence, API endpoints, events, dependencies, security, configuration, testing, known limitations, extension points, future extraction considerations); note that frontend-facing API documentation is produced by Claude, not by you, after each module — you do not need to write it, but you must make sure your API endpoints match what was specified so that documentation stays accurate.

`10_SESSION_PROTOCOL.md`: the startup checklist from `00_START_HERE.md` repeated in full, plus the end-of-session checklist from Section D of this specification (run tests, run lint/type-check, commit, update AI_state files, produce the Completion Report).

`11_DEFINITION_OF_DONE.md`: restate Part 35's checklist verbatim as a literal checklist (domain done, use cases done, ports defined, adapters implemented, persistence implemented where required, API implemented where required, security implemented, unit/integration/API/architecture tests passing, manual testing performed where applicable, module docs exist, frontend API docs produced, AI_state updated, no unauthorized architectural changes).

**AI_state initial content** (short templates — these are meant to be rewritten constantly):
- `CURRENT_STATE.md`: "Phase 1 in progress. FastAPI skeleton, config, logging, error handling, testing and tooling foundations exist. No database, no business modules yet."
- `CURRENT_TASK.md`: "CHUNK 1.11 — Phase 1 verification."
- `PROGRESS.md`: a markdown checklist of every chunk in Phases 1–3 (copy the chunk titles from this specification), all boxes checked through 1.10, rest unchecked.
- `COMPLETED_WORK.md`: one line per completed chunk so far (1.0 through 1.10).
- `IN_PROGRESS.md`: "Chunk 1.11."
- `KNOWN_ISSUES.md`: "None currently." (template header for future entries: issue, discovered in chunk, severity, status)
- `ARCHITECTURE_STATE.md`: "As-built so far: FastAPI app factory (app.py), thin entrypoint (main.py), pydantic-settings config, structlog logging with request-id middleware, generic 500 error handler. No modules, no shared_kernel content, no database yet."
- `DATABASE_STATE.md`: "No database integrated yet. Arrives in Phase 3."
- `API_STATE.md`: "Endpoints: GET /health → 200 {\"status\":\"ok\"}. No versioned /api/v1 endpoints yet."
- `TEST_STATE.md`: "All Phase 1 tests passing as of Chunk 1.10. Layers in use: unit, api. No integration or architecture tests yet (arrive Phase 2/3)."
- `DECISIONS.md`: copy the full ADR table from Section B of this specification.
- `SESSION_HANDOFF.md`: "No sessions completed under this protocol yet — this file starts being used from the end of Chunk 1.10 onward. Next: Chunk 1.11, Phase 1 verification."

**Acceptance criteria:**
- All 12 `AI_instructions/` files and 12 `AI_state/` files exist with real, non-placeholder content.
- `AI_instructions/` files are tracked by git; `AI_state/` files are not (`git status` confirms).

---

### CHUNK 1.11 — Phase 1 Verification
**[FOR YOU — GEMINI CLI]**

**Objective:** Confirm Phase 1's Definition of Done, end to end, in one pass.

**Implementation instructions:**
1. From a clean clone (or `rm -rf .venv && poetry install`), confirm the environment builds from scratch.
2. Run `poetry run uvicorn camp_match.main:app` and confirm `/health` responds.
3. Run `poetry run pytest`, `poetry run ruff check .`, `poetry run mypy src` — all must pass cleanly.
4. Update all `AI_state/` files to reflect Phase 1 complete, and set `CURRENT_TASK.md` to `CHUNK 2.0 — Shared kernel preparation`.
5. Produce the Completion Report, and additionally list every file created in Phase 1 as a flat list (for Nsisong's own review).

**Acceptance criteria:** matches Phase 1 Acceptance Criteria below — do not report this chunk complete until every item there is true.

---

## PHASE 1 — ACCEPTANCE CRITERIA (overall) [FOR NSISONG]
- Fresh environment initializes via `poetry install`.
- `poetry run uvicorn camp_match.main:app` starts; `GET /health` → `200 {"status":"ok"}`.
- `poetry run pytest`, `poetry run ruff check .`, `poetry run mypy src` all pass.
- Settings load from `.env`/environment, not hardcoded.
- Repository structure matches Chunk 1.2/1.3 layout.
- `AI_instructions/` and `AI_state/` both exist and are populated; `AI_state/` is gitignored.
- No business module exists yet.

## PHASE 1 — MANUAL VERIFICATION PROCEDURE [FOR NSISONG]
**Preconditions:** Gemini has reported Chunk 1.11 complete.
1. `git pull` (or open the workspace), `poetry install`.
2. Copy `.env.example` to `.env`; leave defaults as-is.
3. Run `poetry run uvicorn camp_match.main:app --reload`.
4. In a browser or via `curl -i http://localhost:8000/health` — expect `HTTP/1.1 200 OK`, JSON body `{"status":"ok"}`, and a response header `X-Request-ID` present and different on each request.
5. `curl -i http://localhost:8000/does-not-exist` — expect a `404` (FastAPI default; not the custom 500 handler — that's expected and correct at this stage).
6. Open `AI_instructions/00_START_HERE.md` and skim all 12 files — confirm they read as real guidance, not placeholders.
7. Confirm `AI_state/` is present on disk but absent from `git status` / not shown in `git ls-files`.
8. **Failure interpretation:** if `/health` doesn't respond, stop before Phase 2 — something in the FastAPI skeleton or settings is broken and must be fixed first. If `AI_state/` shows up in `git ls-files`, the `.gitignore` in Chunk 1.9 is wrong — fix before continuing, since every later chunk assumes this boundary holds.


---

# PHASE 2 — SHARED KERNEL & CROSS-CUTTING FOUNDATION

**[FOR NSISONG]** This phase adds only what's genuinely shared and stable: IDs, error hierarchies, a Clock port, a minimal in-process event bus, and a pagination contract. Nothing here is a "utils dump" — every file below has a named owner and a justification, per the handoff's own rule against shared-kernel sprawl.

---

### CHUNK 2.0 — Shared Kernel Preparation
**[FOR YOU — GEMINI CLI]**

**Objective:** No code yet — confirm scope before writing anything, since shared kernel mistakes are expensive to unwind later.

**Implementation instructions:**
1. Re-read `AI_instructions/02_ARCHITECTURE_RULES.md`.
2. Confirm `src/camp_match/shared_kernel/domain/` and `src/camp_match/shared_kernel/application/` exist (created empty in Chunk 1.2).
3. Do not create anything beyond what Chunks 2.1–2.5 explicitly authorize, even if it seems convenient.

**Acceptance criteria:** No new files. This is a checkpoint, not an implementation step — report back and wait for Chunk 2.1.

---

### CHUNK 2.1 — IDs
**[FOR YOU — GEMINI CLI]**

**Objective:** One identifier value object, used everywhere an entity needs an ID.

**Architectural context:** ADR-006 — plain UUID4, wrapped so it's a real value object (equality, hashing, string conversion) rather than a bare `uuid.UUID` scattered through the codebase.

**Files to create:**
- `src/camp_match/shared_kernel/domain/identifiers.py`

**Implementation instructions:**
```python
from __future__ import annotations
from dataclasses import dataclass
from uuid import UUID, uuid4

@dataclass(frozen=True, slots=True)
class EntityId:
    value: UUID

    @classmethod
    def new(cls) -> "EntityId":
        return cls(uuid4())

    @classmethod
    def from_string(cls, raw: str) -> "EntityId":
        return cls(UUID(raw))

    def __str__(self) -> str:
        return str(self.value)
```
Individual modules (once built) may alias this for readability, e.g. `UserId = EntityId`, or wrap it in a thin subtype — that decision belongs to whichever module needs it, not to the shared kernel.

**Dependencies you may use:** Python stdlib `uuid`, `dataclasses`. Nothing else.

**You must not:** add a database-facing `TypeDecorator` here — that belongs in `platform/db/` and arrives in Phase 3, since the shared kernel domain layer must not know SQLAlchemy exists.

**Tests you must write:** `tests/unit/shared_kernel/test_identifiers.py` — `EntityId.new()` produces unique values; two `EntityId`s wrapping the same UUID are equal and hash equal; `from_string` round-trips with `str()`; an invalid string raises `ValueError`.

**Acceptance criteria:** new tests pass; `mypy src/camp_match/shared_kernel/domain/identifiers.py` is clean.

---

### CHUNK 2.2 — Errors
**[FOR YOU — GEMINI CLI]**

**Objective:** The two-tier error hierarchy from ADR-007 — domain errors (business rule violations) and application errors (use-case failures that map to specific HTTP statuses).

**Files to create:**
- `src/camp_match/shared_kernel/domain/errors.py`
- `src/camp_match/shared_kernel/application/errors.py`

**Implementation instructions:**

`domain/errors.py` — pure business-rule violations, no HTTP concept anywhere near this file:
```python
class DomainError(Exception):
    """Base class for violations of a business rule. Framework-agnostic."""

class InvariantViolationError(DomainError):
    """Raised when an entity or aggregate would be left in an invalid state."""
```

`application/errors.py` — use-case-level failures, each maps to exactly one HTTP status (the mapping itself lives in Phase 3+/per-module error handlers, not here):
```python
class ApplicationError(Exception):
    """Base class for use-case-level failures."""

class NotFoundError(ApplicationError):
    """The requested resource does not exist."""

class ValidationError(ApplicationError):
    """Input failed validation beyond what the DTO layer already checked."""

class ConflictError(ApplicationError):
    """The requested operation conflicts with current state (e.g. duplicate, already booked)."""

class UnauthorizedError(ApplicationError):
    """The caller is not authenticated."""

class ForbiddenError(ApplicationError):
    """The caller is authenticated but not permitted to perform this action."""
```

**Business rules:** `DomainError` subclasses are raised from `shared_kernel/domain` and per-module `domain/` code only. `ApplicationError` subclasses are raised from `application/use_cases/` code only. Adapters (including API routers) never raise either directly — they let them propagate and get translated by the error-handler layer (extended in Chunk 2.6/Phase 3 and per-module later).

**You must not:** give these classes an HTTP status code attribute directly — that mapping is an adapter-layer concern (API rules, Chunk 08_API_RULES.md), not a property of the error itself. Keep the domain/application layers HTTP-agnostic.

**Tests you must write:** `tests/unit/shared_kernel/test_errors.py` — each subclass is instantiable, carries a message, and `isinstance` checks confirm the hierarchy (e.g. `NotFoundError` is an `ApplicationError` but not a `DomainError`).

**Acceptance criteria:** new tests pass; no import of `fastapi` anywhere in either new file (confirm manually — the automated check arrives in Chunk 2.6).

---

### CHUNK 2.3 — Clock
**[FOR YOU — GEMINI CLI]**

**Objective:** A Clock port so any business logic that depends on "now" is testable without real time passing.

**Files to create:**
- `src/camp_match/shared_kernel/domain/clock.py` — the port (interface) only.
- `src/camp_match/platform/clock.py` — the real implementation.

**Implementation instructions:**

`shared_kernel/domain/clock.py`:
```python
from __future__ import annotations
from datetime import datetime
from typing import Protocol

class Clock(Protocol):
    def now(self) -> datetime:
        """Return the current UTC-aware datetime."""
        ...
```

`platform/clock.py`:
```python
from datetime import datetime, timezone
from camp_match.shared_kernel.domain.clock import Clock

class SystemClock:
    def now(self) -> datetime:
        return datetime.now(timezone.utc)
```

**Business rules:** any domain/application logic that needs "now" (expirations, scheduling, session filters, etc.) must receive a `Clock` through its constructor/use-case parameters — never call `datetime.now()` directly inside domain or application code. This is what makes time-dependent business logic deterministically testable. (Simple DB audit columns like `created_at`/`updated_at` are the one exception — see `07_DATABASE_RULES.md` — those may use a database server default instead.)

**Tests you must write:** `tests/unit/shared_kernel/test_clock.py` — `SystemClock().now()` returns a timezone-aware datetime in UTC. Also add a `FixedClock` test double under `tests/support/fixed_clock.py` (not in `src/` — it's test-only) that returns a fixed, constructor-provided datetime, for use by every future test that needs to control time.

**Acceptance criteria:** new tests pass; `shared_kernel/domain/clock.py` imports nothing beyond stdlib `datetime`/`typing`.

---

### CHUNK 2.4 — Events
**[FOR YOU — GEMINI CLI]**

**Objective:** The minimal event foundation — a base event type and an in-process publish/subscribe bus. No broker, no persistence of events, no distributed delivery — that's explicitly out of scope per the handoff.

**Files to create:**
- `src/camp_match/shared_kernel/domain/events.py`
- `src/camp_match/shared_kernel/application/event_bus.py`
- `src/camp_match/platform/in_memory_event_bus.py`

**Implementation instructions:**

`shared_kernel/domain/events.py`:
```python
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime
from camp_match.shared_kernel.domain.identifiers import EntityId

@dataclass(frozen=True)
class DomainEvent:
    event_id: EntityId = field(default_factory=EntityId.new)
    occurred_at: datetime | None = None
    # Modules subclass this and add their own fields, e.g. BookingConfirmed(DomainEvent).
```

`shared_kernel/application/event_bus.py` — the port:
```python
from __future__ import annotations
from typing import Protocol
from camp_match.shared_kernel.domain.events import DomainEvent

class EventBus(Protocol):
    async def publish(self, event: DomainEvent) -> None: ...
    def subscribe(self, event_type: type[DomainEvent], handler: "EventHandler") -> None: ...

EventHandler = "object"  # refine to a Callable/Protocol alias once the first real handler exists
```
(Note to Gemini: define `EventHandler` properly as `Callable[[DomainEvent], Awaitable[None]]` rather than the placeholder string above — the placeholder is illustrative only, not literal code to copy.)

`platform/in_memory_event_bus.py` — the adapter:
```python
from __future__ import annotations
from collections import defaultdict
from typing import Awaitable, Callable
import structlog
from camp_match.shared_kernel.domain.events import DomainEvent

logger = structlog.get_logger()
EventHandler = Callable[[DomainEvent], Awaitable[None]]

class InMemoryEventBus:
    def __init__(self) -> None:
        self._handlers: dict[type, list[EventHandler]] = defaultdict(list)

    def subscribe(self, event_type: type[DomainEvent], handler: EventHandler) -> None:
        self._handlers[event_type].append(handler)

    async def publish(self, event: DomainEvent) -> None:
        logger.info("domain_event_published", event_type=type(event).__name__, event_id=str(event.event_id))
        for handler in self._handlers[type(event)]:
            await handler(event)
```

**Business rules:** modules communicate across boundaries either through direct port calls (synchronous, when one module genuinely needs a response from another) or through events (when the producing module shouldn't need to know who consumes the fact that something happened — e.g. `BookingConfirmed` triggering a notification). Do not introduce an event for something that has exactly one caller and one callee with a direct dependency already — that's what ports are for.

**You must not:** wire any real subscriber yet — there are no modules to subscribe. This chunk only proves the mechanism works.

**Tests you must write:** `tests/unit/shared_kernel/test_event_bus.py` — a test event subclass gets published, a subscribed handler receives it, an unsubscribed event type triggers no handler, multiple handlers for the same event type all fire.

**Acceptance criteria:** new tests pass.

---

### CHUNK 2.5 — Common Contracts
**[FOR YOU — GEMINI CLI]**

**Objective:** Two remaining shared, justified contracts: pagination, and the Unit of Work port (the interface only — the real database-backed implementation arrives in Phase 3 Chunk 3.4, which must satisfy this exact port).

**Files to create:**
- `src/camp_match/shared_kernel/application/pagination.py`
- `src/camp_match/shared_kernel/application/unit_of_work.py`

**Implementation instructions:**

`pagination.py`:
```python
from __future__ import annotations
from dataclasses import dataclass
from typing import Generic, TypeVar

T = TypeVar("T")

@dataclass(frozen=True)
class PageRequest:
    page: int = 1
    page_size: int = 20

    def __post_init__(self) -> None:
        if self.page < 1:
            raise ValueError("page must be >= 1")
        if not (1 <= self.page_size <= 100):
            raise ValueError("page_size must be between 1 and 100")

@dataclass(frozen=True)
class Page(Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
```

`unit_of_work.py` — port only:
```python
from __future__ import annotations
from typing import Protocol

class UnitOfWork(Protocol):
    async def __aenter__(self) -> "UnitOfWork": ...
    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None: ...
    async def commit(self) -> None: ...
    async def rollback(self) -> None: ...
```
Use cases that need a transaction boundary accept a `UnitOfWork` (or a factory that produces one) as a constructor dependency, and wrap their repository calls in `async with uow: ... await uow.commit()`. No concrete implementation exists until Phase 3 Chunk 3.4 — that's expected; this port has no consumer yet either, which is fine, since the point of this chunk is to fix the contract now so Phase 3's SQLAlchemy implementation has something exact to satisfy.

**Why these two, specifically, belong in the shared kernel and not a module:** both are used by every module that will ever list or paginate data, or every module that will ever need an atomic multi-repository write — neither is meaningful scoped to one module, and neither depends on infrastructure to define.

**Tests you must write:** `tests/unit/shared_kernel/test_pagination.py` — valid `PageRequest` constructs; `page < 1` and `page_size` outside `1..100` both raise `ValueError`; `Page` holds items/total/page/page_size correctly. No test for `UnitOfWork` yet — it's a bare `Protocol` with no implementation to exercise until Phase 3.

**Acceptance criteria:** new tests pass.

---

### CHUNK 2.6 — Architecture Tests
**[FOR YOU — GEMINI CLI]**

**Objective:** Make the layering rules from `AI_instructions/02_ARCHITECTURE_RULES.md` machine-enforced, not just documented.

**Architectural context:** ADR-010 — `import-linter`.

**Files to modify:**
- `pyproject.toml` — add `[tool.importlinter]` contracts.

**Files to create:**
- `tests/architecture/test_layer_boundaries.py`

**Implementation instructions:**
1. Add to `pyproject.toml`:
```toml
[tool.importlinter]
root_package = "camp_match"

[[tool.importlinter.contracts]]
name = "Domain must stay framework-free"
type = "forbidden"
source_modules = ["camp_match.shared_kernel.domain"]
forbidden_modules = ["fastapi", "sqlalchemy", "camp_match.platform", "camp_match.config"]

[[tool.importlinter.contracts]]
name = "Application must not import platform infrastructure directly"
type = "forbidden"
source_modules = ["camp_match.shared_kernel.application"]
forbidden_modules = ["fastapi", "sqlalchemy"]
```
   (More contracts get added in Phase 3 Chunk 3.8, and again every time a business module is implemented — this file grows over the life of the project; it is never considered "finished.")
2. `tests/architecture/test_layer_boundaries.py`:
```python
import pytest
from importlinter.application import use_cases as importlinter_use_cases

@pytest.mark.architecture
def test_import_boundaries_hold() -> None:
    # Invoke import-linter's contract check programmatically and assert a clean report.
    # Consult the installed import-linter version's public API for the exact call signature
    # (e.g. importlinter.cli or importlinter.application.use_cases) and adapt accordingly —
    # the intent is: this test fails if `poetry run lint-imports` would fail.
    ...
```
   (Note to Gemini: `import-linter`'s public Python API differs slightly across versions. If a stable in-process API isn't available in the installed version, it is acceptable for this test to shell out via `subprocess.run(["poetry", "run", "lint-imports"])` and assert `returncode == 0` instead — either approach satisfies the acceptance criteria below. Document which approach you used in the Completion Report.)
3. Also add the command `poetry run lint-imports` to `README.md`'s Code Quality section.

**Tests you must write:** the file above, populated with a working implementation using whichever approach you chose.

**Acceptance criteria:**
- `poetry run lint-imports` exits 0.
- `poetry run pytest -m architecture` passes.
- Manually confirm the contract actually works: temporarily add `import fastapi` inside `shared_kernel/domain/clock.py`, confirm `lint-imports` now fails, then remove the line before committing.

---

### CHUNK 2.7 — Phase 2 Verification
**[FOR YOU — GEMINI CLI]**

**Implementation instructions:**
1. Run the full suite: `poetry run pytest`, `poetry run ruff check .`, `poetry run mypy src`, `poetry run lint-imports` — all clean.
2. Update `AI_state/ARCHITECTURE_STATE.md` to list every shared kernel component now in place (`EntityId`, `DomainError`/`ApplicationError` hierarchies, `Clock`/`SystemClock`, `DomainEvent`/`EventBus`/`InMemoryEventBus`, `PageRequest`/`Page`, `UnitOfWork` port with no implementation yet).
3. Update `AI_state/TEST_STATE.md` to note the `architecture` test layer is now active.
4. Set `AI_state/CURRENT_TASK.md` to `CHUNK 3.0 — PostgreSQL setup`.
5. Produce the Completion Report.

**Acceptance criteria:** matches Phase 2 Acceptance Criteria below.

---

## PHASE 2 — ACCEPTANCE CRITERIA (overall) [FOR NSISONG]
- Shared kernel contains exactly: identifiers, errors (two-tier), clock, events, pagination, unit-of-work port — nothing else.
- Every shared component has a stated justification (see each chunk's "why").
- No miscellaneous `utils.py`-style dumping ground exists anywhere.
- `shared_kernel/domain/` imports nothing beyond Python stdlib.
- Time-dependent logic is testable via `FixedClock`.
- `import-linter` contracts run automatically and actually catch a violation (verified manually in Chunk 2.6).
- All four test markers (`unit`, `integration`, `api`, `architecture`) are in active use.

## PHASE 2 — MANUAL VERIFICATION PROCEDURE [FOR NSISONG]
1. `poetry run pytest -m unit -v` — confirm you see individual test names for identifiers, errors, clock, event bus, pagination — not just a pass count.
2. `poetry run lint-imports` — confirm it prints a report of contracts checked (should show 2+ contracts, all passing).
3. Open `src/camp_match/shared_kernel/domain/errors.py` and `application/errors.py` — confirm by eye that `DomainError` and `ApplicationError` really are separate hierarchies (not one importing the other in a way that blurs the line).
4. **Failure interpretation:** if `lint-imports` reports zero contracts, the `[tool.importlinter]` block in `pyproject.toml` wasn't picked up — check `root_package` matches the actual package name before continuing to Phase 3, since Phase 3 depends on this same mechanism to keep the database layer out of the domain.


---

# PHASE 3 — DATABASE STRATEGY

**[FOR NSISONG]** This phase wires PostgreSQL in, end to end: container, engine, session lifecycle, the concrete Unit of Work satisfying Phase 2's port, migrations, naming/timestamp conventions, and a fast, isolated test-database strategy. It deliberately does **not** create any business tables — those arrive with the Identity module, the first business module after Phase 3.

---

### CHUNK 3.0 — PostgreSQL Setup (Termux-native)
**[FOR YOU — GEMINI CLI]**

**Objective:** A local PostgreSQL instance running natively inside Termux — no Docker. Docker requires kernel namespace/cgroup features that standard, non-rooted Android/Termux does not expose, so this environment uses Termux's own `postgresql` package directly.

**Architectural context:** ADR-011 (revised) — Postgres runs as a native Termux process, started and stopped explicitly per session, since Termux has no init system to manage it automatically.

**Files to create:**
- `scripts/db_bootstrap.sh` — one-time setup (install, initdb, create role/database).
- `scripts/db_start.sh` — start the server.
- `scripts/db_stop.sh` — stop the server.

**Files to modify:**
- `.env.example` — add `DATABASE_URL`.
- `.gitignore` — ensure the Postgres data directory is not committed (it lives under Termux's `$PREFIX`, outside the repo, so no repo-level ignore entry is actually needed — confirm this and skip adding one if so).

**Implementation instructions:**
1. `scripts/db_bootstrap.sh` (run once):
```bash
#!/data/data/com.termux/files/usr/bin/bash
set -e
pkg install -y postgresql
mkdir -p "$PREFIX/var/lib/postgresql"
initdb "$PREFIX/var/lib/postgresql"
pg_ctl -D "$PREFIX/var/lib/postgresql" -l "$PREFIX/var/lib/postgresql/server.log" start
sleep 2
createuser -P -s -e camp_match      # you will be prompted; use password "camp_match" for local dev
createdb -O camp_match camp_match_dev
pg_ctl -D "$PREFIX/var/lib/postgresql" stop
echo "Bootstrap complete. Use scripts/db_start.sh to start the server."
```
2. `scripts/db_start.sh`:
```bash
#!/data/data/com.termux/files/usr/bin/bash
pg_ctl -D "$PREFIX/var/lib/postgresql" -l "$PREFIX/var/lib/postgresql/server.log" start
```
3. `scripts/db_stop.sh`:
```bash
#!/data/data/com.termux/files/usr/bin/bash
pg_ctl -D "$PREFIX/var/lib/postgresql" stop
```
   Make all three executable (`chmod +x scripts/db_*.sh`).
4. Run `scripts/db_bootstrap.sh` once. Confirm `psql -U camp_match -d camp_match_dev -c "SELECT 1;"` returns a row.
5. Add to `.env.example`:
```
DATABASE_URL=postgresql+asyncpg://camp_match:camp_match@localhost:5432/camp_match_dev
```
   Standard port `5432` is fine here — there is no host/container port mapping to worry about, since everything runs on the same Termux filesystem.
6. Check `$PREFIX/var/lib/postgresql/postgresql.conf` — confirm `listen_addresses` includes `localhost` (Termux's default `initdb` usually sets this already; if it's commented out or set to nothing, uncomment and set it to `'localhost'` so SQLAlchemy/asyncpg can connect over TCP rather than only a Unix socket).
7. Document in `README.md` under "Database (Termux)": run `scripts/db_bootstrap.sh` once after cloning; run `scripts/db_start.sh` at the start of every dev/test session and `scripts/db_stop.sh` when done; the server does **not** survive a Termux/device restart automatically — you always start it manually. If you're running a long session, consider `termux-wake-lock` (from the Termux:API add-on) so Android doesn't suspend Termux and kill the server mid-session.

**You must not:** add a `docker-compose.yml` or any Docker reference back into the project — this environment cannot run it.

**Acceptance criteria:**
- `scripts/db_start.sh` starts the server with no error; `pg_isready -h localhost -p 5432` reports `accepting connections`.
- `psql -U camp_match -d camp_match_dev -c "SELECT 1;"` succeeds.
- `scripts/db_stop.sh` stops it cleanly.

---

### CHUNK 3.1 — SQLAlchemy Setup
**[FOR YOU — GEMINI CLI]**

**Objective:** Add SQLAlchemy (async) and asyncpg as dependencies; establish the declarative base with a real naming convention.

**Architectural context:** ADR-004.

**Files to modify:**
- `pyproject.toml` — add runtime deps `sqlalchemy` (>=2.0), `asyncpg`; dev dep `aiosqlite` is **not** needed — tests run against real Postgres per ADR-013, not SQLite.

**Files to create:**
- `src/camp_match/platform/db/base.py`

**Implementation instructions:**
1. `poetry add sqlalchemy asyncpg`, then `poetry add --group dev alembic` (Alembic is dev-only tooling, not a runtime dependency of the deployed app).
2. `platform/db/base.py`:
```python
from sqlalchemy.orm import DeclarativeBase

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

class Base(DeclarativeBase):
    metadata_naming_convention = NAMING_CONVENTION
```
   (Note to Gemini: apply `NAMING_CONVENTION` via `metadata = MetaData(naming_convention=NAMING_CONVENTION)` as a class attribute on `Base`, per current SQLAlchemy 2.0 declarative API — the snippet above shows the convention dict; wire it exactly as SQLAlchemy 2.0's documented pattern for declarative naming conventions requires.)
3. This `Base` is the **only** declarative base for the entire project — every module's ORM models (once modules exist) inherit from this one, imported from `camp_match.platform.db.base`. Do not create a second base.

**You must not:** define any table/model yet — no business tables exist until the Identity module.

**Tests you must write:** `tests/unit/platform/test_db_base.py` — confirms `Base.metadata.naming_convention` (or equivalent) contains the exact keys above.

**Acceptance criteria:** new test passes; `mypy` clean.

---

### CHUNK 3.2 — Database Configuration
**[FOR YOU — GEMINI CLI]**

**Objective:** Extend `Settings` with database configuration.

**Files to modify:**
- `src/camp_match/config/settings.py`

**Implementation instructions:**
Add to the `Settings` class from Chunk 1.4:
```python
    database_url: str = "postgresql+asyncpg://camp_match:camp_match@localhost:5433/camp_match_dev"
    database_pool_size: int = 5
    database_echo: bool = False
```
Update `.env.example` to include `DATABASE_POOL_SIZE` and `DATABASE_ECHO` alongside the `DATABASE_URL` added in Chunk 3.0.

**Tests you must write:** extend `tests/unit/config/test_settings.py` to confirm `database_url` overrides correctly via environment variable.

**Acceptance criteria:** new/updated tests pass.

---

### CHUNK 3.3 — Session Lifecycle
**[FOR YOU — GEMINI CLI]**

**Objective:** Engine and session factory, with a defined creation/teardown lifecycle tied to the FastAPI app's lifespan — not created ad hoc per request.

**Files to create:**
- `src/camp_match/platform/db/session.py`

**Files to modify:**
- `src/camp_match/app.py` — add a lifespan context manager that creates the engine at startup and disposes it at shutdown.

**Implementation instructions:**

`platform/db/session.py`:
```python
from __future__ import annotations
from collections.abc import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from camp_match.config.settings import Settings

def create_engine(settings: Settings) -> AsyncEngine:
    return create_async_engine(
        settings.database_url,
        pool_size=settings.database_pool_size,
        echo=settings.database_echo,
    )

def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(bind=engine, expire_on_commit=False)
```
`app.py` changes:
1. Switch `create_app()` to use FastAPI's `lifespan` parameter:
```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from camp_match.config.settings import get_settings
from camp_match.platform.db.session import create_engine, create_session_factory

@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    engine = create_engine(settings)
    app.state.db_engine = engine
    app.state.db_session_factory = create_session_factory(engine)
    yield
    await engine.dispose()

def create_app() -> FastAPI:
    app = FastAPI(title="Camp Match API", version="0.1.0", lifespan=lifespan)
    ...
```
2. Add a FastAPI dependency `get_db_session` (in `platform/db/session.py`) that yields an `AsyncSession` from `request.app.state.db_session_factory` and closes it after the request — **without** auto-committing. Committing is the responsibility of the Unit of Work (Chunk 3.4), invoked explicitly by whichever use case needs a transaction — never implicitly by the dependency itself:
```python
async def get_db_session(request: "Request") -> AsyncGenerator[AsyncSession, None]:
    session_factory = request.app.state.db_session_factory
    async with session_factory() as session:
        yield session
```

**Business rules:** the domain layer never sees `AsyncSession`. The application layer only sees it through the `UnitOfWork` port from Chunk 2.5. Only `platform/db/` and per-module `adapters/persistence/` code may import SQLAlchemy directly.

**Tests you must write:** `tests/integration/platform/test_db_session.py` — marked `@pytest.mark.integration`, requires the local Termux Postgres running (`scripts/db_start.sh`): confirms `create_engine` + `create_session_factory` produce a working session that can execute `SELECT 1`.

**Acceptance criteria:** with the Postgres server started (`scripts/db_start.sh`), the new integration test passes; app still starts and `/health` still responds.

---

### CHUNK 3.4 — Repository Foundation (Unit of Work)
**[FOR YOU — GEMINI CLI]**

**Objective:** A concrete `SqlAlchemyUnitOfWork` satisfying the `UnitOfWork` port defined in Phase 2 Chunk 2.5 — exactly, not a redesign of it.

**Files to create:**
- `src/camp_match/platform/db/unit_of_work.py`

**Implementation instructions:**
```python
from __future__ import annotations
from sqlalchemy.ext.asyncio import AsyncSession

class SqlAlchemyUnitOfWork:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def __aenter__(self) -> "SqlAlchemyUnitOfWork":
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        if exc_type is not None:
            await self.rollback()

    async def commit(self) -> None:
        await self._session.commit()

    async def rollback(self) -> None:
        await self._session.rollback()

    @property
    def session(self) -> AsyncSession:
        """Exposed so a concrete repository (built alongside its owning module) can execute queries within this unit of work's transaction. Only that module's own repository implementation should use this — never a use case directly."""
        return self._session
```
Add a FastAPI dependency `get_unit_of_work` in the same file that composes `get_db_session` → `SqlAlchemyUnitOfWork`, for use by future module composition roots.

**Repository pattern conventions (document only — do not implement a generic repository class):** each module defines its own repository **interface** in its `application/ports/outbound.py` (e.g. `ListingRepository` with methods meaningful to Housing specifically — `find_by_id`, `find_published_near`, etc. — not a generic `save`/`get`/`delete` CRUD interface shared across modules), and its own **implementation** in `adapters/persistence/repository.py`, constructed with a `Session` or the `UnitOfWork`. Do not create a shared `GenericRepository[T]` base class — that pattern hides module-specific query needs behind a false abstraction and is exactly the kind of shared-kernel sprawl Phase 2 was designed to avoid. Add this paragraph to `AI_instructions/07_DATABASE_RULES.md`.

**Tests you must write:** `tests/integration/platform/test_unit_of_work.py` (marked `integration`) — a change made inside `async with uow:` and committed is visible in a subsequent query; a change made and then an exception raised inside the block results in nothing being persisted (rollback works).

**Acceptance criteria:** new tests pass against the running local Termux Postgres (`scripts/db_start.sh`).

---

### CHUNK 3.5 — Migration Infrastructure
**[FOR YOU — GEMINI CLI]**

**Objective:** Alembic wired to the async engine and to `Base.metadata`, driven by `Settings` rather than a hardcoded URL.

**Files to create:**
- `alembic.ini`
- `migrations/env.py`
- `migrations/script.py.mako`
- `migrations/versions/` (empty directory with `.gitkeep` — no migrations exist yet, since no tables exist yet)

**Implementation instructions:**
1. Run `poetry run alembic init -t async migrations` to scaffold the async template, then adjust:
   - `alembic.ini`: remove the hardcoded `sqlalchemy.url` line (or leave it blank) — the URL comes from `Settings` at runtime, never from this file, so local/test/staging URLs never need editing this file.
   - `migrations/env.py`: import `from camp_match.config.settings import get_settings` and `from camp_match.platform.db.base import Base`; set `target_metadata = Base.metadata`; read the URL via `get_settings().database_url` inside `run_migrations_online`/`run_migrations_offline` instead of `config.get_main_option("sqlalchemy.url")`.
2. Document exact commands in `README.md`:
   - Create a migration: `poetry run alembic revision --autogenerate -m "message"`
   - Apply migrations: `poetry run alembic upgrade head`
   - Roll back one step: `poetry run alembic downgrade -1`
   - Check current version: `poetry run alembic current`
3. Since no ORM models exist yet, `poetry run alembic revision --autogenerate -m "initial"` should generate an **empty** migration (no `op.create_table` calls) — confirm this is what happens; do not hand-write a migration with fake tables.

**Acceptance criteria:**
- `poetry run alembic upgrade head` runs cleanly against the local Termux Postgres database (even with zero real migrations, the `alembic_version` tracking table gets created).
- `poetry run alembic current` reports the head revision.

---

### CHUNK 3.6 — Test Database
**[FOR YOU — GEMINI CLI]**

**Objective:** Fast, isolated database tests: a dedicated `camp_match_test` database, migrated once per test session, with each individual test wrapped in a transaction that's rolled back afterward so tests never see each other's data.

**Architectural context:** ADR-013.

**Files to modify:**
- `tests/conftest.py`

**Implementation instructions:**
1. Add a session-scoped fixture that ensures `camp_match_test` exists (connect to the default `camp_match_dev`/`postgres` admin database, attempt `CREATE DATABASE camp_match_test`, catch/ignore the "already exists" error), then runs `Base.metadata.create_all` (or invokes Alembic programmatically) against it once per test session.
2. Add a function-scoped fixture `db_session` that: opens a connection to `camp_match_test`, begins an outer transaction, binds an `AsyncSession` to that connection, yields the session, then rolls back the outer transaction and closes the connection — so nothing committed inside a test (even via nested `session.commit()` calls inside a `UnitOfWork`) survives past that test. (Note to Gemini: this requires using SQLAlchemy's join-a-session-to-an-external-transaction pattern — `connection.begin()` + `AsyncSession(bind=connection)` + a `session.begin_nested()`/savepoint restarted after each flush via a `sync_session` event listener, per SQLAlchemy 2.0's documented async "joining a session to an external transaction" recipe. Follow that documented recipe exactly rather than improvising a variant.)
3. Point `DATABASE_URL` for the test run at `camp_match_test`, not `camp_match_dev` — either via a `.env.test` loaded when `APP_ENV=test`, or by having the fixture override the URL directly; pick whichever is simpler to implement correctly and document your choice in the Completion Report.
4. Re-tag `tests/integration/platform/test_db_session.py` and `test_unit_of_work.py` (from Chunks 3.3–3.4) to use this new `db_session` fixture instead of hitting `camp_match_dev` directly, if they weren't already isolated this way.

**Tests you must write:** `tests/integration/platform/test_db_isolation.py` — Test A inserts a row and commits inside the `db_session` fixture; Test B (any test, run after A) queries and confirms that row does **not** exist — proving isolation actually works, not just that the fixture runs without error.

**Acceptance criteria:**
- `poetry run pytest -m integration` passes twice in a row with no manual cleanup between runs (proving isolation, not just first-run luck).
- `camp_match_dev` (the "real" local dev database) is untouched by the test run — confirm by checking it has no test data afterward.

---

### CHUNK 3.7 — Database Conventions
**[FOR YOU — GEMINI CLI]**

**Objective:** Finalize `AI_instructions/07_DATABASE_RULES.md` with the concrete conventions this phase established, so every future module follows them without re-deriving them.

**Files to modify:**
- `AI_instructions/07_DATABASE_RULES.md`

**Implementation instructions:** append (do not remove the Phase 2/earlier content):
1. **Naming:** the `NAMING_CONVENTION` dict from Chunk 3.1, verbatim — every constraint/index in every future table must follow it automatically via `Base`.
2. **Timestamps:** `created_at`/`updated_at` audit columns use `server_default=func.now()` (and `server_onupdate`/an `onupdate=func.now()` Python-side default for `updated_at`) — timezone-aware (`TIMESTAMP(timezone=True)`), never naive. Business-meaningful timestamps (expirations, scheduling) come from the injected `Clock`, not from the database or from `datetime.now()` directly — restated from Chunk 2.3, now with the concrete SQLAlchemy column type to use.
3. **Soft deletion:** not applied by default to every table. Each future module must explicitly decide per-entity: hard delete, soft delete (`deleted_at: datetime | None`), or a status/lifecycle field (e.g. `ListingStatus.ARCHIVED`) — and document the choice in that module's `docs/modules/<name>.md`.
4. **Module persistence ownership:** restated from Phase 2 handoff Part 50 — one module, one set of tables; cross-module reads happen through ports or read models, never a direct join/query into another module's table.
5. **Migrations:** every schema change ships as an Alembic migration generated via `--autogenerate` and hand-reviewed before applying — autogenerate output is a draft, not a guarantee; always read the generated migration before running it.

**Acceptance criteria:** file updated; no code changes in this chunk.

---

### CHUNK 3.8 — Architecture Enforcement (Database)
**[FOR YOU — GEMINI CLI]**

**Objective:** Extend the Phase 2 `import-linter` contracts to cover the database layer now that it exists.

**Files to modify:**
- `pyproject.toml` — add to `[tool.importlinter.contracts]`.

**Implementation instructions:** add:
```toml
[[tool.importlinter.contracts]]
name = "Domain must not know SQLAlchemy exists"
type = "forbidden"
source_modules = ["camp_match.shared_kernel.domain"]
forbidden_modules = ["sqlalchemy", "camp_match.platform.db"]

[[tool.importlinter.contracts]]
name = "Config must not be imported from inside domain"
type = "forbidden"
source_modules = ["camp_match.shared_kernel.domain"]
forbidden_modules = ["camp_match.config"]
```
(The first `sqlalchemy` forbidden-modules contract already existed from Chunk 2.6 — confirm it isn't duplicated; add `camp_match.platform.db` as a new forbidden target rather than re-adding `sqlalchemy` if it's already there.)

**Tests you must write:** none new — `tests/architecture/test_layer_boundaries.py` from Chunk 2.6 already exercises whatever's in the contracts list; confirm it still passes with the new contracts added.

**Acceptance criteria:**
- `poetry run lint-imports` passes with the extended contract list.
- Manually verify: temporarily import `sqlalchemy` inside `shared_kernel/domain/errors.py`, confirm `lint-imports` fails, then remove the line.

---

### CHUNK 3.9 — Phase 3 Verification
**[FOR YOU — GEMINI CLI]**

**Implementation instructions:**
1. From a clean state (`scripts/db_stop.sh` then `scripts/db_start.sh`), run: `poetry run alembic upgrade head`, `poetry run pytest`, `poetry run ruff check .`, `poetry run mypy src`, `poetry run lint-imports` — all clean.
2. Update `AI_state/DATABASE_STATE.md`: engine/session lifecycle in place, `SqlAlchemyUnitOfWork` implemented and satisfying the Phase 2 port, Alembic wired with zero real migrations yet (no business tables), naming/timestamp/soft-deletion conventions documented, test database isolated via transaction rollback.
3. Update `AI_state/ARCHITECTURE_STATE.md` and `AI_state/TEST_STATE.md` accordingly (integration tests now real, not placeholders).
4. Set `AI_state/CURRENT_TASK.md` to: "Phase 1–3 complete. Awaiting Module 1 (Identity & Authentication) specification from Claude."
5. Produce the Completion Report, plus a full flat list of every file created or modified across Phases 1–3 (for Nsisong's own review and for handing back to Claude when starting Module 1).

**Acceptance criteria:** matches Phase 3 Acceptance Criteria below.

---

## PHASE 3 — ACCEPTANCE CRITERIA (overall) [FOR NSISONG]
- PostgreSQL runs natively in Termux (no Docker); app connects via async SQLAlchemy + asyncpg.
- `SqlAlchemyUnitOfWork` correctly implements the `UnitOfWork` port from Phase 2 — no changes to that port were needed.
- Alembic is configured and runnable; zero real migrations exist yet (correct — no business tables yet).
- Test database is isolated (transaction-rollback-per-test) and never touches the dev database.
- Naming, timestamp, and soft-deletion conventions are documented in `AI_instructions/07_DATABASE_RULES.md`.
- `import-linter` contracts prevent the domain layer from ever importing SQLAlchemy, and this was manually verified to actually fail when violated.
- No business module has been coupled to SQLAlchemy internals (there are no business modules yet — that's correct at this point).

## PHASE 3 — MANUAL VERIFICATION PROCEDURE [FOR NSISONG]
**Preconditions:** `scripts/db_bootstrap.sh` has been run once already (Chunk 3.0). No Docker needed anywhere in this procedure.
1. `scripts/db_start.sh`; then `pg_isready -h localhost -p 5432` — confirm it reports `accepting connections`.
2. `poetry run alembic upgrade head` — confirm it completes (even with an empty migration set, it creates the `alembic_version` table).
3. `psql -U camp_match -d camp_match_dev -c "\dt"` — confirm you see the `alembic_version` table and nothing else (no business tables yet — that's correct).
4. `poetry run pytest -m integration -v` — run it **twice in a row** and confirm both runs pass identically; this is the real proof that test isolation works, not just that it ran once.
5. `poetry run uvicorn camp_match.main:app --reload`, then `curl -i http://localhost:8000/health` — confirm the app still starts correctly with the database wired in (a broken engine configuration would typically surface as a startup failure here, even though `/health` itself doesn't touch the database).
6. `scripts/db_stop.sh` — stop the database when you're done for the day. Remember Termux has no init system: after closing Termux or rebooting the device, the server will **not** come back on its own — always run `scripts/db_start.sh` again at the start of the next session, before asking Gemini to run anything that touches the database.
7. If you're working through a long session and Android keeps killing the Postgres process in the background, install the Termux:API app and run `termux-wake-lock` at the start of the session (`termux-wake-unlock` when done) to stop Android from suspending Termux.
8. **Failure interpretation:** if step 4's two runs don't match (e.g. the second run fails on a duplicate-row error the first run didn't have), test isolation is broken — do not proceed to implementing the Identity module until this is fixed, since every future module's integration tests depend on this working correctly. If `alembic upgrade head` fails with a connection error, confirm step 1 actually reported "accepting connections" first, then check `DATABASE_URL` in your local `.env` matches the role/database created in `scripts/db_bootstrap.sh`.


---

## REVISION NOTE [FOR NSISONG]
Phase 3 was revised after the initial version of this document assumed Docker would run the local Postgres instance. It won't, reliably, on standard non-rooted Termux — no kernel namespace/cgroup support, and the available workarounds (QEMU VM, rooted custom kernel) are too heavy for a repeatable dev setup. Phase 3 now uses Termux's native `postgresql` package instead (Chunk 3.0, plus the downstream references to it in Chunks 3.3–3.9 and the Phase 3 manual verification steps). ADR-011 and ADR-013 reflect the update. Nothing in Phases 1–2 or the shared-kernel/application code changes — only how the database process itself is started.

## CLOSING NOTES [FOR NSISONG]

**What happens after Chunk 3.9:** Phase 1–3 leaves you with a running FastAPI app, zero business logic, a fully wired database layer nothing yet uses, and a real AI workspace that any future Gemini CLI session can resume from without this conversation existing. That's the intended state — the foundation is meant to be boring.

**Before starting Module 1 (Identity & Authentication):** bring `AI_state/SESSION_HANDOFF.md` and `AI_state/DECISIONS.md` back to a new Claude conversation (or paste their contents) so the next specification — Identity & Authentication — is written against what actually got built, not just what was planned. Per the handoff's own workflow (Part 36), that spec will go through the same 18-step process: responsibility, non-responsibility, domain concepts, use cases, ports, dependencies on existing modules (there are none yet to depend on), events, persistence, API endpoints, security, tests, chunked instructions, manual testing instructions, and frontend API documentation.

**If Gemini ever reports a blocked/ambiguous chunk:** that's the system working as designed (Standing Instruction #18) — bring the exact ambiguity back here rather than letting Gemini guess, even under time pressure.

**One thing worth deciding before Module 1, not urgently now:** authentication mechanism (JWT vs. session-based) isn't fixed by anything in Phases 1–3 on purpose — it's Identity & Authentication's decision to make, informed by whatever Chief Engineer preference exists for token handling, refresh strategy, and mobile-vs-web clients. Worth having an answer ready when that spec starts.

