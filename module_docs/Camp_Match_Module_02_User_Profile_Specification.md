# CAMP MATCH — MODULE 02: USER & PROFILE
**Specification prepared by: Claude (Technical Specification Engineer)**
**For: Gemini CLI (Implementation Agent) and Nsisong**
**Source directive: Chief Engineer → Claude, User & Profile Module handoff**

---

## HOW TO READ THIS DOCUMENT

Same conventions as before: **[FOR YOU — GEMINI CLI]** sections go straight to Gemini, one chunk at a time; **[FOR NSISONG]** sections are for you. Standing Instructions already live in `AI_instructions/` and aren't repeated here. Code is kept minimal — tables and precise, numbered prose instead — same as the Identity document.

This document follows the exact PART A–H structure the Chief Engineer's handoff asked for.

---

## PART A — ARCHITECTURAL INTERPRETATION [FOR NSISONG]

Identity answers "who is this authenticated account." Profile answers "what do we know about this person, and what kind of person are they" — Student or House Scout. A profile can't exist without an identity behind it, but the two are separate aggregates in separate tables, connected only through an explicit port — never a shared table, never a foreign key into each other's schema (more on that below).

The module owns: the core profile record (name, bio, contact info, avatar), and two role-specific extensions (Student details, Scout details). It does not own: authentication, verification (NIN/BVN), roles/permissions, property listings, university/location data, or the roommate-matching algorithm itself — Profile stores the raw preferences that matching will *use*, it doesn't compute compatibility.

No contradictions were found with the existing foundation or with Identity. A number of things were genuinely left for me to decide — see below.

### DECISIONS (ADR-024 … ADR-034) [FOR NSISONG]

Continuing the log from Phase 1–3 (001–013) and Identity (014–023).

