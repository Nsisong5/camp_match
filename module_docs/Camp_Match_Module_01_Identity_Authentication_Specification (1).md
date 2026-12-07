# CAMP MATCH — MODULE 01: IDENTITY & AUTHENTICATION
**Specification prepared by: Claude (Technical Specification Engineer)**
**For: Gemini CLI (Implementation Agent) and Nsisong**
**Source directive: Chief Engineer → Claude, Identity Module handoff**

---

## HOW TO READ THIS DOCUMENT

Same conventions as the Phase 1–3 specification: **[FOR YOU — GEMINI CLI]** sections are pasted straight to Gemini, one chunk at a time; **[FOR NSISONG]** sections are for you. The Standing Instructions from `AI_instructions/04_CODING_RULES.md` and `10_SESSION_PROTOCOL.md` already apply to every chunk below — they are not repeated here, since they now live in the repository, not in this chat.

One change from the last document, per your request: chunks below describe *what* to build precisely — exact names, exact fields, exact rules, exact steps — rather than writing the code itself. You're a competent enough coding agent that a precise contract is more useful to you than a pre-written implementation, and it leaves you free to write idiomatic code rather than copying mine.

---

## 1. UNDERSTANDING [FOR NSISONG]

Identity answers one question: *who is this account?* It owns the account's existence, its credentials, its lifecycle status, and the mechanics of authenticating and re-authenticating it. It does **not** own display names, bios, phone numbers used for contact, NIN/BVN verification, or any permission/role logic — those belong to Profile, Verification, and Security & Authorization respectively, none of which exist yet. Every future module that needs to know "does this account exist / is it valid" goes through Identity's public ports, never through its database.

No contradictions were found between this handoff and the existing foundation (Phases 1–3). Several things were left for me to decide, same as before — see Section 2.

---

## 2. ARCHITECTURAL REVIEW & DECISIONS (ADR-014 … ADR-023) [FOR NSISONG]

Continuing the decision log from the Phase 1–3 specification (ADR-001–013).

