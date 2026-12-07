# CAMP MATCH — MODULE 04: UNIVERSITY & LOCATION
**Specification prepared by: Claude (Technical Specification Engineer)**
**For: Gemini CLI (Implementation Agent) and Nsisong**
**Source directive: Chief Engineer → Claude, University & Location Module handoff**

---

## HOW TO READ THIS DOCUMENT

Same conventions as the previous three module specs: **[FOR YOU — GEMINI CLI]** goes straight to Gemini, one chunk at a time; **[FOR NSISONG]** is for you. Standing Instructions live in `AI_instructions/`. Code stays minimal. This handoff asked for exactly ten numbered chunks (not lettered sections) as the required output — that structure is followed exactly below, with my usual surrounding sections (decisions, frontend docs, testing guides, checklist) kept for consistency with the first three modules.

---

## ARCHITECTURAL INTERPRETATION [FOR NSISONG]

This is the first module that owns no user-facing behavior at all — no accounts, no profiles, no permissions. It owns facts: which universities and campuses exist, and where they are. Everything else (Profile's eventual `university_id`, Housing's property locations, Search's proximity ranking) either references this module's IDs or asks it for coordinates — it never copies its data wholesale.

Worth being direct about up front: **this module has no live consumer yet either**, same honest position Security started from. Profile currently stores a free-text `university_name` (Module 2, ADR-029) specifically because this module didn't exist. It does now — but migrating Profile to use it is genuinely a separate, small piece of work, not something bundled into this handoff (more on that below). This module is being built correctly and completely on its own terms; wiring its first real consumer is a deliberate next step, not an afterthought here.

No contradictions were found with the existing foundation. Several design choices were mine to make.

### DECISIONS (ADR-044 … ADR-051) [FOR NSISONG]

Continuing the log from Phase 1–3 (001–013), Identity (014–023), Profile (024–034), Security (035–043).

| ADR | Decision | Why |
|---|---|---|
| 044 | **Only `Campus` carries coordinates.** `University` is pure institutional identity — name, type, status, region. One campus per university may be flagged `is_main_campus` | A university isn't physically "located" anywhere; its campuses are. Giving University its own coordinates alongside Campus's would create an immediate ambiguity — which one does "distance to this university" actually mean? `is_main_campus` resolves that for any consumer that wants a single default point without University needing a redundant coordinate field. |
| 045 | Name uniqueness is enforced via a stored, indexed `normalized_name` (trimmed, lowercased, whitespace-collapsed), computed in the application layer | Same pattern as Identity's email normalization (Module 1) — two records for "University of Calabar" and "university of  calabar" are the same institution, and the comparison needs to happen somewhere explicit and testable, not rely on a database function. |
| 046 | **No hard delete, anywhere** — lifecycle is `ACTIVE`/`INACTIVE` only. Deactivating a university does **not** cascade-write to its campuses' stored status. "Is this campus currently usable" is a query-time rule: both the campus *and* its parent university must be `ACTIVE` | The handoff explicitly warns against inventing destructive cascade behavior (Part 13). Silently flipping every campus's own status the moment its university is deactivated would destroy the historical fact of which campuses were independently active — computing the compound rule at query time preserves that fact while still keeping inactive institutions out of normal browsing. |
| 047 | Data ingestion is a **small CSV-import use case that calls the existing `CreateUniversity`/`CreateCampus` use cases underneath** — not a general ingestion pipeline, not wired to any geocoding or OpenStreetMap provider | Satisfies the handoff's own requirement that ingestion mechanisms exist (Part 3.8) without inventing infrastructure nothing currently demands (Part 35). If a real institutional dataset shows up later with a different shape, only the CSV adapter changes — the use cases underneath don't care where the data came from. |
| 048 | **No proximity/"nearby" query implemented** (Part 23) | Nothing consumes it yet — Search & Discovery, the module that would actually need it, doesn't exist. Building distance-radius querying now would be exactly the premature spatial infrastructure the handoff tells me to avoid. The port is shaped so adding this later is additive, not a redesign. |
| 049 | **One consolidated query port**, `UniversityLocationQueryPort`, instead of three separate ones | The handoff itself says not to blindly split into `UniversityQueryPort`/`CampusQueryPort`/`LocationQueryPort` if fewer coherent contracts serve the same consumers — and they do; nothing needs University and Campus queries to arrive through structurally different interfaces. |
| 050 | A new `UNIVERSITY_MANAGE` permission is added to **Security's existing static registry** — one value in `Permission`, one line in the role→permission mapping | This is exactly the extension recipe Module 3 documented for future modules to use (its Section 5) — the first time it's actually exercised by something other than Security itself. Not a special-case exception; it's the sanctioned path. |
| 051 | **Profile's free-text `university_name` is not migrated in this pass** | This module's query port is now ready for that migration, but changing Profile's schema and behavior is genuinely separate work from building University & Location — bundling it here would be exactly the "modify unrelated modules" the handoff and every prior one explicitly warns against. Flagged as the natural next small task, not silently done or silently ignored. |

**One item worth flagging for a decision, not just information:** ADR-051. Say the word if you'd like a short, standalone follow-up spec for migrating Profile to `university_id` — it's a small chunk (add the field, wire Profile's outbound port to this module the same way Security wired to Profile in Module 3, deprecate the free-text field), and this module unblocks it but doesn't do it.


---

## CHUNK 1 — CONTEXT & ARCHITECTURAL CONTRACT
**[FOR YOU — GEMINI CLI]**

**Objective:** Confirm the foundation before writing anything, and lay down the module's empty structure.

**Implementation instructions:**
1. Read `AI_instructions/00_START_HERE.md` onward, and `AI_state/CURRENT_STATE.md`, `ARCHITECTURE_STATE.md`, `DATABASE_STATE.md`, `API_STATE.md`.
2. Read `docs/modules/identity.md`, `docs/modules/profile.md`, `docs/modules/security.md`.
3. Inspect Security's `domain/value_objects.py` and `domain/policy.py` — confirm exactly how `Permission` and the role→permission mapping are structured, since Chunk 7 adds one new value there.
4. Inspect Profile's `student_profiles` table and note (for your own awareness only — you are not changing it) that `university_name` is currently free text. Do not modify Profile in any way in this module.
5. Confirm the shared-kernel `Page`/`PageRequest` primitives from Phase 2 (Chunk 2.5) — this module is their first real consumer.
6. Create the module's empty structure:
```
src/camp_match/modules/university_location/__init__.py
src/camp_match/modules/university_location/domain/__init__.py
src/camp_match/modules/university_location/domain/value_objects.py
src/camp_match/modules/university_location/domain/entities.py
src/camp_match/modules/university_location/application/__init__.py
src/camp_match/modules/university_location/application/errors.py
src/camp_match/modules/university_location/application/ports/__init__.py
src/camp_match/modules/university_location/application/ports/inbound.py
src/camp_match/modules/university_location/application/ports/outbound.py
src/camp_match/modules/university_location/application/use_cases/__init__.py
src/camp_match/modules/university_location/adapters/__init__.py
src/camp_match/modules/university_location/adapters/persistence/__init__.py
src/camp_match/modules/university_location/adapters/api/__init__.py
src/camp_match/modules/university_location/adapters/ingestion/__init__.py
tests/unit/university_location/__init__.py
tests/unit/university_location/domain/__init__.py
tests/unit/university_location/application/__init__.py
tests/integration/university_location/__init__.py
tests/api/university_location/__init__.py
```
`adapters/ingestion/` is a new subfolder name (this module's equivalent of the purpose-named subfolders in the previous two modules) — for the CSV-import adapter from Chunk 3/5.

**Acceptance criteria:** a short written report confirming steps 1–5; all files from step 6 importable.

---

## CHUNK 2 — DOMAIN MODEL
**[FOR YOU — GEMINI CLI]**

**Files to modify:** `domain/value_objects.py`, `domain/entities.py`.

**`value_objects.py`:**
- **`Coordinates`** — `latitude` (float, must be between -90 and 90 inclusive), `longitude` (float, must be between -180 and 180 inclusive) — raise `ValueError` at construction otherwise.
- **`InstitutionType`** (enum) — `UNIVERSITY`, `POLYTECHNIC`, `COLLEGE_OF_EDUCATION`, `OTHER`.
- **`InstitutionStatus`** (enum) — `ACTIVE`, `INACTIVE`. Shared by both `University` and `Campus`.
- A small normalization function, `normalize_name(raw: str) -> str` — trim, lowercase, collapse internal whitespace to single spaces. Used by both entities below and by the uniqueness checks in Chunk 3 — put it here once, don't duplicate it.

**`entities.py`:**
- **`University`** — `id` (shared-kernel `EntityId`), `official_name` (required, 1–200 characters), `normalized_name` (derived via `normalize_name`, not independently settable), `short_name` (optional), `institution_type` (`InstitutionType`), `status` (`InstitutionStatus`, defaults `ACTIVE`), `country` (defaults `"Nigeria"`), `state_region` (optional), `source`/`external_reference` (optional, per Part 16 — provenance metadata, never used as the canonical id), `created_at`/`updated_at`.
- **`Campus`** — `id` (`EntityId`), `university_id` (`EntityId`, permanent once set — no method exists to reassign a campus to a different university), `name` (required), `normalized_name` (derived, same rule as above), `coordinates` (`Coordinates`), `city`/`state_region` (optional, independently settable from the parent university's — a satellite campus can be in a different city), `is_main_campus` (bool, defaults `False`), `status` (`InstitutionStatus`), `source`/`external_reference` (optional), `created_at`/`updated_at`.

**Business rules to enforce here:** `id` and `university_id` (on Campus) are permanent. `normalized_name` is always derived, never set directly, so it can't drift out of sync with `official_name`/`name`. Give both entities an update method that only touches the fields being changed, same partial-update discipline as Profile.

**Tests you must write:** `tests/unit/university_location/domain/test_coordinates.py` (valid coordinates construct; latitude/longitude outside range each raise `ValueError`; boundary values ±90/±180 are valid, not rejected) and `tests/unit/university_location/domain/test_entities.py` (`normalized_name` derives correctly from mixed-case, extra-whitespace input for both entities; `id`/`university_id` have no way to change after construction).

**Acceptance criteria:** new tests pass; no import beyond stdlib + shared-kernel `EntityId`.

---

## CHUNK 3 — APPLICATION LAYER & USE CASES
**[FOR YOU — GEMINI CLI]**

**Files to create:** one file per use case under `application/use_cases/`: `create_university.py`, `update_university.py`, `get_university.py`, `list_universities.py`, `create_campus.py`, `update_campus.py`, `get_campus.py`, `list_campuses.py`, plus `bulk_import.py` (Part 15/ADR-047).

**Governing rule, same as every previous module:** transport-level checks (malformed UUID, missing field) are Pydantic's job in Chunk 6. This layer handles what Pydantic can't: uniqueness, the university-must-be-active-and-exist rule for campus creation, and the compound active/active rule for "list active" queries.

**`CreateUniversity` — steps:** normalize the name; check no university with that `normalized_name` exists (raise `UniversityAlreadyExists` if one does — and, same race-condition discipline as every prior module, translate a database unique-constraint violation into the same error rather than letting it leak raw); construct and persist the entity; log INFO (`"university_created"`, id, official name); return the response.

**`CreateCampus` — steps:** look up the parent university by `university_id`; if it doesn't exist, raise `UniversityNotFound`; if it exists but its status isn't `ACTIVE`, raise `InactiveInstitution` (you can't add a new campus to a deactivated institution); normalize the campus name and check uniqueness *within that university* (`UniversityAlreadyExists`'s campus counterpart is `CampusAlreadyExists`); construct `Coordinates` from the supplied latitude/longitude, letting an out-of-range value surface as `InvalidLocation`; persist; log INFO; return the response.

**`UpdateUniversity`/`UpdateCampus` — steps:** partial update, same discipline as every previous module's update use cases — look up, apply only supplied fields, re-derive `normalized_name` if the name changed, persist, log INFO with the field names that changed.

**`GetUniversity`/`GetCampus` (by id) — steps:** direct id lookup, **regardless of `ACTIVE`/`INACTIVE` status** — an existing reference to a specific id must keep resolving even if the institution was later deactivated; raise `UniversityNotFound`/`CampusNotFound` only if the id genuinely doesn't exist at all.

**`ListUniversities`/`ListCampuses` — steps:** paginated (use the shared-kernel `PageRequest`/`Page`), filterable by `state_region` and by a simple case-insensitive substring match on name (no ranking, no fuzzy search — Part 22 is explicit that this stays plain reference-data lookup). **Default to `status = ACTIVE` only** unless the caller explicitly asks to include inactive records. `ListCampuses` additionally enforces the compound rule from ADR-046: an "active" campus list excludes any campus whose *parent university* isn't also `ACTIVE`, even if the campus's own stored status is `ACTIVE` — implement this as a join condition in the repository (Chunk 5), not as a write that touches the campus's own status field.

**`BulkImport` (ADR-047) — steps:** accepts a file path to a CSV with columns for university and campus data (exact column names your choice — document them precisely in `docs/modules/university_location.md`, Chunk 9); for each row, calls `CreateUniversity`/`CreateCampus` exactly as already written above — do not duplicate their validation or uniqueness logic here. Rows that fail (duplicate, invalid coordinates) are skipped and collected into a report rather than aborting the whole import; log a WARNING per skipped row with the reason, and an INFO summary at the end (rows processed, created, skipped). This use case is invoked from a script/shell, **not** an HTTP endpoint — there is no `/import` route in Chunk 6.

**Tests you must write:** shared fakes under `tests/support/university_location_fakes.py`. Cover: university creation success and duplicate rejection; campus creation success, rejection for a nonexistent university, rejection for an inactive university, duplicate-within-university rejection, invalid-coordinate rejection; get-by-id resolving an inactive record; list defaulting to active-only and correctly excluding a campus whose university is inactive even though the campus's own status is active; bulk import processing a small in-memory list of rows with one duplicate, confirming the duplicate is skipped and reported, not fatal.

**Acceptance criteria:** new tests pass, all against fakes.


---

## CHUNK 4 — PORTS & CROSS-MODULE CONTRACTS
**[FOR YOU — GEMINI CLI]**

**Files to modify:** `application/ports/inbound.py`, `application/ports/outbound.py`.

**Inbound — two ports:**
- **The administrative surface** (backs Chunk 6's mutation endpoints): one method per use case from Chunk 3 — `CreateUniversity`, `UpdateUniversity`, `GetUniversity`, `ListUniversities`, `CreateCampus`, `UpdateCampus`, `GetCampus`, `ListCampuses` — same `Protocol`-with-`execute`-method, dataclass-request/response convention as every previous module.
- **`UniversityLocationQueryPort`** (ADR-049) — the actual public contract other modules consume: `get_university(university_id) -> UniversitySummary | None`, `get_campus(campus_id) -> CampusSummary | None`, `get_campus_location(campus_id) -> CampusLocation | None` (a lighter shape — just id, name, coordinates — for consumers that only need "where is this"), `list_campuses_for_university(university_id) -> list[CampusSummary]`. This can be implemented directly in terms of the `Get*`/`List*` use cases above rather than duplicated — your call how, document it in the Completion Report.

**Outbound:** `UniversityRepository`, `CampusRepository` — methods mirroring Chunk 3's needs (`add`, `get_by_id`, `get_by_normalized_name`, `update`, `list` with pagination/filter parameters). Reused, not redefined: shared-kernel `Clock`, `EntityId`, `PageRequest`, `Page`.

**This chunk is the module's real deliverable to the rest of the project** — `UniversityLocationQueryPort` is what Profile's eventual migration (ADR-051) and any future Housing/Search module will actually import.

**Acceptance criteria:** `poetry run mypy` clean; every method above exists with a matching signature.

---

## CHUNK 5 — DATABASE & REPOSITORIES
**[FOR YOU — GEMINI CLI]**

**Files to create:** `adapters/persistence/models.py`, `adapters/persistence/repository.py`, `adapters/ingestion/csv_importer.py`.

**`universities`**

| Column | Type | Notes |
|---|---|---|
| `id` | UUID | primary key |
| `official_name` | text | not null |
| `normalized_name` | text | not null, unique index |
| `short_name` | text | nullable |
| `institution_type` | text | not null, `CHECK` restricted to the enum's values |
| `status` | text | not null, `CHECK` restricted to `ACTIVE`/`INACTIVE`, default `ACTIVE` |
| `country` | text | not null, default `'Nigeria'` |
| `state_region` | text | nullable |
| `source`, `external_reference` | text | nullable |
| `created_at`/`updated_at` | timestamptz | server defaults |

**`campuses`**

| Column | Type | Notes |
|---|---|---|
| `id` | UUID | primary key |
| `university_id` | UUID | not null, **foreign key → `universities.id`** — a real FK is correct here, unlike the cross-module `identity_id` columns in Profile/Security, because Campus and University are two tables owned by the *same* module |
| `name` | text | not null |
| `normalized_name` | text | not null |
| `latitude`, `longitude` | `NUMERIC(9,6)` | not null — six decimal places (~11cm precision), plain numeric columns, no PostGIS (Part 23/ADR-048) |
| `city`, `state_region` | text | nullable |
| `is_main_campus` | boolean | not null, default `false` |
| `status` | text | not null, `CHECK` restricted, default `ACTIVE` |
| `source`, `external_reference` | text | nullable |
| `created_at`/`updated_at` | timestamptz | server defaults |

Unique constraint on `(university_id, normalized_name)`. **Partial unique index** on `university_id` where `is_main_campus = true` — enforces at most one main campus per university at the database level, not just in application code.

**Repositories:** translate unique-constraint violations into `UniversityAlreadyExists`/`CampusAlreadyExists`, same pattern as every previous module's repository. `CampusRepository.list` implements the compound active/active join rule from Chunk 3 when the caller asks for active-only.

**`csv_importer.py`:** reads a CSV at a given path (document your exact expected column names in `docs/modules/university_location.md`), yields rows, and is the only file in this module allowed to know a CSV is involved — `BulkImport` (Chunk 3) takes already-parsed row data, not a file path, keeping the use case itself format-agnostic.

**Migration:** `poetry run alembic revision --autogenerate -m "add universities and campuses tables"`, read before applying.

**Tests you must write:** `tests/integration/university_location/test_repositories.py` (marked `integration`) — covering add/get/update for both entities, the unique-name constraint (including the race-condition translation), the partial unique index on `is_main_campus` (assigning a second main campus to the same university should fail at the database level, not just be preventable by careful application code — test this by attempting to bypass the application layer and insert directly), and the active/active list-filtering rule.

**Acceptance criteria:** new tests pass against the local Termux Postgres; migration applies cleanly.

---

## CHUNK 6 — API / DTO / FASTAPI ADAPTERS
**[FOR YOU — GEMINI CLI]**

**Files to create:** `adapters/api/schemas.py`, `adapters/api/router.py`, `adapters/api/dependencies.py`.
**Files to modify:** `app.py` — mount the router.

**Eight endpoints, all under `/api/v1`:**

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/universities` | `university.manage` | create |
| GET | `/universities` | authenticated only | paginated list, active-only by default |
| GET | `/universities/{university_id}` | authenticated only | direct lookup, resolves regardless of status |
| PATCH | `/universities/{university_id}` | `university.manage` | partial update |
| POST | `/universities/{university_id}/campuses` | `university.manage` | create |
| GET | `/universities/{university_id}/campuses` | authenticated only | paginated list |
| GET | `/campuses/{campus_id}` | authenticated only | direct lookup |
| PATCH | `/campuses/{campus_id}` | `university.manage` | partial update |

No `DELETE` endpoints anywhere (ADR-046) — deactivation happens through `PATCH` with a status change.

**`schemas.py`:** Pydantic request/response models per the table above and Chunk 2's field list — same partial-update discipline as Profile (only supplied fields change on `PATCH`). List responses wrap the shared-kernel `Page` shape.

**Prohibition, same as every module before this one:** no business logic in `router.py`.

**Tests you must write:** placeholder only — the real API tests come together in Chunk 8.

**Acceptance criteria:** the app starts; each endpoint behaves as described when exercised manually (the Manual Testing Guide below has the exact steps).

---

## CHUNK 7 — SECURITY & AUTHORIZATION INTEGRATION
**[FOR YOU — GEMINI CLI]**

**Objective:** Add the one new permission this module needs, using Security's own documented extension recipe (Module 3, Section 5) — nothing more.

**Files to modify:** `modules/security/domain/value_objects.py` (add `UNIVERSITY_MANAGE` to the `Permission` enum, mapped to the string `university.manage`), `modules/security/domain/policy.py` (add one line: `ADMIN` → include `UNIVERSITY_MANAGE` in its granted set — decide, and document your reasoning in the Completion Report, whether `OPERATIONS` should also get it, given that role exists for exactly this kind of institutional/operational data management).

**Prohibition:** this chunk touches exactly those two lines in Security's files — nothing about `AuthorizeAction`, the persistence layer, or any other part of Security changes. If you find yourself editing anything else in `modules/security/`, stop; that's outside what this chunk asked for.

**Wire the four mutation endpoints from Chunk 6** to `Depends(require_permission(Permission.UNIVERSITY_MANAGE))`, imported from `modules.security.adapters.api.dependencies` — the same import path Identity's admin endpoints already use (Module 3, Chunk 10).

**Tests you must write:** extend `tests/api/university_location/` (created properly in Chunk 8) to cover: a caller with `university.manage` can create a university; a caller without it gets 403; an unauthenticated request gets 401 before any of this module's own logic runs. Also add one line to Security's own `tests/unit/security/domain/test_policy.py` confirming `UNIVERSITY_MANAGE` is now in `ADMIN`'s granted set — a two-line addition to an existing test file, not a new one.

**Acceptance criteria:** new tests pass; Security's and Identity's full suites are unaffected apart from the one new assertion above.


---

## CHUNK 8 — TESTING
**[FOR YOU — GEMINI CLI]**

**Files to create:** `tests/api/university_location/test_university_flow.py`, `tests/api/university_location/test_authorization.py`; extend the import-linter contract list.

**`test_university_flow.py`:** create a university → create two campuses under it, one flagged `is_main_campus` → confirm listing campuses for that university returns both → deactivate the university via `PATCH` → confirm a **direct** `GET` on either campus still resolves (ADR-046) → confirm the campus **list** for that university now returns empty by default (the compound active/active rule) → confirm passing an explicit "include inactive" flag on the list surfaces them again. Also: creating a campus under a nonexistent university returns 404; under an inactive one returns 422 `inactive_institution`; duplicate university name returns 409; out-of-range coordinates return 422 `invalid_location`; attempting to flag a second campus as `is_main_campus` for the same university fails.

**`test_authorization.py`:** covered in Chunk 7 — consolidate those tests here rather than leaving them scattered.

**Extend import-linter:** `camp_match.modules.university_location.domain` and `.application` must not import `fastapi` or `sqlalchemy`; nothing outside the module may import its `adapters.persistence` or `adapters.ingestion` directly — only `application.ports` and `adapters.api.dependencies` (if this module ends up exposing any) are the sanctioned import surface for consumers.

**Run everything:** `poetry run pytest`, `poetry run ruff check .`, `poetry run mypy src`, `poetry run lint-imports` — the whole project, all four modules and the foundation, green.

**Independent testability note (Part 34):** everything in this module is testable right now with no missing dependency — unlike Security's ownership-check path, there's no "waiting on a future module" gap to document here. Say so explicitly in `docs/modules/university_location.md` rather than leaving it unstated.

**Acceptance criteria:** every scenario above passes.

---

## CHUNK 9 — DOCUMENTATION & AI STATE
**[FOR YOU — GEMINI CLI]**

See "Module Documentation Requirements" and "AI State Requirements" below for exactly what to write. Set `AI_state/CURRENT_TASK.md` to "University & Location complete. Awaiting Module 5 specification from Claude — note Profile's `university_name` migration (ADR-051) is unblocked but not yet scheduled."

---

## CHUNK 10 — FINAL VERIFICATION / DEFINITION OF DONE
**[FOR YOU — GEMINI CLI]**

Confirm every item in the Completion Checklist below is genuinely true — not "probably true" — before reporting this module complete. Run the full project suite one final time from a clean state.


---

## FRONTEND DOCUMENTATION [FOR NSISONG — copy into your Front End Doc]

### GET /api/v1/universities
**Purpose:** Browse/search the university directory.
**Authentication:** required. **Authorization:** none beyond authentication.
**Query parameters:** `state_region` (optional filter), `search` (optional case-insensitive name match), `include_inactive` (optional, default false), `page`, `page_size`.
**Success response — 200:** `{ "items": [...], "total", "page", "page_size" }`, each item `{ "id", "official_name", "short_name", "institution_type", "status", "state_region" }`.

### GET /api/v1/universities/{university_id}
**Success response — 200:** full university record. **Errors:** 404 `university_not_found`.

### POST /api/v1/universities
**Authorization:** `university.manage`.
**Request body:** `official_name` (required), `short_name`, `institution_type`, `state_region`, `country` (all optional except `official_name`/`institution_type`).
**Success — 201.** **Errors:** 409 `university_already_exists`; 422 for malformed input.

### PATCH /api/v1/universities/{university_id}
**Authorization:** `university.manage`. Any subset of the create fields, plus `status`.
**Success — 200.** **Errors:** 404; 422.

### GET /api/v1/universities/{university_id}/campuses
**Query parameters:** `include_inactive`, `page`, `page_size`.
**Success — 200:** paginated list, `{ "id", "name", "latitude", "longitude", "city", "state_region", "is_main_campus", "status" }` per item.

### POST /api/v1/universities/{university_id}/campuses
**Authorization:** `university.manage`.
**Request body:** `name` (required), `latitude`, `longitude` (required), `city`, `state_region`, `is_main_campus` (optional).
**Success — 201.** **Errors:** 404 `university_not_found`; 422 `inactive_institution`; 409 `campus_already_exists`; 422 `invalid_location`.

### GET /api/v1/campuses/{campus_id}
**Success — 200:** full campus record, resolves regardless of active status. **Errors:** 404 `campus_not_found`.

### PATCH /api/v1/campuses/{campus_id}
**Authorization:** `university.manage`. Any subset of the create fields, plus `status`.
**Frontend notes for the whole module:** treat this as slow-changing reference data — a good candidate for client-side caching between sessions, since it changes rarely. `include_inactive` defaults to false everywhere; you have to ask for deactivated records on purpose.

---

## MANUAL TESTING GUIDE [FOR NSISONG]

**Preconditions:** `scripts/db_start.sh` running; the app running; a logged-in account with `university.manage` (same one-liner approach as Security's guide — assign the role directly, there's no self-service path).

1. **Create a university:** `POST /api/v1/universities` with an `official_name`. Expect `201`.
2. **Duplicate rejection:** repeat with the same name (even in different casing/spacing). Expect `409`.
3. **Add two campuses:** `POST /api/v1/universities/{id}/campuses` twice, one with `is_main_campus: true`.
4. **Second main campus rejected:** try marking the second campus `is_main_campus: true` too via `PATCH`. Expect it to fail — this is the database-level guarantee from Chunk 5, not just an application check.
5. **List campuses:** `GET /api/v1/universities/{id}/campuses`. Expect both.
6. **Deactivate the university:** `PATCH /api/v1/universities/{id}` with `status: "INACTIVE"`.
7. **Direct lookup still works:** `GET /api/v1/campuses/{either campus id}`. Expect `200` — existing references don't break.
8. **List now empty:** repeat step 5. Expect an empty list by default.
9. **Include inactive:** repeat step 5 with `include_inactive=true`. Expect both campuses again.
10. **Authorization check:** repeat step 1 using a token with no `university.manage` permission. Expect `403`. Repeat with no token at all. Expect `401`.

**Failure interpretation:** if step 4 succeeds, the partial unique index isn't actually enforced at the database level — application-only enforcement is fragile against future code paths that bypass the use case, so this should block sign-off until fixed. If step 7 fails, deactivation is destroying references rather than just hiding them from lists, which is exactly what ADR-046 was written to prevent.

---

## AUTOMATED TESTING GUIDE [FOR NSISONG]

- Just this module: `poetry run pytest tests/unit/university_location tests/integration/university_location tests/api/university_location`
- Domain only (fast, no database): `poetry run pytest tests/unit/university_location -v`
- Full verification: `poetry run pytest && poetry run ruff check . && poetry run mypy src && poetry run lint-imports`
- After this module specifically, re-run Security's suite in isolation (`poetry run pytest tests/unit/security tests/integration/security tests/api/security`) and confirm it's unchanged apart from the one new policy assertion — Chunk 7 touched Security's files, and this is how you'd notice if it broke anything it shouldn't have.


---

## MODULE DOCUMENTATION REQUIREMENTS [FOR YOU — GEMINI CLI, part of Chunk 9]

Write `docs/modules/university_location.md` per `AI_instructions/09_DOCUMENTATION_RULES.md`. Cover, specifically for this module: purpose/ownership/non-ownership (Section 3/6 of the original handoff, condensed); the domain model (University, Campus, Coordinates, both enums, the normalization rule); all ten use cases; `UniversityLocationQueryPort`'s exact contract, since that's what future consumers read first; both tables and the partial unique index; the CSV import format (exact column names, chosen by you in Chunk 5); the API surface (point to the Frontend Documentation above rather than duplicating it); the compound active/active query rule, explained clearly enough that nobody "fixes" it into a cascading write later; known limitations (no proximity/nearby query, no HTTP-exposed bulk import, Profile's migration not yet done); extension points (exactly where a `find_nearby` method would go on the query port; exactly what Profile's migration would need from this module).

## AI STATE REQUIREMENTS [FOR YOU — GEMINI CLI, part of Chunk 9]

Update `CURRENT_STATE.md`, `PROGRESS.md`, `COMPLETED_WORK.md`, `ARCHITECTURE_STATE.md`, `DATABASE_STATE.md`, `API_STATE.md`, `TEST_STATE.md`, `DECISIONS.md` (append ADR-044–051), `SESSION_HANDOFF.md` — same convention as every previous module. `ARCHITECTURE_STATE.md` should note this is the first module with no live cross-module consumer at completion time, and that Security now has a fourth permission.

---

## COMPLETION CHECKLIST [FOR NSISONG]

- [ ] University and campus CRUD (minus delete) works, including partial updates.
- [ ] Duplicate names — for a university, and for a campus within the same university — are rejected, including under the race-condition path.
- [ ] Only one campus per university can be flagged `is_main_campus`, enforced at the database level.
- [ ] Invalid coordinates are rejected at creation and update.
- [ ] A campus can't be created under a nonexistent or inactive university.
- [ ] Deactivating a university hides its campuses from *list* queries without breaking *direct* lookups by id.
- [ ] `university.manage` gates every mutation endpoint; read endpoints only require authentication.
- [ ] CSV bulk import works against a small sample file, skips and reports bad rows rather than aborting.
- [ ] No cross-module database access in either direction.
- [ ] Unit, integration, API, and architecture tests all pass — this module's and every previous one's, together.
- [ ] `docs/modules/university_location.md` exists and covers everything above.
- [ ] All `AI_state/` files are updated, including the new permission in Security's own state.
- [ ] Known limitations (no nearby-query, no HTTP bulk import, Profile migration pending) are documented, not silently left implicit.