| ADR | Decision | Why |
|---|---|---|
| 024 | Role data lives in **extension tables** — a core `profiles` table plus a separate `student_profiles` and `scout_profiles` table, one-to-one, only the matching one populated | Avoids the "one giant User object with fields for every role" anti-pattern the handoff itself warns against (Part 10), without reaching for a generic polymorphism library either. Each role's table can grow independently. |
| 025 | `profile_type` is fixed at creation and never changes; **one profile per identity** for this MVP | A Student becoming a Scout (or having both) is a real product decision with real implications (verification, trust) that nothing in this handoff asks me to solve yet. Simpler to say "one identity, one profile, one type" now and revisit deliberately later than to build flexibility nobody's asked for. |
| 026 | **No automatic profile creation** when Identity publishes `UserRegistered`. The client calls `POST /profiles` explicitly, after registration | Keeps Identity genuinely decoupled from Profile (it doesn't need to guess a new account's role), and matches how onboarding actually works in most apps — pick your role, then fill in details — rather than silently creating an empty profile the user didn't ask for yet. |
| 027 | **No database foreign key** from `profiles.identity_id` into Identity's table — enforced with a unique index only. Existence and status are checked through the `IdentityProvider` port, not the schema | A hard cross-module FK is fine today, but it's exactly the kind of thing that snaps the moment Identity is ever extracted to its own service with its own database. The whole point of the ports-and-adapters approach is to not need a schema-level fix on that day. |
| 028 | `IdentityProvider` (Profile's outbound port to Identity) is implemented as an **in-process adapter that calls Identity's `GetIdentityById` use case directly** — not HTTP-to-itself, not a peek at Identity's repository | This is the reusable pattern for every future cross-module dependency in this monolith: call the other module's public inbound port as a plain object, nothing fancier, until there's an actual reason (a real network boundary) to do otherwise. |
| 029 | **No `UniversityProvider` port is defined yet.** `university_name` is a free-text field on the Student extension for now | The handoff asks me to "define the dependency contract without coupling to its future implementation" — but a port with zero real implementation and zero real consumer is the "meaningless interface" and "speculative infrastructure" the same handoff warns against elsewhere (Parts 14, 46). Free text ships something usable today; the field gets replaced with a real `university_id` + port the day University & Location exists. Documented as an explicit extension point, not a silent gap. |
| 030 | Authorization is handled at **two tiers, on purpose.** Profile enforces plain self-ownership itself — structurally, not as a permission check (see Part B). Anything beyond "is this your own profile" — admin overrides, moderation access, role-based policy — is deferred to Security & Authorization, with no placeholder port defined for it yet, same reasoning as ADR-029 | Building a real `AuthorizationPort` with nothing behind it and nothing calling it would be speculative infrastructure. The one authorization property Profile actually needs right now (you can't touch someone else's profile) doesn't need a policy engine to enforce — see the structural design in Part B. |
| 031 | `get_current_identity_id` — the FastAPI dependency that turns a Bearer token into an identity id — is **moved out of Identity's own `adapters/api/` and into a new shared `platform/security/authentication.py`** | Every module's API layer needs "who is the authenticated caller," not just Identity's. Leaving it inside Identity's module folder would force Profile (and everything after it) to import from inside another module's private adapters — exactly what the handoff prohibits. This is a small, explicitly-scoped exception to "don't touch other modules," permitted under the handoff's own Part 39 carve-out for connecting to an interface that should already have been shared. Identity's own router is updated to import from the new shared location too, so there's exactly one copy, not two. |
| 032 | `profile_completion_percentage` is **computed on every read, never stored** | Always correct, no migration needed if the completeness formula ever changes, negligible cost to compute from fields already in hand. |
| 033 | `GET /profiles/{id}` (viewing someone else's profile) requires being logged in, but no further authorization check. Privacy is enforced by **which fields the response DTO includes**, not a runtime permission decision | There's no product reason yet to restrict who can view a public profile among logged-in users. The private fields (phone number, preferences) simply never enter the public response shape — a whole category of bug (forgetting a permission check) becomes structurally impossible instead of just tested-for. |
| 034 | Only `ProfileCreated` is published as a domain event. `ProfileUpdated` / `StudentPreferencesUpdated` / `ScoutProfileUpdated` are **not** implemented yet | Same reasoning as Identity's ADR-022 — an event with no subscriber is noise, not architecture. The day Search & Discovery or Notification needs to react to a profile change, adding that event is a small, isolated addition. |

**Two things worth your attention specifically:** ADR-031 is the one place this spec reaches into Identity's files — small, mechanical, and explained above, not a redesign of anything Identity does. And ADR-029/030 both decline to build a port the handoff technically asked for, in favor of not building infrastructure with nothing behind it yet — flagging both explicitly rather than quietly picking one reading of the handoff over the other.


---

## PART B — IMPLEMENTATION SPECIFICATION FOR THE CODING MODEL
**[FOR YOU — GEMINI CLI]**

This part fixes the target design — what you're building. Part C tells you how to build it, chunk by chunk. Read this part fully before starting Chunk 1.

### Domain model

**`Profile`** (entity) — `id` (reuse the shared-kernel `EntityId`, do not invent a new identifier type), `identity_id` (also an `EntityId` — a plain reference value, never a loaded Identity object), `profile_type` (`ProfileType` enum: `STUDENT`, `SCOUT` — fixed at construction, no method exists to change it afterward), `display_name` (required, 1–100 characters after trimming), `bio` (optional, up to 500 characters), `phone_number` (optional, light validation — digits and an optional leading `+`, 7–15 digits), `avatar_url` (optional — just a string; this module does not handle image upload, only stores a URL a future media capability would supply), `created_at`, `updated_at`, and exactly one of `student_details` (`StudentProfileDetails`) or `scout_details` (`ScoutProfileDetails`) populated, matching `profile_type` — never both, never neither. Enforce that pairing as a constructor invariant.

**`StudentProfileDetails`** (value object, all fields optional) — `university_name`, `department`, `budget_min_naira`, `budget_max_naira` (non-negative integers; if both are set, `budget_min_naira` must be ≤ `budget_max_naira` — raise `ValueError` at construction otherwise), `preferred_accommodation_type` (`AccommodationTypePreference`), `cleanliness_preference` (`CleanlinessPreference`), `sleep_schedule` (`SleepSchedule`). Immutable — an update produces a new instance, never mutates in place.

**`ScoutProfileDetails`** (value object, all fields optional except `availability_status`) — `business_name`, `business_description`, `years_active` (non-negative integer if set), `availability_status` (`ScoutAvailabilityStatus`, defaults to `ACTIVE`). Immutable, same as above.

**Enums:** `ProfileType` (`STUDENT`, `SCOUT`); `AccommodationTypePreference` (`SELF_CONTAINED`, `SHARED_ROOM`, `HOSTEL`, `NO_PREFERENCE`); `CleanlinessPreference` (`VERY_TIDY`, `MODERATE`, `RELAXED`); `SleepSchedule` (`EARLY_BIRD`, `NIGHT_OWL`, `FLEXIBLE`); `ScoutAvailabilityStatus` (`ACTIVE`, `PAUSED`).

**Business rules to enforce in the domain layer, not later:** `profile_type` and `identity_id` are permanent once set. A profile always has role-specific details matching its type, never a mismatch. The budget-range invariant above. One profile per identity is a *repository/database*-level rule (next section), not a domain-level one — the domain has no way to know about other profiles.

**Domain event:** `ProfileCreated` (extends the shared-kernel `DomainEvent`), carrying `profile_id`, `identity_id`, `profile_type`.

### Ports

**Inbound** (one per use case — six, not the Chief Engineer's full suggested list; see the consolidation note below):

| Port | Purpose |
|---|---|
| `CreateProfile` | First-time profile creation for the calling identity |
| `GetCurrentUserProfile` | Full profile for `/me` |
| `GetPublicProfile` | Public-safe view of any profile by its own id |
| `UpdateProfile` | Partial update of core fields |
| `UpdateStudentProfile` | Partial update of Student-specific fields |
| `UpdateScoutProfile` | Partial update of Scout-specific fields |

The handoff's suggested "Get Profile" and "Get Current User Profile" are the same operation once you notice `/me` just supplies the caller's own id — consolidated into `GetCurrentUserProfile`, and a second, genuinely different port, `GetPublicProfile`, covers viewing someone else's.

**Outbound:**
- **`ProfileRepository`** — `add(profile) -> None`, `get_by_identity_id(identity_id) -> Profile | None`, `get_by_id(profile_id) -> Profile | None`, `update_core(profile) -> None`, `update_student_extension(profile) -> None`, `update_scout_extension(profile) -> None`.
- **`IdentityProvider`** — one method, `get_identity(identity_id) -> IdentitySummary | None`, where `IdentitySummary` carries `id`, `email`, `status` — the same shape Identity's own `GetIdentityById` already returns, just re-declared here as Profile's own outbound contract so Profile doesn't depend on Identity's port module directly (see Chunk 6 for why that distinction matters).

Reused directly from the shared kernel, not redefined: `Clock`, `EventBus`, `UnitOfWork`.

### Database

Two new tables owned by this module, plus one extension-per-role pattern:

**`profiles`**

| Column | Type | Notes |
|---|---|---|
| `id` | UUID | primary key |
| `identity_id` | UUID | not null, **unique index, no foreign key** (ADR-027) |
| `profile_type` | text | not null, `CHECK` restricted to `STUDENT`/`SCOUT` |
| `display_name` | text | not null |
| `bio` | text | nullable |
| `phone_number` | text | nullable |
| `avatar_url` | text | nullable |
| `created_at` / `updated_at` | timestamptz | server-generated defaults, per `07_DATABASE_RULES.md` |

**`student_profiles`** (one row per Student profile, `profile_id` is both primary key and foreign key)

| Column | Type | Notes |
|---|---|---|
| `profile_id` | UUID | primary key, foreign key → `profiles.id` (fine here — same module, same aggregate) |
| `university_name`, `department` | text | nullable |
| `budget_min_naira`, `budget_max_naira` | integer | nullable |
| `preferred_accommodation_type` | text | nullable, `CHECK` restricted to the enum's values |
| `cleanliness_preference` | text | nullable, `CHECK` restricted |
| `sleep_schedule` | text | nullable, `CHECK` restricted |

**`scout_profiles`** (one row per Scout profile)

| Column | Type | Notes |
|---|---|---|
| `profile_id` | UUID | primary key, foreign key → `profiles.id` |
| `business_name`, `business_description` | text | nullable |
| `years_active` | integer | nullable |
| `availability_status` | text | not null, `CHECK` restricted to `ACTIVE`/`PAUSED`, default `ACTIVE` |

### API endpoints

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/v1/profiles` | required | creates the caller's profile |
| GET | `/api/v1/profiles/me` | required | caller's own full profile |
| PATCH | `/api/v1/profiles/me` | required | update core fields |
| PATCH | `/api/v1/profiles/me/student` | required | update Student fields — 422 if caller isn't a Student |
| PATCH | `/api/v1/profiles/me/scout` | required | update Scout fields — 422 if caller isn't a Scout |
| GET | `/api/v1/profiles/{profile_id}` | required | public-safe view of any profile |

PATCH, not PUT, on every update — these are all partial updates (only the fields present in the request body change), and PATCH is the correct verb for that.

### Errors

Same pattern as Identity — each extends a shared-kernel `ApplicationError` category, and Identity's existing platform-level error-to-HTTP mapping (its Chunk 8) already handles all of these; nothing new needs to be added there.

| Error | Extends | `code` |
|---|---|---|
| `ProfileNotFound` | `NotFoundError` | `profile_not_found` |
| `ProfileAlreadyExists` | `ConflictError` | `profile_already_exists` |
| `InvalidProfileData` | `ValidationError` | `invalid_profile_data` |
| `UnsupportedProfileType` | `ValidationError` | `unsupported_profile_type` |
| `UnauthorizedProfileAccess` | `ForbiddenError` | `unauthorized_profile_access` |
| `InvalidProfileState` | `ValidationError` | `invalid_profile_state` |

Honest note, same spirit as Identity's `InvalidAuthenticationRequest`: because every `/me` operation looks itself up by the caller's own `identity_id` and never accepts a different target, there is no code path in this initial implementation that actually raises `UnauthorizedProfileAccess` — cross-user modification is structurally impossible rather than checked-for-and-rejected. It's kept in the taxonomy for forward compatibility (an eventual admin-override path) and documented as currently unused.


---

## PART C — CHUNKED CODING INSTRUCTIONS

### CHUNK 1 — Inspect Existing Foundation
**[FOR YOU — GEMINI CLI]**

**Objective:** Understand what already exists before changing anything. No code in this chunk.

**Implementation instructions:**
1. Read `AI_instructions/00_START_HERE.md` through `11_DEFINITION_OF_DONE.md`.
2. Read `AI_state/CURRENT_STATE.md`, `ARCHITECTURE_STATE.md`, `DATABASE_STATE.md`, `API_STATE.md`.
3. Read `docs/modules/identity.md`.
4. Inspect Identity's actual code: `application/ports/inbound.py` (specifically `GetIdentityById`'s exact request/response shape), `adapters/api/dependencies.py` (specifically `get_current_identity_id` — you're about to relocate this in Chunk 6, so confirm exactly what it currently does), and `shared_kernel/` in full.
5. Report back: confirm `GetIdentityById`'s response shape matches what Part B above assumes (`id`, `email`, `status`); confirm where `get_current_identity_id` currently lives and what it depends on; note anything that doesn't match this document's assumptions before proceeding.

**Acceptance criteria:** a short written report covering the four things in step 5. No files created or modified.

---

### CHUNK 2 — Module Scaffolding
**[FOR YOU — GEMINI CLI]**

**Objective:** Empty folder structure, same pattern as Identity's Chunk 1.

**Files to create:**
```
src/camp_match/modules/profile/__init__.py
src/camp_match/modules/profile/domain/__init__.py
src/camp_match/modules/profile/domain/value_objects.py
src/camp_match/modules/profile/domain/entities.py
src/camp_match/modules/profile/domain/events.py
src/camp_match/modules/profile/application/__init__.py
src/camp_match/modules/profile/application/errors.py
src/camp_match/modules/profile/application/ports/__init__.py
src/camp_match/modules/profile/application/ports/inbound.py
src/camp_match/modules/profile/application/ports/outbound.py
src/camp_match/modules/profile/application/use_cases/__init__.py
src/camp_match/modules/profile/adapters/__init__.py
src/camp_match/modules/profile/adapters/persistence/__init__.py
src/camp_match/modules/profile/adapters/identity/__init__.py
src/camp_match/modules/profile/adapters/api/__init__.py
src/camp_match/platform/security/__init__.py
tests/unit/profile/__init__.py
tests/unit/profile/domain/__init__.py
tests/unit/profile/application/__init__.py
tests/integration/profile/__init__.py
tests/api/profile/__init__.py
```
Note `adapters/identity/` — a new, purpose-named subfolder (this module's equivalent of Identity's `adapters/security/`) for the in-process adapter that talks to Identity. Add a line to `AI_instructions/03_MODULE_RULES.md` noting this as another available, optional subfolder name for any module that integrates with another module's port this way.

**Acceptance criteria:** all files importable with no errors.

---

### CHUNK 3 — Domain Layer
**[FOR YOU — GEMINI CLI]**

**Objective:** `Profile`, its two extension value objects, the enums, and the `ProfileCreated` event — as specified in Part B. Zero framework dependencies.

**Files to modify:** `domain/value_objects.py`, `domain/entities.py`, `domain/events.py`.

**Follow Part B's domain model section exactly** — field names, types, and validation rules as written there. A few implementation notes beyond what's already specified:
- `Profile`'s constructor should accept either `student_details` or `scout_details` (not both, not neither) and derive `profile_type` from which one was supplied, rather than accepting `profile_type` as a separate parameter that could disagree with the details provided — this makes the "type always matches details" invariant impossible to violate by construction, rather than something to check afterward.
- Give `Profile` a method for applying a core-field update (accepting only the fields being changed) and a method for replacing its `student_details`/`scout_details` wholesale with a new value object instance — used by the update use cases in Chunk 7.

**Dependencies you may use:** shared-kernel `EntityId`, shared-kernel `DomainEvent`, Python stdlib. Nothing else.

**Tests you must write:** `tests/unit/profile/domain/test_profile.py` (a Student profile can't be constructed with `scout_details`, and vice versa; core-field update only changes the fields provided; `profile_type`/`identity_id` have no way to be changed after construction) and `tests/unit/profile/domain/test_value_objects.py` (a `StudentProfileDetails` with `budget_min_naira` greater than `budget_max_naira` raises `ValueError`; equal min/max is allowed; either field alone with the other unset is allowed).

**Acceptance criteria:** new tests pass; no import outside the allowed list.

---

### CHUNK 4 — Application Errors
**[FOR YOU — GEMINI CLI]**

**Objective:** The six errors from Part B's table.

**Files to modify:** `application/errors.py`.

**No changes needed to `shared_kernel/` this time** — the `code` attribute Identity added to the base `ApplicationError` class already covers what this chunk needs.

**Tests you must write:** `tests/unit/profile/application/test_errors.py` — mirroring Identity's equivalent test: each error is an instance of its stated shared-kernel parent, each carries the exact `code` from Part B's table.

**Acceptance criteria:** new tests pass.

---

### CHUNK 5 — Ports
**[FOR YOU — GEMINI CLI]**

**Objective:** Fix the exact contracts from Part B — inbound and outbound — as `Protocol`s and dataclasses, same style as Identity's Chunk 4. No implementation.

**Files to modify:** `application/ports/inbound.py`, `application/ports/outbound.py`.

Use plain `@dataclass` request/response types for every inbound port, same reasoning as Identity (keeps use cases callable from anything, not just HTTP). Give every inbound port a single `execute` method, same naming convention as Identity.

**Request/response fields, inferred directly from Part B's use case list and database design** — for each inbound port, the request carries whatever the caller supplies (the authenticated `identity_id` for the `/me`-scoped ones, plus a `profile_id` for `GetPublicProfile`, plus whichever fields each update accepts as optional), and the response carries the full or public profile shape as appropriate. Build these fields directly from Part B's domain model and database tables — don't ask for further clarification here; if a field's presence or optionality is genuinely unclear from Part B, treat it as optional and note the assumption in your Completion Report rather than stopping.

**Acceptance criteria:** `poetry run mypy` clean on both files; every port and dataclass from Part B's tables exists.

---

### CHUNK 6 — Identity Integration
**[FOR YOU — GEMINI CLI]**

**Objective:** The one place this module reaches toward another module — done narrowly, on purpose. Two separate pieces of work, both in this chunk because both are "how Profile talks to Identity."

**Part one — the `IdentityProvider` adapter:**

**Files to create:** `adapters/identity/identity_provider.py`.

Implement Profile's `IdentityProvider` port (Chunk 5) as `InProcessIdentityProvider`, constructed with a reference to Identity's own `GetIdentityById` use case instance (obtained the same way any other dependency is composed — via the FastAPI dependency wiring, Chunk 9). Its `get_identity` method calls that use case and maps the result into Profile's own `IdentitySummary` shape; if Identity's use case raises `IdentityNotFound`, return `None` rather than letting that exception type — which belongs to Identity's error taxonomy, not Profile's — leak into Profile's application layer.

**Prohibition:** this file may import Identity's **application/ports** module (that's the public contract) but must never import anything from `modules.identity.adapters` or `modules.identity.domain` — those are Identity's private internals.

**Part two — promoting `get_current_identity_id` (ADR-031):**

**Files to create:** `platform/security/authentication.py`.
**Files to modify:** move the function's logic here from wherever Chunk 1's inspection found it inside Identity's `adapters/api/dependencies.py`; update Identity's own `adapters/api/router.py` (and `dependencies.py`) to import it from the new shared location instead of defining it locally; update `AI_instructions/08_API_RULES.md` to note that authenticated-caller extraction is a platform-level dependency, not something each module redefines.

**Prohibition:** do not change what this function actually does — same header parsing, same call to `AuthenticationSessionPort.decode_access_token`, same error behavior. This is a location change, not a rewrite. Confirm Identity's own existing tests for `/auth/me` still pass unmodified after the move — if they don't, you've changed behavior, not just location, and that's not what this chunk asked for.

**Tests you must write:** `tests/unit/profile/adapters/test_identity_provider.py` — using a fake `GetIdentityById` use case, confirms a found identity maps correctly and a not-found one returns `None` rather than raising. Re-run Identity's full existing test suite and confirm nothing broke from the relocation in part two.

**Acceptance criteria:** new test passes; `poetry run pytest tests/unit/identity tests/integration/identity tests/api/identity` (Identity's full suite) is unaffected — same pass/fail results as before this chunk.

---

### CHUNK 7 — Use Cases
**[FOR YOU — GEMINI CLI]**

**Objective:** The six use cases, built against the ports from Chunks 5–6, testable with fakes — no real database yet.

**Files to create:** one file per use case under `application/use_cases/`.

**Same governing rule as Identity:** Pydantic (Chunk 9) handles transport-level validation (is a string present, within a length range). This chunk handles what Pydantic can't: uniqueness, cross-module checks, state/type matching, and the budget/invariant rules already enforced inside the domain value objects themselves (which this layer triggers by constructing them, not by re-implementing their checks).

**`CreateProfile` — steps:**
1. Call `IdentityProvider.get_identity` for the caller's `identity_id`. If it returns `None`, or the returned status isn't `ACTIVE`, raise `UnauthorizedProfileAccess` and log at WARNING (`"profile_creation_blocked"`, reason, identity id) — this is the defense-in-depth check described in Part A/ADR-028: a short-lived access token could in principle outlive an account being disabled within its own window, and this closes that gap for the one action (creating something new) where it's cheap to check.
2. Check no profile already exists for this `identity_id` via the repository. If one does, raise `ProfileAlreadyExists`.
3. Construct the `Profile` entity with empty (all-fields-unset) role-specific details matching the requested `profile_type`.
4. Persist via `add`, inside a `UnitOfWork`. Same race-condition handling as Identity's registration: if the database's unique constraint on `identity_id` rejects the insert anyway, translate that into `ProfileAlreadyExists` rather than letting a raw database error escape.
5. Publish `ProfileCreated` (`occurred_at` from `Clock`).
6. Log INFO: `"profile_created"`, identity id, profile id, profile type.
7. Return the response DTO.

**`GetCurrentUserProfile` — steps:** look up by the caller's `identity_id`; if none exists, raise `ProfileNotFound` (the frontend's signal to show onboarding, not an error state to alarm the user about); compute `profile_completion_percentage` (see below); return the full response DTO, including whichever of `student_details`/`scout_details` applies.

**Profile completeness, precisely:** count the optional core fields (`bio`, `phone_number`, `avatar_url`) plus the optional role-specific fields for whichever type this profile is, and return the percentage that are non-null. `display_name` doesn't count toward the denominator — it's required, so it's always complete.

**`GetPublicProfile` — steps:** look up by `profile_id` (not by any identity — this is someone else's profile); if not found, raise `ProfileNotFound`; log at INFO (`"public_profile_viewed"`, the viewer's identity id, the viewed profile id — a cheap, useful signal for later without building anything to react to it yet); return the public response shape (core fields minus `phone_number`, plus `business_name`/`business_description` if the profile is a Scout, nothing extra if it's a Student).

**`UpdateProfile` — steps:** look up by the caller's own `identity_id` (never by a supplied target — this is what makes cross-user modification structurally impossible, per ADR-030/Part B); if none exists, raise `ProfileNotFound`; apply only the fields present in the request to the entity; persist via `update_core`; log INFO (`"profile_updated"`, identity id, profile id, and the **names** of the fields that changed — not their values); return the updated full response DTO.

**`UpdateStudentProfile` / `UpdateScoutProfile` — steps (mirror each other):** look up by the caller's own `identity_id`; if none exists, `ProfileNotFound`; if `profile_type` doesn't match which use case this is, raise `UnsupportedProfileType` and log at WARNING (a Scout hitting the Student endpoint or vice versa is either a frontend bug or someone probing — worth a log line either way); otherwise construct a new details value object with the provided fields merged over the existing ones (this is where the budget-range invariant, if violated, surfaces as a `ValueError` from the value object — catch it here and re-raise as `InvalidProfileData`); persist via the matching `update_*_extension` method; log INFO with changed field names; return the updated full response DTO.

**Tests you must write:** shared fakes under `tests/support/profile_fakes.py` (an in-memory `ProfileRepository`, a fake `IdentityProvider` returning canned identities). Cover: creation success, duplicate rejection, creation blocked by a non-active identity; get-current success and not-found; get-public success, not-found, and confirm the returned object genuinely has no `phone_number` field populated even when the underlying profile has one; core update changing only the supplied fields; student/scout update success, wrong-type rejection, and the budget-invariant violation surfacing as `InvalidProfileData`.

**Acceptance criteria:** new tests pass, all against fakes — no real database, no real Identity module code executed (only the fake `IdentityProvider`).

---

### CHUNK 8 — Persistence Adapter
**[FOR YOU — GEMINI CLI]**

**Objective:** The real, three-table implementation of `ProfileRepository`.

**Files to create:** `adapters/persistence/models.py`, `adapters/persistence/repository.py`.

Build the three tables exactly as specified in Part B, inheriting the shared `Base`, using the project's established naming convention (nothing to name manually). `SqlAlchemyProfileRepository` implements every method on the port: `add` inserts into `profiles` and the matching extension table together, inside the same transaction, translating a unique-constraint violation on `identity_id` into `ProfileAlreadyExists` (same pattern as Identity's Chunk 6); `get_by_identity_id`/`get_by_id` join the core table with whichever extension table applies and reconstruct the full `Profile` entity, never returning the ORM rows themselves outside this file; `update_core` and the two `update_*_extension` methods persist their respective slice of the aggregate.

**Migration:** `poetry run alembic revision --autogenerate -m "add profile tables"`, read it before applying.

**Prohibition:** nothing outside `adapters/persistence/` in this module imports SQLAlchemy.

**Tests you must write:** `tests/integration/profile/test_profile_repository.py` (marked `integration`, using the `db_session` fixture) — add-then-retrieve for both a Student and a Scout profile, by both `identity_id` and `id`; retrieving a nonexistent one returns `None`; adding a second profile for an already-used `identity_id` raises `ProfileAlreadyExists`; each update method persists correctly and is reflected on the next read.

**Acceptance criteria:** new tests pass against the local Termux Postgres; `poetry run alembic upgrade head` applies cleanly; `poetry run lint-imports` still clean.

---

### CHUNK 9 — API Layer
**[FOR YOU — GEMINI CLI]**

**Objective:** Wire everything to the six HTTP endpoints from Part B.

**Files to create:** `adapters/api/schemas.py`, `adapters/api/router.py`, `adapters/api/dependencies.py`.
**Files to modify:** `app.py` — mount the new router under `/api/v1/profiles`.

**`schemas.py`:** Pydantic request/response models per Part B's endpoint table and field lists. Every update request schema makes every field optional (partial-update semantics — a field simply absent from the JSON body means "don't touch this," which is different from an explicit `null`; decide and document in your Completion Report whether you're treating an explicit `null` the same as absent, or as "clear this field" — either is defensible, but be consistent and state which you picked). The public response schema is built with its own, smaller field set — never by taking the full response schema and hiding fields at serialization time, which is easy to get wrong; make it a structurally separate model instead.

**`dependencies.py`:** composition functions for the six use cases, following the same `Depends`-at-the-composition-boundary pattern as Identity. Import `get_current_identity_id` from its new shared home (`platform/security/authentication.py`, Chunk 6) — this file does not define its own copy.

**`router.py`:** six thin endpoints per Part B's table — parse Pydantic request → build the application dataclass request → call the use case → build the Pydantic response → return. No business logic here; if you're about to write a conditional about `profile_type` or ownership in this file, that belongs in a use case instead.

**Tests you must write:** placeholder only (`tests/api/profile/__init__.py` exists) — the real API tests come together in Chunk 10.

**Acceptance criteria:** `poetry run uvicorn camp_match.main:app --reload` starts; each of the six endpoints behaves as described when exercised manually (Part E has the exact steps).

---

### CHUNK 10 — Testing & Verification
**[FOR YOU — GEMINI CLI]**

**Objective:** Prove the whole module works together, plus the specific security/architecture properties this module is supposed to guarantee structurally.

**Files to create:** `tests/api/profile/test_profile_flow.py`, `tests/api/profile/test_profile_security.py`; extend the import-linter contract list.

**`test_profile_flow.py`:** a full journey through real HTTP calls, using Identity's endpoints to actually register/login a test account first (this module's tests are the first ones in the project that legitimately span two modules — that's expected, not a boundary violation, since it's happening at the test level through public HTTP endpoints, not by one module's code importing another's internals): register → login → create a Student profile → get `/me` and confirm the fields match → update core fields → update Student fields → confirm both are reflected in `/me` → create a second test account, register/login it, and use it to `GET` the first account's public profile by id → confirm the public view is correct. Also: creating a second profile for the same identity returns 409; calling the Scout update endpoint with a Student account returns 422; requesting `/me` before creating any profile returns 404.

**`test_profile_security.py`:** register/login a Student account, confirm `phone_number` never appears anywhere in the response body from `GET /profiles/{id}` (the public endpoint) even though it's present in `/me`'s response for the same account; confirm a Scout's `business_name`/`business_description` **do** appear in their public view; confirm every profile endpoint rejects a request with no `Authorization` header at all with a 401, before any profile-specific logic runs.

**Extend the import-linter contracts:** `camp_match.modules.profile.domain` and `.application` must not import `fastapi` or `sqlalchemy`; nothing outside `camp_match.modules.profile` may import `camp_match.modules.profile.adapters`; `camp_match.modules.profile.adapters.identity` may import `camp_match.modules.identity.application.ports` but not `camp_match.modules.identity.adapters` or `camp_match.modules.identity.domain` (this is the one contract worth testing by deliberately violating it once, the same way Chunk 2.6 of the foundational spec asked you to: temporarily import something forbidden, confirm `lint-imports` catches it, then remove the line).

**Run everything together:** `poetry run pytest`, `poetry run ruff check .`, `poetry run mypy src`, `poetry run lint-imports` — the full project suite, Identity and Profile and the foundation, all green.

**Acceptance criteria:** every test above passes; the deliberate-violation check for the new cross-module contract genuinely fails before you remove the violating line, proving the contract is real and not just present in the config file unchecked.


---

### CHUNK 11 — Documentation & AI State Update
**[FOR YOU — GEMINI CLI]**

**Objective:** Write the module documentation, update `AI_state/`, confirm the Definition of Done.

See Part G below for exactly what `docs/modules/profile.md` must cover, and Part H for the completion checklist to verify against before reporting this module done.

**Files to modify:** all the `AI_state/` files listed in Part G's "AI state" note.

**Acceptance criteria:** every item in Part H is true; `AI_state/CURRENT_TASK.md` is set to "User & Profile complete. Awaiting Module 3 specification from Claude."


---

## PART D — FRONT END DOCUMENTATION [FOR NSISONG — copy into your Front End Doc as-is]

### POST /api/v1/profiles
**Purpose:** Create the caller's profile (one-time, per account).
**Authentication:** required (Bearer). **Authorization:** none beyond being authenticated.
**Request body:**
| Field | Type | Rules |
|---|---|---|
| `profile_type` | string | `"STUDENT"` or `"SCOUT"` |
| `display_name` | string | 1–100 characters |
| `bio` | string | optional, max 500 characters |
| `phone_number` | string | optional |
| `avatar_url` | string | optional |

**Success response — 201:** `{ "id", "identity_id", "profile_type", "display_name", "bio", "phone_number", "avatar_url", "profile_completion_percentage", "created_at", "updated_at" }`
**Errors:** 409 `profile_already_exists`; 403 `unauthorized_profile_access` (account isn't active); 422 for malformed input.
**Frontend notes:** call this once, right after the user picks Student or House Scout during onboarding — there's no auto-created profile from registration alone.

### GET /api/v1/profiles/me
**Purpose:** The caller's own full profile.
**Authentication:** required. **Authorization:** none beyond authentication (this is always your own data).
**Success response — 200:** same shape as registration's response, plus a nested `student_details` or `scout_details` object (only one present, matching `profile_type`).
**Errors:** 404 `profile_not_found` — treat this as "show onboarding," not an error state.

### PATCH /api/v1/profiles/me
**Purpose:** Update core fields.
**Request body:** any subset of `display_name`, `bio`, `phone_number`, `avatar_url` — omit anything you're not changing.
**Success response — 200:** the updated full profile, same shape as `GET /me`.
**Errors:** 404 `profile_not_found`; 422 for malformed input.

### PATCH /api/v1/profiles/me/student
**Purpose:** Update Student-specific fields.
**Request body:** any subset of `university_name`, `department`, `budget_min_naira`, `budget_max_naira`, `preferred_accommodation_type`, `cleanliness_preference`, `sleep_schedule`.
**Success response — 200:** the updated full profile.
**Errors:** 404 `profile_not_found`; 422 `unsupported_profile_type` if the account is a Scout; 422 `invalid_profile_data` if the budget range is inverted.

### PATCH /api/v1/profiles/me/scout
**Purpose:** Update Scout-specific fields.
**Request body:** any subset of `business_name`, `business_description`, `years_active`, `availability_status`.
**Success response — 200:** the updated full profile.
**Errors:** 404 `profile_not_found`; 422 `unsupported_profile_type` if the account is a Student.

### GET /api/v1/profiles/{profile_id}
**Purpose:** View someone else's public profile.
**Authentication:** required. **Authorization:** none — any logged-in user may view any profile.
**Success response — 200:** `{ "id", "profile_type", "display_name", "bio", "avatar_url" }`, plus `business_name`/`business_description` if `profile_type` is `"SCOUT"`. Never includes `phone_number`, `identity_id`, or any preference fields, for either role.
**Errors:** 404 `profile_not_found`.
**Frontend notes:** this is the endpoint for browsing/viewing another user's profile card — don't call `GET /me`-shaped logic against another user's id, it isn't the same endpoint and won't return private fields even if you try.

---

## PART E — HUMAN MANUAL TESTING GUIDE [FOR NSISONG]

**Preconditions:** `scripts/db_start.sh` running; the app running; you have two test accounts' worth of patience (one Student, one Scout) to prove the cross-account view works.

1. **Register + login** two accounts via Identity's existing endpoints (`/api/v1/auth/register`, `/api/v1/auth/login`) — call them Account A and Account B. Keep both access tokens handy.
2. **Create A's profile:** `POST /api/v1/profiles` as Account A, `profile_type: "STUDENT"`, a display name. Expect `201`.
3. **Duplicate creation:** repeat step 2 as Account A. Expect `409`.
4. **Get A's own profile:** `GET /api/v1/profiles/me` as Account A. Expect `200`, `student_details` present, `scout_details` absent/null.
5. **Update A's core fields:** `PATCH /api/v1/profiles/me` as Account A with a `bio`. Confirm it shows up on a repeat of step 4, and `profile_completion_percentage` went up.
6. **Update A's Student fields:** `PATCH /api/v1/profiles/me/student` as Account A with a budget range. Confirm it's reflected in step 4's response.
7. **Wrong-role rejection:** `PATCH /api/v1/profiles/me/scout` as Account A (who is a Student). Expect `422`.
8. **Create B's profile as a Scout:** `POST /api/v1/profiles` as Account B, `profile_type: "SCOUT"`, a display name, then `PATCH /api/v1/profiles/me/scout` with a `business_name`.
9. **Cross-account public view:** `GET /api/v1/profiles/{A's profile id}` as Account B. Expect `200`, A's `display_name`/`bio`/`avatar_url`, and confirm `phone_number` is genuinely absent from the response, not just empty.
10. **Reverse the view:** `GET /api/v1/profiles/{B's profile id}` as Account A. Expect B's `business_name` to be present in this public view (Scouts show business info publicly; Students don't show preferences publicly).
11. **No-profile case:** register a third account, login, and call `GET /api/v1/profiles/me` before ever creating a profile. Expect `404`.
12. **Unauthenticated case:** call any of the six endpoints with no `Authorization` header. Expect `401` on every one of them.

**Failure interpretation:** if step 9's response contains `phone_number` in any form, that's a real privacy leak, not a cosmetic bug — treat it as blocking, same severity as the anti-enumeration check in Identity's manual guide. If step 7 succeeds instead of rejecting, the role boundary isn't actually enforced server-side and the frontend's own restriction is the only thing stopping a Student from writing Scout data — also blocking.

---

## PART F — AUTOMATED TEST GUIDE [FOR NSISONG]

Same runner as always — `poetry run pytest` covers Profile alongside Identity and the foundation.

- Just Profile: `poetry run pytest tests/unit/profile tests/integration/profile tests/api/profile`
- Just the domain layer (fast, no database): `poetry run pytest tests/unit/profile -v`
- The cross-module security checks specifically: `poetry run pytest tests/api/profile/test_profile_security.py -v`
- Full verification, exactly as Chunk 10 runs it: `poetry run pytest && poetry run ruff check . && poetry run mypy src && poetry run lint-imports`
- **After this module specifically**, also re-run Identity's own suite in isolation (`poetry run pytest tests/unit/identity tests/integration/identity tests/api/identity`) and confirm it's unchanged from before — Chunk 6 moved a file out of Identity, and this is how you'd notice if that move broke something it shouldn't have.

Integration and API tests need `scripts/db_start.sh` running; unit tests don't.

---

## PART G — MODULE DOCUMENTATION REQUIREMENTS [FOR YOU — GEMINI CLI, part of Chunk 11]

Write `docs/modules/profile.md` per `AI_instructions/09_DOCUMENTATION_RULES.md`'s checklist. For this module specifically, make sure it covers:

- **Purpose / responsibilities / non-responsibilities** — the Identity-vs-Profile framing from Part A, and the explicit non-list (no auth, no verification, no roles/permissions, no listings, no matching algorithm).
- **Domain model** — `Profile`, both extension value objects, all five enums, the invariants from Part B/Chunk 3.
- **Application** — all six use cases, referencing Chunk 7's exact steps rather than re-deriving them.
- **Ports** — the full table from Part B.
- **Adapters** — `SqlAlchemyProfileRepository`, `InProcessIdentityProvider`, and a note that `get_current_identity_id` now lives in `platform/security/` and is shared project-wide (point future module authors there).
- **Database** — all three tables, and a note that `profiles.identity_id` deliberately has no foreign key (ADR-027), so a future reader doesn't "fix" that by adding one.
- **APIs** — pointer to Part D rather than duplicating it.
- **Security** — the structural self-ownership design (Part B/ADR-030), and explicitly, the deferred items: no `UniversityProvider` (ADR-029), no formal `AuthorizationPort` beyond self-ownership (ADR-030) — both named as real gaps for whoever builds Security & Authorization or University & Location to pick up, not hidden.
- **Events** — `ProfileCreated` only; the three deferred events from ADR-034, named.
- **Testing** — how to run Profile's tests (Part F).
- **Known limitations** — free-text university (no validation against a real university list yet), no image upload (avatar is just a URL), one profile per identity, no way to change `profile_type` once set.
- **Extension points** — precisely where a `university_id` + `UniversityProvider` would replace `university_name`; where a real `AuthorizationPort` would plug in above the existing self-ownership check; where `ProfileUpdated`-style events would be added the day a subscriber exists.
- **AI state note:** update `CURRENT_STATE.md`, `PROGRESS.md`, `COMPLETED_WORK.md`, `ARCHITECTURE_STATE.md` (including the `platform/security/` addition and the `adapters/identity/` convention), `DATABASE_STATE.md`, `API_STATE.md`, `TEST_STATE.md`, `DECISIONS.md` (append ADR-024–034), `SESSION_HANDOFF.md` — same convention as Identity's Chunk 11.

---

## PART H — COMPLETION CHECKLIST [FOR NSISONG]

- [ ] Profile can be created for an authenticated identity, and only once per identity.
- [ ] `/me` retrieval and both core and role-specific updates work.
- [ ] A Student can't write Scout fields and vice versa (422, verified manually).
- [ ] Cross-user modification is impossible by design, not just by a check — confirmed by reading Chunk 7's use cases, which never accept a target identity other than the caller's own.
- [ ] Public profile view excludes `phone_number` and preferences for both roles, verified in both an automated test and manual step 9.
- [ ] `profiles.identity_id` has a unique index and no foreign key (confirmed by inspection or `\d profiles` in `psql`).
- [ ] `IdentityProvider` calls Identity only through its public port — no import of Identity's adapters or domain from anywhere in Profile.
- [ ] `get_current_identity_id` lives in `platform/security/`, and Identity's own routes use that shared copy — not a duplicate.
- [ ] No business logic in `router.py`.
- [ ] No ORM model exposed directly through any DTO.
- [ ] Unit, integration, API, and architecture tests all pass — Profile's and Identity's, together.
- [ ] `docs/modules/profile.md` exists and covers every item in Part G.
- [ ] All `AI_state/` files listed in Part G are updated.
- [ ] Known limitations (university free text, no image upload, single profile per identity, immutable `profile_type`) are documented, not silently left implicit.