| ADR | Decision | Why |
|---|---|---|
| 014 | MVP authentication identifier is **email + password only** — no phone auth yet | Keeps Identity narrow (its own stated mission). Phone number, when it's collected at all, belongs to the future Profile module as contact info, not an auth mechanism. Phone-based login is a clean addition later; nothing here blocks it. |
| 015 | Password hashing via Python's **standard-library `hashlib.scrypt`**, not `argon2-cffi` or `bcrypt` | Both alternatives require compiling a C or Rust extension. That's the same category of friction Docker hit in Termux — no guarantee it builds cleanly on a non-rooted Android device without extra toolchains. `scrypt` is OWASP-endorsed, ships in every Python install with no extra dependency, and needs nothing compiled. |
| 016 | **JWT access tokens (15 min) + opaque, rotating refresh tokens (30 days), refresh tokens stored server-side (hashed) for real revocation** | The handoff requires logout to actually revoke (Part 23), which a pure stateless JWT can't do. Short-lived JWTs limit exposure if one leaks; server-tracked refresh tokens make logout and rotation real, not cosmetic. |
| 017 | Password reset is **deferred**, not built in this pass | The handoff explicitly asks me to make this call (Part 30). A secure reset-token workflow is a real chunk of work on its own; shipping Identity without it now, documented as a known gap, is more honest than rushing it. |
| 018 | Email verification is **deferred**; registration produces an **ACTIVE** account immediately, no `PENDING_VERIFICATION` state | Matches Part 7's instruction not to create states without a current need. Verification (via an email provider) is a clean future addition; forcing it in now would also require building an email-sending adapter that has no other use yet. |
| 019 | `DisableAccount` / `ReactivateAccount` are implemented as real, tested use cases — but **not exposed over HTTP** in this module | There's no legitimate caller yet (Admin & Operations and Trust & Safety don't exist). Exposing an endpoint with no authorization layer to guard it would be a real security hole, not a convenience. The capability is there and callable in-process the moment a module that should own the "who's allowed to trigger this" decision exists. |
| 020 | **No rate limiting implemented** on `/auth/login`, `/auth/register`, `/auth/refresh` | Nothing to rate-limit with yet (no Redis, no Security module). Routes are kept thin enough that a limiter can be added as one more FastAPI dependency later without touching use-case logic. Flagged as a real gap — see Known Limitations — not something to leave unmentioned. |
| 021 | `GetIdentity` and `GetIdentityById` (both listed as candidates in the handoff) are **consolidated into one port**, `GetIdentityById` | Both would do the same lookup; `/auth/me` just supplies its own account's ID as the input. Two near-identical use cases would violate the handoff's own "don't build what has no current requirement" rule. |
| 022 | `UserRegistered`, `AccountDisabled`, `AccountReactivated` are published as domain events. **`UserAuthenticated` is not** — logged instead | Every login publishing an event with zero current subscribers is noise, not decoupling (the handoff's own caution in Part 24). Structured logging covers the observability need today; the event can be added the day a real subscriber (analytics, Trust & Safety) exists. |
| 023 | Shared-kernel `ApplicationError` gets one small addition: an optional `code: str \| None` class attribute | Needed so each Identity error can carry a stable, frontend-facing error code (`invalid_credentials`, `identity_already_exists`, etc.) without every module reinventing that idea differently. This is the one place this module reaches back into Phase 2's shared kernel — flagged explicitly since Standing Instruction #4 normally forbids touching files outside a chunk's own module. |

**One item worth your attention specifically:** ADR-020. Authentication endpoints going live with no brute-force protection is a real, known gap — fine for local development and early testing, not fine before anything resembling production traffic. Worth deciding when Security & Authorization gets built, not letting it slide.

---

## 3. IMPLEMENTATION PLAN [FOR NSISONG]

Eleven chunks, built from the inside out — same philosophy as clean architecture generally: the parts with zero dependencies go first, the parts that depend on everything else go last.

1. **Scaffolding** — empty folders and files, nothing else.
2. **Domain** — value objects, the account entity, events. Zero framework dependencies, zero database, testable in complete isolation.
3. **Application errors** — the specific ways Identity use cases can fail, built on top of the shared-kernel error hierarchy from Phase 2.
4. **Ports** — the exact contracts (inbound and outbound) everything else is built against. Nothing is implemented yet, just promised.
5. **Use cases** — the actual business logic, written against the ports from Chunk 4 and testable with fake implementations, still with no real database or HTTP involved.
6. **Persistence** — the real database implementation of the repository port.
7. **Security adapters** — the real password hasher and the real JWT/refresh-token session mechanism.
8. **Platform error mapping** — a small, deliberate reach into `platform/errors/` so Identity's application errors actually turn into correct HTTP responses project-wide, not just for Identity.
9. **API adapter** — FastAPI router, request/response schemas, dependency wiring. This is where everything from Chunks 5–8 gets connected to the outside world.
10. **Full testing, security & architecture verification** — the whole suite, run together, plus the specific security assertions the handoff demands.
11. **Documentation & final verification** — module docs, AI_state updates, Definition of Done check.

This deviates slightly from the Chief Engineer's suggested ten-chunk outline by splitting persistence and security adapters into two chunks instead of combining "persistence" with "auth/security integration," and by inserting Chunk 8 as its own step — both are called out explicitly rather than done silently, per the authority rule.


---

## 4. INSTRUCTIONS FOR GEMINI

### CHUNK 1 — Module Scaffolding
**[FOR YOU — GEMINI CLI]**

**Objective:** Create the Identity module's folder structure, empty. No logic in this chunk.

**Preconditions:** Phase 1–3 complete (`AI_state/CURRENT_TASK.md` should already say so).

**Files to create** (every file gets a one-line docstring stating its responsibility, same convention as `platform/`):
```
src/camp_match/modules/identity/__init__.py
src/camp_match/modules/identity/domain/__init__.py
src/camp_match/modules/identity/domain/value_objects.py
src/camp_match/modules/identity/domain/entities.py
src/camp_match/modules/identity/domain/events.py
src/camp_match/modules/identity/application/__init__.py
src/camp_match/modules/identity/application/errors.py
src/camp_match/modules/identity/application/ports/__init__.py
src/camp_match/modules/identity/application/ports/inbound.py
src/camp_match/modules/identity/application/ports/outbound.py
src/camp_match/modules/identity/application/use_cases/__init__.py
src/camp_match/modules/identity/adapters/__init__.py
src/camp_match/modules/identity/adapters/persistence/__init__.py
src/camp_match/modules/identity/adapters/security/__init__.py
src/camp_match/modules/identity/adapters/api/__init__.py
tests/unit/identity/__init__.py
tests/unit/identity/domain/__init__.py
tests/unit/identity/application/__init__.py
tests/integration/identity/__init__.py
tests/api/identity/__init__.py
```
Note the addition of `adapters/security/` — this is a new subfolder not explicitly named in `AI_instructions/03_MODULE_RULES.md`'s original template, added here because password hashing and token issuance are security infrastructure, not "external" integrations in the sense that folder was meant for (payment/email providers). Add one sentence to `03_MODULE_RULES.md` noting `adapters/security/` as an available, optional subfolder for any module that owns credential or token handling.

**Acceptance criteria:** every file above importable with no error; `docs/modules/` has no `identity.md` yet (that arrives in Chunk 11).

---

### CHUNK 2 — Domain Layer
**[FOR YOU — GEMINI CLI]**

**Objective:** The pure business concepts Identity is built around — no FastAPI, no SQLAlchemy, no database, nothing except the shared kernel.

**Files to modify:** `domain/value_objects.py`, `domain/entities.py`, `domain/events.py`.

**`value_objects.py` — two value objects:**

- **`EmailAddress`** — wraps a single email string. On construction: strip surrounding whitespace, lowercase the whole address, and check it has a basic valid shape (something in the form `local-part@domain`, domain contains at least one dot) using only the standard library (`re` is fine — do not add `email-validator` or any third-party package here; that check happens separately at the API boundary). Reject anything longer than 254 characters. An invalid value raises `ValueError` at construction — the application layer is responsible for turning that into the right application-level error (see Chunk 5). Two `EmailAddress` instances are equal if their normalized values match.
- **`AccountStatus`** — an enum with exactly three members: `ACTIVE`, `SUSPENDED`, `DISABLED`. Nothing else. (No `PENDING_VERIFICATION` — see ADR-018.)

**`entities.py` — one entity, `UserAccount`:**

Fields: `id` (reuse the shared-kernel `EntityId` directly — do not invent a competing identifier type, per the handoff's own instruction; you may alias it as `IdentityId = EntityId` for readability within this module), `email` (`EmailAddress`), `password_hash` (`str` — this is the already-hashed, opaque output of the password hasher; the raw password never reaches this class, ever), `status` (`AccountStatus`), `created_at` (`datetime`).

Behavior the entity itself should expose (as methods, not free functions elsewhere):
- A way to construct a brand-new account in the `ACTIVE` state (this is what `RegisterAccount` will call).
- A way to transition to `SUSPENDED`/`DISABLED`/back to `ACTIVE` that enforces the state machine — reactivating an already-active account or disabling an already-disabled one should be a harmless no-op at the entity level, not an error (the use case layer decides whether to treat that as noteworthy; the entity itself just doesn't do redundant work or throw over it).
- A read-only way to check "is this account allowed to authenticate right now" (true only when `status == ACTIVE`) — `AuthenticateUser` will call this rather than comparing the enum itself, so the rule lives in exactly one place.

**`events.py` — three domain events**, each a frozen dataclass extending the shared-kernel `DomainEvent` (which already supplies `event_id` and `occurred_at`): `UserRegistered` (carries the new account's id and email), `AccountDisabled` (carries the account id), `AccountReactivated` (carries the account id). No `UserAuthenticated` event — see ADR-022.

**Business rules to enforce here, not later:** identifier stability (an `EntityId`, once assigned, never changes for the life of the account — nothing in this class should ever let it be reassigned); raw passwords never touch this file in any form.

**Dependencies you may use:** shared-kernel `EntityId`, shared-kernel `DomainEvent`, Python stdlib (`dataclasses`, `enum`, `re`, `datetime`). Nothing else.

**Tests you must write:** `tests/unit/identity/domain/test_email_address.py` (valid addresses normalize correctly and compare equal regardless of case/whitespace; malformed addresses raise `ValueError`; a 255+ character address is rejected) and `tests/unit/identity/domain/test_user_account.py` (a new account starts `ACTIVE`; disabling then reactivating produces `ACTIVE` again; disabling twice doesn't error; `can_authenticate` is only true when `ACTIVE`).

**Acceptance criteria:** new tests pass; manually confirm no line in any of the three files imports anything outside the allowed dependency list above.

---

### CHUNK 3 — Application Errors
**[FOR YOU — GEMINI CLI]**

**Objective:** The specific, named ways an Identity use case can fail — each one a subclass of a shared-kernel `ApplicationError` subtype, not a fresh hierarchy of its own.

**Files to modify:** `application/errors.py`.

**Files to modify outside this module (small, justified — see ADR-023):** `src/camp_match/shared_kernel/application/errors.py` — add one optional class attribute, `code: str | None = None`, to the base `ApplicationError` class. This lets any subclass, anywhere in the project, declare a stable machine-readable code without every module inventing its own way to do that.

**The six errors, each mapped to the shared-kernel category that matches what actually went wrong** (not just picked to match the HTTP status you'd like):

| Identity error | Extends | `code` | Meaning |
|---|---|---|---|
| `IdentityAlreadyExists` | `ConflictError` | `identity_already_exists` | Email is already registered to an account. |
| `InvalidCredentials` | `UnauthorizedError` | `invalid_credentials` | Email/password combination didn't check out — used identically whether the email doesn't exist or the password is wrong (see Chunk 5's authentication steps for why). Also reused for an invalid/expired/revoked refresh token — same category of failure. |
| `AccountSuspended` | `ForbiddenError` | `account_suspended` | Credentials were valid; the account's status forbids login right now. |
| `AccountDisabled` | `ForbiddenError` | `account_disabled` | Same as above, different status. |
| `IdentityNotFound` | `NotFoundError` | `identity_not_found` | Looked up by ID and nothing's there. |
| `InvalidAuthenticationRequest` | `ValidationError` | `invalid_authentication_request` | Reserved for a business-level input problem Pydantic couldn't have caught (see Chunk 5 — expect this one to see little or no use for now; don't force a use for it). |

**Prohibition:** do not give any of these classes their own HTTP status code — that mapping is the job of Chunk 8, which reads the *shared-kernel category* (`ConflictError` → 409, etc.), not anything Identity-specific. Keeping the status mapping in one place means every future module's errors get consistent HTTP behavior for free.

**Tests you must write:** `tests/unit/identity/application/test_errors.py` — each of the six is an instance of its stated shared-kernel parent, each carries the exact `code` string from the table above.

**Acceptance criteria:** new tests pass; the shared-kernel addition doesn't break any existing Phase 1–3 test (`poetry run pytest` full suite still green).

---

### CHUNK 4 — Ports
**[FOR YOU — GEMINI CLI]**

**Objective:** Fix the exact contracts everything else gets built against — nothing here is implemented, only promised. Getting this chunk precisely right is what makes Chunks 5–9 unambiguous.

**Files to modify:** `application/ports/inbound.py`, `application/ports/outbound.py`.

**A note on request/response shapes throughout this port:** use plain `@dataclass` types for every request/response, not Pydantic models — Pydantic belongs to the API adapter (Chunk 9), not the application layer. This keeps the use cases callable by anything (HTTP today, a future internal call from another module, a test) without dragging FastAPI's validation machinery in.

**Inbound ports (one per use case, each a `Protocol` with a single method — name the method `execute`, consistently, across all six):**

| Port | Request fields | Response fields |
|---|---|---|
| `RegisterAccount` | `email: str`, `raw_password: str` | `id: str`, `email: str`, `status: str`, `created_at: datetime` |
| `AuthenticateUser` | `email: str`, `raw_password: str` | `access_token: str`, `refresh_token: str`, `token_type: str`, `expires_in: int` |
| `RefreshSession` | `refresh_token: str` | same shape as `AuthenticateUser`'s response |
| `Logout` | `refresh_token: str` | nothing (empty response — this call either succeeds or raises) |
| `GetIdentityById` | `identity_id: str` | `id: str`, `email: str`, `status: str`, `created_at: datetime` |
| `DisableAccount` / `ReactivateAccount` | `identity_id: str` | same shape as `GetIdentityById`'s response, reflecting the new status |

**Outbound ports:**

- **`IdentityRepository`** — three methods: `add(account: UserAccount) -> None` (a brand-new account only — see Chunk 6 for what happens if the email collides at the database level anyway), `get_by_email(email: EmailAddress) -> UserAccount | None`, `get_by_id(identity_id: EntityId) -> UserAccount | None`, `update(account: UserAccount) -> None` (persists a status change to an existing account). No generic `save`/`delete` — every method here has a specific, named reason to exist.
- **`PasswordHasher`** — two methods: `hash(raw_password: str) -> str`, `verify(raw_password: str, encoded_hash: str) -> bool`.
- **`AuthenticationSessionPort`** — four methods: `issue_tokens(identity_id: EntityId) -> TokenPair`, `refresh(refresh_token: str) -> TokenPair`, `revoke(refresh_token: str) -> None` (must not raise if the token is already unknown/revoked — idempotent, see Chunk 5's logout steps), `decode_access_token(access_token: str) -> EntityId` (raises `InvalidCredentials` on anything invalid or expired). Define `TokenPair` here too, as a small dataclass: `access_token: str`, `refresh_token: str`, `token_type: str`, `expires_in: int`.

Identity reuses the shared-kernel `Clock`, `EventBus`, and `UnitOfWork` ports directly — do not redefine them here.

**Prohibition:** no implementation logic anywhere in this chunk — every method body is `...` (a `Protocol`). If you find yourself wanting to write real logic here, that logic belongs in Chunk 5, 6, or 7 instead.

**Tests you must write:** none — this chunk defines contracts, not behavior. `mypy` passing on both files is the acceptance bar.

**Acceptance criteria:** `poetry run mypy src/camp_match/modules/identity/application/ports` is clean; every port and dataclass above exists with exactly the fields listed.


---

### CHUNK 5 — Use Cases
**[FOR YOU — GEMINI CLI]**

**Objective:** The actual business logic, implementing the inbound ports from Chunk 4, built entirely against outbound ports (repository, hasher, session, clock, event bus) — no real database, no real JWT library, no FastAPI anywhere in this chunk. You should be able to fully test everything here using fake/in-memory implementations of the outbound ports.

**Files to create:** one file per use case under `application/use_cases/` — `register_account.py`, `authenticate_user.py`, `refresh_session.py`, `logout.py`, `get_identity.py`, `disable_account.py`, `reactivate_account.py`. Each is a class implementing the matching inbound port, constructed with whichever outbound ports it actually needs (not all of them need all five — `GetIdentityById` needs only the repository, for instance).

**A governing rule for this whole chunk, stated once:** format-level validation (is this a plausible email shape, is the password within the allowed length) is Pydantic's job at the API boundary (Chunk 9) — do not duplicate that here. What belongs in this chunk is validation Pydantic structurally cannot express: uniqueness, state transitions, "does this credential actually match this account." Two sources of truth for the same rule is worse than one correct source.

**`RegisterAccount` — steps, in order:**
1. Construct an `EmailAddress` from the raw input (letting `ValueError` surface as `InvalidAuthenticationRequest` if it somehow reaches this layer malformed).
2. Ask the repository for an existing account with that email. If one exists, log at INFO ("registration_rejected_duplicate", with the attempted email) and raise `IdentityAlreadyExists`.
3. Hash the raw password via `PasswordHasher.hash`.
4. Construct a new `UserAccount` (new `EntityId`, the normalized email, the hash, `ACTIVE`), using `Clock.now()` for its `created_at`.
5. Persist it via the repository's `add`, inside a `UnitOfWork` — commit on success.
   - **Race-condition handling:** even after step 2's check, two near-simultaneous registrations for the same email can both pass that check before either commits. If the repository's `add` fails because the database's own unique constraint rejects it (see Chunk 6), catch that specific failure here (or let the repository translate it — your call, document which in the Completion Report) and raise `IdentityAlreadyExists`, exactly as if step 2 had caught it. The database is the real guarantee; step 2 is just a fast, friendly first check.
6. Build and publish a `UserRegistered` event via the shared-kernel event bus, with `occurred_at` from the same `Clock`.
7. Log at INFO: `"registration_succeeded"`, with the new identity's id and email.
8. Return the response DTO — id, email, status, created_at. Never anything password-related.

**`AuthenticateUser` — steps, in order (read this one carefully — the ordering is a deliberate security property, not arbitrary):**
1. Normalize the input email.
2. Look the account up by email.
3. **If no account was found:** log at WARNING (`"login_failed"`, reason `"account_not_found"`, the attempted email — this is a server-side-only log, never returned to the caller) and raise `InvalidCredentials`. Stop here.
4. **If an account was found, verify the password** via `PasswordHasher.verify`. If it fails: log at WARNING (`"login_failed"`, reason `"invalid_password"`, the account's id — not the email, not the password) and raise `InvalidCredentials`. Stop here.
   - Steps 3 and 4 must raise **the exact same exception** to the caller. This is the anti-enumeration rule from the handoff (Part 11) — an attacker probing for valid emails must not be able to tell "no such account" apart from "wrong password" from the API response alone. The *log*, which the caller never sees, is allowed and expected to be specific — that's what "observable without leaking secrets" (Part 34) actually means here, and it's exactly the debugging detail you asked to keep.
5. Only now, with credentials confirmed correct, check the account's status. If it can't authenticate (per the entity's own check from Chunk 2): log at WARNING (`"login_blocked"`, the specific status, the account id) and raise `AccountSuspended` or `AccountDisabled` accordingly — this response *is* allowed to be specific, since the caller has already proven they hold valid credentials for this exact account.
6. Call `AuthenticationSessionPort.issue_tokens` for the account's id.
7. Log at INFO: `"login_succeeded"`, the account id.
8. Return the token pair.

**`RefreshSession` — steps:** call `AuthenticationSessionPort.refresh` with the incoming token, and return whatever it returns. All the actual validation (does this token exist, is it expired, is it already revoked) lives inside the session adapter itself (Chunk 7), since it owns the refresh-token storage — this use case is a thin pass-through on purpose, so the rotation mechanics have exactly one owner. Log at INFO on success (`"refresh_succeeded"`) — the adapter is responsible for its own WARNING-level logging on the failure paths, since it's the one that knows *why* a token was rejected (not found vs. expired vs. already used).

**`Logout` — steps:** call `AuthenticationSessionPort.revoke` with the incoming token. This must succeed (204-equivalent, no exception) whether the token was actively valid, already revoked, or not recognized at all — logout is idempotent by design (see Chunk 7 for why: the caller who's trying to log out shouldn't get an error just because they clicked twice). Log at INFO either way, noting whether it revoked something real or was a no-op.

**`GetIdentityById` — steps:** parse the input id into an `EntityId`, look it up, raise `IdentityNotFound` if absent, otherwise return the response DTO.

**`DisableAccount` / `ReactivateAccount` — steps (mirror each other):** look the account up (raise `IdentityNotFound` if absent — this one legitimately can happen, since nothing guarantees the id passed in refers to a real account), call the entity's own transition method from Chunk 2, persist via `update`, publish the matching event (`AccountDisabled`/`AccountReactivated`), log at INFO with the account id and new status, return the response DTO. If the account was already in the target state, this is a harmless no-op (per Chunk 2's entity behavior) — still log it, still return success, just don't publish a duplicate event for a transition that didn't actually happen (check the status before and after to decide whether to publish).

**Dependencies you may use:** the ports from Chunk 4, the domain types from Chunk 2, the errors from Chunk 3, shared-kernel `Clock`/`EventBus`/`UnitOfWork`, `structlog` for the logging calls described above. Nothing from `fastapi` or `sqlalchemy`.

**Tests you must write:** for each use case, build a minimal in-memory fake for whatever outbound ports it needs (a dict-backed fake repository, a fake hasher that just does a trivial reversible transform, a fake session port that returns predictable tokens) and place these fakes under `tests/support/identity_fakes.py` so all seven use-case test files can share them. Cover, at minimum: registration success and duplicate-email rejection; authentication success, unknown-email failure, wrong-password failure (assert both produce the identical exception type), suspended-account failure, disabled-account failure; refresh success and logout idempotency (calling logout twice doesn't raise the second time); get-by-id success and not-found; disable/reactivate success and the no-op-when-already-in-that-state case.

**Acceptance criteria:** new tests pass, all using fakes — this whole chunk's test run must not touch a real database or a real JWT library at all. That's the actual proof the ports in Chunk 4 were designed correctly.


---

### CHUNK 6 — Persistence
**[FOR YOU — GEMINI CLI]**

**Objective:** The real, database-backed implementation of `IdentityRepository`.

**Files to create:** `adapters/persistence/models.py`, `adapters/persistence/repository.py`.

**One table this chunk owns, `identity_accounts`:**

| Column | Type | Notes |
|---|---|---|
| `id` | UUID | primary key |
| `email` | text | not null, unique, stored already-normalized (lowercase) |
| `password_hash` | text | not null |
| `status` | text | not null, restricted to `ACTIVE`/`SUSPENDED`/`DISABLED` via a database `CHECK` constraint, default `ACTIVE` |
| `created_at` | timestamptz | not null, server-generated default |
| `updated_at` | timestamptz | not null, server-generated default, refreshed on update |

Inherit from the shared `Base` established in Phase 3 Chunk 3.1 — don't create a second declarative base. Use the project's naming convention (also Phase 3) for the table's constraints and indexes; you don't need to name anything manually.

**`repository.py` — `SqlAlchemyIdentityRepository`, implementing the `IdentityRepository` port from Chunk 4:**
- Constructed with a SQLAlchemy `AsyncSession` (or the `SqlAlchemyUnitOfWork` from Phase 3 — your call which is cleaner given how the use cases in Chunk 5 call this; document the choice).
- `add`: insert a new row. If the database rejects it because of the unique constraint on `email`, catch that specific integrity error and re-raise it as `IdentityAlreadyExists` — this is what closes the race-condition gap flagged in Chunk 5. Do not let a raw SQLAlchemy/database exception escape this method.
- `get_by_email` / `get_by_id`: straightforward lookups, translating the ORM row back into a domain `UserAccount` (never return the ORM model itself outside this file — the rest of the application only ever sees the domain entity).
- `update`: persist a status change to an existing row.

**Migration:** generate an Alembic migration (`poetry run alembic revision --autogenerate -m "add identity_accounts table"`) and read the generated file before applying it — autogenerate is a draft, not a guarantee, per `AI_instructions/07_DATABASE_RULES.md`.

**Prohibition:** nothing outside `adapters/persistence/` in this module may import SQLAlchemy. The domain and application layers only ever see `UserAccount`, never the ORM model.

**Tests you must write:** `tests/integration/identity/test_identity_repository.py` (marked `integration`, using the `db_session` fixture from Phase 3 Chunk 3.6) — add then retrieve by id and by email; retrieving a nonexistent email returns `None`; adding two accounts with the same email raises `IdentityAlreadyExists`, not a raw database error; updating status persists correctly.

**Acceptance criteria:** new tests pass against the local Termux Postgres; `poetry run alembic upgrade head` applies cleanly; `poetry run lint-imports` still passes (no SQLAlchemy import has leaked outside `adapters/persistence/`).

---

### CHUNK 7 — Security Adapters
**[FOR YOU — GEMINI CLI]**

**Objective:** The real password hasher and the real authentication session mechanism.

**Files to create:** `adapters/security/password_hasher.py`, `adapters/security/jwt_session.py`.

**Files to modify:** `config/settings.py` (new fields), `.env.example` (matching entries).

**New settings:** `jwt_secret_key: str` (no safe default — `.env.example` should show a placeholder value with a comment saying it must be a long, random string in any real environment, never the placeholder itself), `jwt_access_token_expire_minutes: int = 15`, `refresh_token_expire_days: int = 30`.

**`ScryptPasswordHasher`, implementing `PasswordHasher`:**
- `hash`: generate a random 16-byte salt (`secrets.token_bytes`), derive a key via `hashlib.scrypt` with cost parameters `n=16384, r=8, p=1`, and pack algorithm name, parameters, salt, and derived key into one self-describing string, base64-encoding the binary parts — something in the shape `scrypt$n=16384,r=8,p=1$<salt-b64>$<hash-b64>`, so nothing external needs to be stored alongside it to verify later.
- `verify`: parse that same string back into its parts, re-derive the key from the supplied raw password using the *stored* parameters and salt (not fixed defaults — this is what lets you change the cost parameters for new hashes later without breaking verification of old ones), and compare using `hmac.compare_digest` (never `==`, which isn't constant-time).

**`JwtAuthenticationSessionAdapter`, implementing `AuthenticationSessionPort`:**

This adapter owns the `identity_refresh_tokens` table directly (a second table for this module — define its ORM model here, in this file or a small model alongside it, not in Chunk 6's `models.py`, since it belongs to session mechanics, not the account aggregate):

| Column | Type | Notes |
|---|---|---|
| `id` | UUID | primary key |
| `account_id` | UUID | not null, foreign key → `identity_accounts.id`, indexed |
| `token_hash` | text | not null, unique, indexed — never the raw token |
| `issued_at` | timestamptz | not null |
| `expires_at` | timestamptz | not null |
| `revoked_at` | timestamptz | nullable |
| `replaced_by_id` | UUID | nullable, self-referencing foreign key |

Access token claims (a JWT, signed HS256 with `jwt_secret_key`):

| Claim | Value |
|---|---|
| `sub` | the identity id, as a string |
| `iat` | issue time |
| `exp` | issue time + `jwt_access_token_expire_minutes` |
| `type` | the literal string `"access"` |

Refresh tokens are **not** JWTs — generate them as a high-entropy random string (`secrets.token_urlsafe(48)` or similar), and store only its SHA-256 hash (`hashlib.sha256`, stdlib, no new dependency) in `token_hash`. The raw value is returned to the caller exactly once, at issuance, and never stored anywhere.

- `issue_tokens`: create the JWT, generate and persist a new refresh token row (`expires_at` = now + `refresh_token_expire_days`), return both plus `expires_in` (in seconds, matching the access token's lifetime) and `token_type: "bearer"`.
- `refresh`: hash the incoming token, look it up. If not found, or `revoked_at` is set, or `expires_at` has passed: log at WARNING — distinguish `"refresh_token_unknown"` from `"refresh_token_reused"` (found-but-already-revoked is a stronger signal of possible token theft than simply not found — worth telling apart in the logs even though both raise the identical `InvalidCredentials` to the caller) — and raise `InvalidCredentials`. Otherwise: mark the old row `revoked_at = now`, issue a brand-new pair, set the old row's `replaced_by_id` to the new refresh token's id, and return the new pair. This is the rotation described in ADR-016 — a refresh token is single-use.
- `revoke`: hash the incoming token, look it up. If found and not already revoked, set `revoked_at = now`. If not found or already revoked, do nothing and do not raise — this method must always succeed, since `Logout` (Chunk 5) depends on that idempotency.
- `decode_access_token`: verify the JWT's signature and expiry, confirm `type == "access"`, extract and return the `sub` claim as an `EntityId`. Any failure (bad signature, expired, wrong type, malformed) raises `InvalidCredentials` — don't distinguish these to the caller, but do log which one at WARNING for your own debugging.

**Dependencies you may use:** stdlib `hashlib`, `hmac`, `secrets`, `base64`; `PyJWT` for the JWT encode/decode (add it as a new runtime dependency via `poetry add pyjwt` — it's pure Python, no compiled extension, safe in Termux). Do not add `python-jose`, `authlib`, or any other JWT library — one is enough, and PyJWT is the lightest of the common options.

**Prohibition:** never log a raw password, a raw refresh token, or a JWT's raw string — token *ids* (the row's own `id`, not the token value) and identity ids are fine and are what the logging steps in Chunk 5 and above actually call for.

**Tests you must write:** `tests/unit/identity/test_password_hasher.py` (a hash verifies against its own raw password; verifies false against the wrong password; two hashes of the same password are different, because the salts differ) and `tests/integration/identity/test_jwt_session_adapter.py` (marked `integration`, needs the database) — issuing tokens then decoding the access token returns the right identity id; refreshing rotates correctly and the old refresh token can't be reused afterward; revoking twice doesn't raise; decoding a tampered or expired token raises `InvalidCredentials`.

**Acceptance criteria:** new tests pass; confirm by inspection that no test or log statement anywhere prints a raw password or raw token value.

---

### CHUNK 8 — Platform Error Mapping
**[FOR YOU — GEMINI CLI]**

**Objective:** Make the shared-kernel `ApplicationError` hierarchy (extended by Identity's errors in Chunk 3) actually produce correct HTTP responses, project-wide — not an Identity-only fix, since every future module's errors will rely on this same mapping.

**Files to modify:** `platform/errors/http_error_handlers.py` (the file from Phase 1 Chunk 1.5, which so far only handles the generic `Exception` → 500 fallback).

**Add one exception handler per shared-kernel category, using the same stable response shape already established** (`{"error": {"code": ..., "message": ...}}`):

| Exception base | HTTP status |
|---|---|
| `ValidationError` | 422 |
| `UnauthorizedError` | 401 |
| `ForbiddenError` | 403 |
| `NotFoundError` | 404 |
| `ConflictError` | 409 |

For `code`, use the exception's own `code` attribute (added to the base class in Chunk 3) if it's set; otherwise fall back to the class name converted to snake_case, so any future module gets a reasonable default even if it never bothers setting `code` explicitly.

**Logging distinction worth making precisely, since you were asked for this to be genuinely useful for debugging:** log every one of these at **WARNING**, not ERROR — a 4xx here represents an expected "this particular request was invalid/unauthorized/conflicting," not a system fault. Keep the existing generic-`Exception`-to-500 handler logging at **ERROR**, since that path really does represent something unexpected. Include the exception's `code` and the request path in the WARNING log line; do not include the exception's full traceback in that one (reserve tracebacks for the ERROR-level 500 path) — that keeps the expected-failure log stream readable instead of drowning in noise every time someone mistypes a password.

**Prohibition:** don't let any of these five handlers leak the internal Python exception message verbatim into the HTTP response — pass through the message the exception was constructed with (which Identity's errors will have set deliberately, e.g. "Invalid email or password"), not `str(exc)` blindly, in case a future module's exception message ever contains something it shouldn't.

**Tests you must write:** `tests/api/platform/test_error_mapping.py` — for each of the five categories, a temporary test-only route that raises one, confirming the exact status code and response shape; confirm the generic 500 path still works unchanged.

**Acceptance criteria:** new tests pass; `poetry run pytest` full suite still green.

---

### CHUNK 9 — API Adapter
**[FOR YOU — GEMINI CLI]**

**Objective:** Wire everything built so far to real HTTP endpoints. This is the only chunk that touches FastAPI.

**Files to create:** `adapters/api/schemas.py`, `adapters/api/router.py`, `adapters/api/dependencies.py`.

**Files to modify:** `app.py` — mount the new router under `/api/v1/auth`.

**`schemas.py` — Pydantic request/response models, one pair per endpoint, doing real HTTP-boundary validation** (this is where email format and password length actually get enforced — use `EmailStr` from Pydantic for email fields, requiring the `email-validator` package as a new dependency here; it's pure Python, safe in Termux, and only used at this boundary, never inside the domain). Password field: `min_length=8, max_length=128`. Every response schema excludes `password_hash` and any token internals by construction — build response schemas from the use case's own response DTO fields, never from the ORM model.

**`dependencies.py`:**
- Composition functions building each use case with its real dependencies (the repository from Chunk 6, the password hasher and session adapter from Chunk 7, the shared-kernel `Clock`/`EventBus`/`UnitOfWork`), following the FastAPI-`Depends`-at-the-composition-boundary pattern established since Phase 1 (ADR-003) — no new dependency-injection framework.
- One additional dependency, `get_current_identity_id`: reads the `Authorization` header, expects `Bearer <token>`, calls `AuthenticationSessionPort.decode_access_token`, returns the identity id, or lets the resulting `InvalidCredentials` propagate (Chunk 8 turns it into a 401). This is the only endpoint-protection mechanism this module has — it doesn't check *what* the caller is allowed to do (that's Security & Authorization's future job), only *that* they are who their token says.

**`router.py` — five endpoints, each thin: parse the Pydantic request → build the application-layer request dataclass → call the use case → build the Pydantic response from the use case's response dataclass → return.**

| Method | Path | Auth required | Success status |
|---|---|---|---|
| POST | `/api/v1/auth/register` | none | 201 |
| POST | `/api/v1/auth/login` | none | 200 |
| GET | `/api/v1/auth/me` | Bearer access token (via `get_current_identity_id`) | 200 |
| POST | `/api/v1/auth/refresh` | none (the refresh token in the body *is* the credential) | 200 |
| POST | `/api/v1/auth/logout` | none (same reasoning) | 204 |

**Prohibition:** no business logic in `router.py` — if you find yourself writing an `if` statement about account status, credentials, or tokens inside a route function, that logic belongs in a use case (Chunk 5) or an adapter (Chunk 6/7), not here.

**Tests you must write:** placeholder only — `tests/api/identity/__init__.py` exists; the real API tests are written together in Chunk 10, since they're most useful written against the fully wired system rather than piecemeal.

**Acceptance criteria:** `poetry run uvicorn camp_match.main:app --reload` starts; hitting each of the five endpoints manually (see Section 5 for exact steps) behaves as described.


---

### CHUNK 10 — Full Testing, Security & Architecture Verification
**[FOR YOU — GEMINI CLI]**

**Objective:** Prove the whole module works together, and prove the security-sensitive properties the handoff specifically demanded (Part 37) — not just "tests pass," but the *specific* things that must be true.

**Files to create:** `tests/api/identity/test_auth_flow.py`, `tests/api/identity/test_auth_security.py`, extend `tests/architecture/test_layer_boundaries.py`'s contract list.

**`test_auth_flow.py` — the full happy-path journey in one test, plus the important unhappy paths, all through real HTTP calls (the `client` fixture from Phase 1 Chunk 1.7):** register → login → call `/auth/me` with the access token → refresh → confirm the *old* refresh token no longer works → logout with the new refresh token → confirm a second logout call with the same token still returns success (idempotent) rather than erroring. Also: duplicate registration returns 409; login with a wrong password returns 401; login with a nonexistent email returns the identical 401 body as the wrong-password case (assert the bodies are byte-for-byte identical, not just the same status code — that's the real anti-enumeration proof); `/auth/me` with no `Authorization` header returns 401; `/auth/me` with a garbage token returns 401.

**`test_auth_security.py` — the specific assertions Part 37 asks for, made concrete:**
- Register, then assert `password_hash` (and any string resembling it) never appears anywhere in the response body, at any endpoint, ever — including error responses.
- Capture log output during a full register→login→refresh→logout cycle (structlog supports redirecting output for tests) and assert the raw password value and the raw refresh/access token values used in the test never appear anywhere in the captured log text.
- Confirm a `SUSPENDED` account (construct one directly via the repository in the test, bypassing the API) cannot log in — gets the specific 403, not the generic 401.
- Confirm an expired access token (construct one with a past `exp` directly via the JWT adapter in the test, rather than waiting 15 real minutes) is rejected by `/auth/me`.

**Extend the import-linter contracts** (same file, same pattern as Phase 2/3): add that `camp_match.modules.identity.domain` and `camp_match.modules.identity.application` must not import `fastapi` or `sqlalchemy`; add that nothing outside `camp_match.modules.identity` may import `camp_match.modules.identity.adapters` (a forward-looking guard — nothing violates it yet, since no other module exists, but it should already be true and already be checked).

**Run everything together:** `poetry run pytest` (full suite, all markers), `poetry run ruff check .`, `poetry run mypy src`, `poetry run lint-imports` — all clean, including everything from Phases 1–3.

**Acceptance criteria:** every test above passes; the anti-enumeration assertion specifically (identical response bodies) passes, not just identical status codes.

---

### CHUNK 11 — Documentation & Final Module Verification
**[FOR YOU — GEMINI CLI]**

**Objective:** Write the module documentation, update `AI_state/`, and confirm the Identity module actually satisfies the project's Definition of Done before calling it finished.

See Section 8 (Module Documentation Requirements) and Section 9 (AI State Requirements) below for exactly what to write — this chunk is where you write it.

**Acceptance criteria:** every item in `AI_instructions/11_DEFINITION_OF_DONE.md` is true for Identity specifically; `docs/modules/identity.md` exists and covers every section listed in Section 8; every `AI_state/` file listed in Section 9 is updated; set `AI_state/CURRENT_TASK.md` to "Identity complete. Awaiting Module 2 (User/Profile) specification from Claude."

---

## 5. TESTING FOR THE HUMAN PROJECT OWNER [FOR NSISONG]

Manual verification, no source-reading required. Do this after Gemini reports Chunk 11 complete.

**Preconditions:** `scripts/db_start.sh` running; `poetry run uvicorn camp_match.main:app --reload` running; a `.env` with a real (even if arbitrary, for local dev) `JWT_SECRET_KEY` set.

1. **Register:** `POST /api/v1/auth/register` with a fresh email and an 8+ character password. Expect `201` and a body with `id`, `email`, `status: "ACTIVE"`, `created_at` — and nothing password-related.
2. **Duplicate registration:** repeat step 1 with the same email. Expect `409`, `error.code: "identity_already_exists"`.
3. **Login:** `POST /api/v1/auth/login` with the same credentials. Expect `200`, an `access_token`, a `refresh_token`, `token_type: "bearer"`, `expires_in: 900`.
4. **Wrong password:** repeat step 3 with a bad password. Expect `401`, `error.code: "invalid_credentials"`.
5. **Nonexistent email:** repeat step 3 with an email that was never registered. Expect the exact same `401` body as step 4 — compare them side by side; they should be indistinguishable.
6. **Protected endpoint, no token:** `GET /api/v1/auth/me` with no `Authorization` header. Expect `401`.
7. **Protected endpoint, with token:** repeat step 6 with `Authorization: Bearer <access_token from step 3>`. Expect `200` with your account's `id`, `email`, `status`, `created_at`.
8. **Refresh:** `POST /api/v1/auth/refresh` with the `refresh_token` from step 3. Expect `200` with a *new* access and refresh token pair.
9. **Old refresh token rejected:** repeat step 8 with the *original* (now-rotated) refresh token from step 3. Expect `401` — proves rotation is real.
10. **Logout:** `POST /api/v1/auth/logout` with the refresh token from step 8. Expect `204`.
11. **Logout is idempotent:** repeat step 10 with the same (already-revoked) token. Expect `204` again, not an error.
12. **Sensitive-data check:** re-read every response body from steps 1–11 and confirm none of them contain anything resembling a password hash, a raw password, or the literal string `scrypt`.

**Failure interpretation:** if step 5's body differs from step 4's in any way (even a slightly different message), the anti-enumeration property is broken — this is a real security regression, not a cosmetic issue, and should block moving to Module 2 until fixed. If step 9 succeeds instead of failing, refresh token rotation isn't actually revoking old tokens — same severity.


---

## 6. AUTOMATED TESTING [FOR NSISONG]

`poetry run pytest` runs everything, Identity included, alongside Phase 1–3's suite — there's no separate test runner to remember.

- Just Identity: `poetry run pytest tests/unit/identity tests/integration/identity tests/api/identity`
- Just the domain layer (fast, no database, run this constantly while iterating): `poetry run pytest tests/unit/identity -v`
- Just the security assertions from Chunk 10: `poetry run pytest tests/api/identity/test_auth_security.py -v`
- Everything, exactly as CI/final-verification would: `poetry run pytest && poetry run ruff check . && poetry run mypy src && poetry run lint-imports`

Integration and API tests need `scripts/db_start.sh` running first (same as Phase 3) — unit tests don't.

---

## 7. FRONTEND API DOCUMENTATION [FOR NSISONG — copy into your Front End Doc as-is]

### POST /api/v1/auth/register
**Purpose:** Create a new account.
**Authentication:** none. **Authorization:** none.
**Request body:**
| Field | Type | Rules |
|---|---|---|
| `email` | string | valid email format, max 254 characters |
| `password` | string | 8–128 characters |

**Success response — 201:**
```
{ "id": "uuid", "email": "string", "status": "ACTIVE", "created_at": "ISO 8601 datetime" }
```
**Error responses:**
| Status | `error.code` | Meaning |
|---|---|---|
| 422 | `validation_error` | Malformed email or password out of length range |
| 409 | `identity_already_exists` | Email is already registered |

**Example request:** `{"email": "student@example.com", "password": "correcthorse123"}`
**Example response:** `{"id": "3f2b...", "email": "student@example.com", "status": "ACTIVE", "created_at": "2026-08-16T10:00:00Z"}`
**Frontend notes:** the response never contains a password or token — you still need to call `/auth/login` separately after registering.

---

### POST /api/v1/auth/login
**Purpose:** Authenticate and receive tokens.
**Authentication:** none. **Authorization:** none.
**Request body:** `email` (string), `password` (string) — both required, no format constraints enforced beyond "present."

**Success response — 200:**
```
{ "access_token": "string", "refresh_token": "string", "token_type": "bearer", "expires_in": 900 }
```
**Error responses:**
| Status | `error.code` | Meaning |
|---|---|---|
| 401 | `invalid_credentials` | Email/password didn't match — deliberately identical whether the email exists or not; don't build UI that tries to tell these apart |
| 403 | `account_suspended` / `account_disabled` | Credentials were correct; the account can't log in right now |

**Frontend notes:** store `access_token` in memory (not `localStorage`, given its short 15-minute life and the XSS exposure that pattern creates); store `refresh_token` more durably; use `expires_in` to know when to call `/auth/refresh` proactively rather than waiting for a 401.

---

### GET /api/v1/auth/me
**Purpose:** Get the currently authenticated account.
**Authentication:** required — `Authorization: Bearer <access_token>`. **Authorization:** none beyond being authenticated.

**Success response — 200:**
```
{ "id": "uuid", "email": "string", "status": "string", "created_at": "ISO 8601 datetime" }
```
**Error responses:**
| Status | `error.code` | Meaning |
|---|---|---|
| 401 | `invalid_credentials` | Missing, malformed, or expired access token |

**Frontend notes:** a 401 here means "call `/auth/refresh`, then retry" — a good place to centralize that retry logic once, rather than handling it per-screen.

---

### POST /api/v1/auth/refresh
**Purpose:** Exchange a refresh token for a new token pair.
**Authentication:** the `refresh_token` in the body is the credential — no `Authorization` header needed. **Authorization:** none.
**Request body:** `refresh_token` (string).

**Success response — 200:** same shape as `/auth/login`'s success response, with a **new** `refresh_token` — discard the old one, it no longer works.
**Error responses:**
| Status | `error.code` | Meaning |
|---|---|---|
| 401 | `invalid_credentials` | Token unknown, expired, or already used |

**Frontend notes:** a 401 here means the session is genuinely over — send the user back to login, don't retry.

---

### POST /api/v1/auth/logout
**Purpose:** Revoke a refresh token.
**Authentication:** the `refresh_token` in the body is the credential. **Authorization:** none.
**Request body:** `refresh_token` (string).

**Success response — 204,** no body. Always succeeds, even if the token was already revoked or unrecognized — safe to call more than once.
**Error responses:** none specific to this endpoint under normal use.
**Frontend notes:** call this on explicit user logout; also worth calling defensively on app uninstall/account-switch flows, since it can't fail in a way that breaks that flow.

---

## 8. MODULE DOCUMENTATION REQUIREMENTS [FOR YOU — GEMINI CLI, part of Chunk 11]

Write `docs/modules/identity.md`, following the checklist in `AI_instructions/09_DOCUMENTATION_RULES.md`. For Identity specifically, make sure it includes:

- **Purpose / Responsibilities / Non-responsibilities** — the "who is this account" framing from Section 1 above, and the explicit list of what Identity does *not* own (profile data, NIN/BVN, roles/permissions, contact phone numbers).
- **Domain model** — `UserAccount`, `EmailAddress`, `AccountStatus`, the three domain events, and the state-transition rules from Chunk 2.
- **Application** — all seven use cases, one paragraph each, referencing Section 4's exact steps rather than re-deriving them.
- **Ports** — the full inbound/outbound list from Chunk 4, as a table.
- **Adapters** — `SqlAlchemyIdentityRepository`, `ScryptPasswordHasher`, `JwtAuthenticationSessionAdapter`, one paragraph each.
- **Database** — both tables (`identity_accounts`, `identity_refresh_tokens`), their columns, and which migration introduced them.
- **APIs** — a pointer to Section 7 of this document rather than duplicating it.
- **Security** — the password hashing approach, the token lifetimes, the rotation/revocation behavior, and — explicitly — the ADR-020 rate-limiting gap, stated plainly as a known gap, not glossed over.
- **Events** — `UserRegistered`, `AccountDisabled`, `AccountReactivated`; note `UserAuthenticated` was deliberately not implemented (ADR-022) and why.
- **Testing** — how to run Identity's tests specifically (Section 6 above).
- **Known limitations** — password reset (ADR-017), email verification (ADR-018), no HTTP-exposed disable/reactivate (ADR-019), no rate limiting (ADR-020) — all four, explicitly, not buried.
- **Extension points** — where phone-based auth would plug in; where email verification would plug in; where a future Security module would hook in for `/auth/me`-style authorization on top of the authentication this module already provides.

---

## 9. AI STATE REQUIREMENTS [FOR YOU — GEMINI CLI, part of Chunk 11]

Update, at minimum:
- **`CURRENT_STATE.md`** — Identity module complete: registration, login, refresh, logout, `/auth/me` all working; no profile, verification, or authorization modules exist yet.
- **`PROGRESS.md`** — check off all eleven Identity chunks.
- **`COMPLETED_WORK.md`** — one line per chunk, same convention as Phase 1–3.
- **`ARCHITECTURE_STATE.md`** — Identity added as the first business module; note the new `adapters/security/` subfolder convention (Chunk 1) for future modules to reuse if relevant.
- **`DATABASE_STATE.md`** — the two new tables and their migration.
- **`API_STATE.md`** — the five new endpoints, in the same format as the existing `/health` entry.
- **`TEST_STATE.md`** — Identity's test counts by layer (unit/integration/api/architecture).
- **`DECISIONS.md`** — append ADR-014 through ADR-023 from Section 2 of this document.
- **`SESSION_HANDOFF.md`** — final entry: Identity complete, next authorized work is Module 2 (User/Profile), pending its specification.

