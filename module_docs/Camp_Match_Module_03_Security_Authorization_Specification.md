# CAMP MATCH — MODULE 03: SECURITY & AUTHORIZATION
**Specification prepared by: Claude (Technical Specification Engineer)**
**For: Gemini CLI (Implementation Agent) and Nsisong**
**Source directive: Chief Engineer → Claude, Security & Authorization Module handoff**

---

## HOW TO READ THIS DOCUMENT

Same conventions as the previous two module specs: **[FOR YOU — GEMINI CLI]** goes straight to Gemini, one chunk at a time; **[FOR NSISONG]** is for you. Standing Instructions already live in `AI_instructions/`. Code stays minimal — tables and precise prose instead, same discipline as before. This document follows the exact 11-section structure this handoff asked for (numbered, not lettered, since that's what this Chief Engineer specified).

---

## 1. ARCHITECTURAL INTERPRETATION [FOR NSISONG]

Identity answers "who are you." Profile answers "what belongs to you." Security answers a genuinely different question: "are you allowed to do this, to this thing." It's the first module in this project that doesn't own a slice of user-facing data at all — it owns a *decision procedure*, consumed by everything else.

One honest thing worth saying up front: **neither Identity nor Profile currently has an authorization gap that needs filling.** Profile already enforces "you can only touch your own profile" structurally (Module 2's design never lets a `/me` operation target anyone but the caller), and its public-view endpoint deliberately needs no further authorization (Module 2, ADR-030/033). So this module is being built exactly the way the handoff frames it — ahead of its real consumers (Housing, Booking, Messaging), to establish the boundary before those modules need it, not to patch an existing hole. The one place it *does* have an immediate, real job: Identity's `DisableAccount`/`ReactivateAccount` use cases were built in Module 1 and deliberately left unexposed over HTTP because there was no legitimate, authorized caller yet (Module 1, ADR-019). Security is exactly the missing piece that makes exposing them safe — see Sections 4 and 5.

No contradictions were found with the existing foundation. Several genuine design choices were mine to make — see below.

### DECISIONS (ADR-035 … ADR-043) [FOR NSISONG]

Continuing the log from Phase 1–3 (001–013), Identity (014–023), Profile (024–034).

| ADR | Decision | Why |
|---|---|---|
| 035 | `STUDENT`/`SCOUT` roles are **derived live from Profile's `profile_type`**, via a `ProfileProvider` port — never stored or duplicated inside Security. `ADMIN`/`OPERATIONS` are genuinely Security-owned and persisted, since nothing else can supply them | The handoff itself warns against maintaining role information independently in multiple modules without a synchronization strategy (Part U). The cleanest way to have no synchronization problem is to not duplicate the data at all — Security asks Profile the same way it would ask any other module for a fact it doesn't own. |
| 036 | Permissions, and the role→permission mapping, are **static, code-defined** — no `permissions` or `role_permissions` tables. The only persisted table is per-identity role *assignment*, for `ADMIN`/`OPERATIONS` specifically | Nothing about this MVP's permission set is dynamic yet — no admin UI exists to edit permissions at runtime, and building one now would be exactly the "unnecessarily complicated policy database" the handoff warns against (Part Y). Assignment of privileged roles is the one genuinely dynamic fact, so that's the one thing that gets a table. |
| 037 | The only concrete permission implemented is **`admin.users.manage`** | It's the one permission with a real, current consumer (see ADR-039). Inventing `listing.create`, `booking.cancel`, etc. now, with no Housing or Booking module to attach them to, would be exactly the speculative permission-building the handoff explicitly tells me not to do (Part I). |
| 038 | Identity's and Profile's **existing endpoints are not retrofitted** to call Security | Restated from the interpretation above — there's no real gap in either to fill, and rewriting already-shipped, already-correct code to manufacture a demonstration would be unrelated refactoring, which every one of these handoffs has told the coding model not to do. |
| 039 | The two new admin endpoints (disable / reactivate a user account) are added to **Identity's own router**, protected by Security's `require_permission` dependency. Security ships with **zero HTTP endpoints of its own** for this MVP | Identity already owns the use cases, the aggregate, and the domain rules for account lifecycle — it was only ever missing a safe way to expose them. Security's job is to supply that safety, not to own account lifecycle itself. This matches Part Z's own suggested framing almost exactly: no direct frontend-facing Security endpoints are required; authorization is enforced internally by backend APIs. |
| 040 | `authorize()` **never accepts a caller-constructed principal or role list as trusted input** — only a raw `identity_id`. It resolves roles itself, from its own authoritative sources, on every single call | This closes off an entire class of bug before it can exist: nothing anywhere in the codebase can construct a fake elevated-privilege principal and hand it to the authorization check, because the check doesn't trust anything handed to it except an identity. |
| 041 | `ADMIN` **bypasses ownership matching** on ownership-scoped checks — an admin can act on a resource they don't personally own | A deliberate, named policy choice (moderation/support staff need to act on other people's resources), not an oversight. Documented plainly so nobody mistakes it for a bug later. |
| 042 | The **ownership-check path has no live HTTP consumer yet** — it's implemented and unit-tested against a synthetic example permission, since no resource-owning module (Housing, Booking, Messaging) exists to exercise it for real | Same honesty standard as Identity's unused `InvalidAuthenticationRequest` and Profile's unused `UnauthorizedProfileAccess` — the capability is real and tested, the end-to-end proof waits for its first real consumer. |
| 043 | `get_current_principal` and `require_permission` live inside **Security's own module** (`modules/security/adapters/api/`) — not `platform/security/`, unlike Module 2's `get_current_identity_id` | That earlier promotion was warranted because token-decoding is genuinely generic, no-module-specific-knowledge logic. Principal resolution here depends on Security's own ports and persistence — it's module-specific composition. Other modules are meant to import it directly from here; that's not a boundary violation, it's the sanctioned public contract (Section 5). |

**One item worth your attention specifically:** ADR-041. An admin being able to act on anyone's resources is a real, meaningful privilege, and it's implemented from day one even though nothing consumes it yet. Worth being deliberate later about who actually gets the `ADMIN` role assigned, given there's no self-service path to it and, for now, assignment happens by hand (Section 4, Chunk 8).


---

## 2. DESIGN SPECIFICATION
**[FOR YOU — GEMINI CLI]**

This section fixes the target design. Section 4 tells you how to build it, chunk by chunk. Read this fully before Chunk 1.

### Domain model

**`Role`** (enum) — `STUDENT`, `SCOUT`, `ADMIN`, `OPERATIONS`. `STUDENT`/`SCOUT` are never assigned or stored by this module — they only ever appear as the *result* of asking Profile what type a given identity's profile is. `ADMIN`/`OPERATIONS` are the only roles this module actually assigns and stores.

**`Permission`** (enum, deliberately small right now) — `ADMIN_USERS_MANAGE`, mapped to the string `admin.users.manage`. Every permission is declared here, never as a raw string scattered through route code — this is the centralized registry the handoff asks for (Part I). Adding a permission for a future module means adding one line here plus one line to the role→permission mapping below, nothing else.

**Role → permission mapping** (static, code-defined, not a database table — ADR-036): `ADMIN` → `{ADMIN_USERS_MANAGE}`. `OPERATIONS`, `STUDENT`, `SCOUT` currently map to an empty permission set — they exist as roles because the handoff and the domain call for them, but nothing in this MVP grants them a permission yet. That's expected, not a bug to "fix" by inventing one.

**`Principal`** (value object) — `identity_id` (`EntityId`), `roles` (a frozen set of `Role`). Constructed only by the application layer's own role-resolution logic (Chunk 8) — nothing else in the codebase should be able to construct one with roles it didn't actually resolve (ADR-040).

**`AuthorizationOutcome`** (enum) — `ALLOWED`, `DENIED`, `UNAUTHENTICATED`, `INVALID_CONTEXT`. Four genuinely different things, per the handoff's own insistence (Part O) that these not collapse into one generic result.

**`AuthorizationDecision`** (value object) — `outcome` (`AuthorizationOutcome`), `reason` (a short human-readable string, safe to put in a log line, not necessarily safe to put verbatim in an API response — see Chunk 4's error mapping for what the API boundary actually returns).

**The ownership rule, stated precisely, since it's the one piece of real logic in this whole domain layer:** a permission is either *role-scoped* (granted purely by having the right role — `admin.users.manage` is this kind) or *ownership-scoped* (granted only when the requesting identity matches a supplied resource owner, unless the requester is `ADMIN`, which bypasses this check per ADR-041). Which kind a given permission is, is a property of the permission itself, declared alongside it in the same static registry — not something the caller decides per-call.

### Ports

**Inbound** — one port, one method: **`AuthorizationService`** — `authorize(identity_id: EntityId, permission: Permission, resource_owner_id: EntityId | None = None) -> AuthorizationDecision`. That's the entire public surface other modules' *application layers* need to know about.

**Outbound:**
- **`RoleRepository`** — `get_assigned_roles(identity_id) -> frozenset[Role]` (returns only `ADMIN`/`OPERATIONS`-type assignments — never resolves `STUDENT`/`SCOUT`, which never appear here at all), `assign_role(identity_id, role) -> None`, `revoke_role(identity_id, role) -> None`. The latter two exist because the domain needs them to be meaningful, even though nothing calls them via HTTP yet (Section 4, Chunk 8 covers exactly how assignment happens for now).
- **`ProfileProvider`** — one method, `get_profile_type(identity_id) -> "StudentOrScout" | None` (returns `None`, not an error, when no profile exists yet — a perfectly normal state for a freshly registered account, per Module 2's own design).

Reused directly, not redefined: shared-kernel `Clock`, `EntityId`.

### Database

One new table, `security_user_roles` — deliberately the only one (ADR-036):

| Column | Type | Notes |
|---|---|---|
| `id` | UUID | primary key |
| `identity_id` | UUID | not null, **no foreign key** into Identity's table, same reasoning as Profile's `identity_id` column (Module 2, ADR-027) — a unique-together constraint with `role` below is what actually matters here |
| `role` | text | not null, `CHECK` restricted to `ADMIN`/`OPERATIONS` only — `STUDENT`/`SCOUT` are structurally never written here |
| `assigned_at` | timestamptz | server-generated default |

Unique constraint on `(identity_id, role)` — an identity can't be assigned the same role twice.

### Errors

| Error | Extends | `code` | Current status |
|---|---|---|---|
| `Unauthenticated` | `UnauthorizedError` | `unauthenticated` | Reserved — in the normal HTTP flow, Identity's existing token dependency already rejects an unauthenticated request before Security's own code runs. Kept for a future direct (non-HTTP) caller of `authorize()`. |
| `Forbidden` | `ForbiddenError` | `forbidden` | The live, real 403 path — raised by `require_permission` on a `DENIED` outcome. |
| `UnknownPermission` | `ValidationError` | `unknown_permission` | Raised if something references a permission not in the static registry — a programming-error guard, not something a well-formed request should ever trigger. |
| `InvalidAuthorizationContext` | `ValidationError` | `invalid_authorization_context` | Raised when an ownership-scoped permission is checked with no `resource_owner_id` supplied at all. |
| `RoleNotFound` | `NotFoundError` | `role_not_found` | Reserved for role-assignment operations (Chunk 8) referencing a role value that isn't valid — limited use in this pass, same honesty note as Identity's `InvalidAuthenticationRequest`. |
| `PolicyViolation` | `ForbiddenError` | `policy_violation` | Reserved as a future, more specific subtype of `Forbidden` (e.g. "quota exceeded," "delegation expired") — not independently triggered yet; `Forbidden` covers the one real denial path for now. |

No new platform-level error mapping needed — Identity's Chunk 8 (project-wide `ApplicationError` → HTTP translation) already covers every category above.


---

## 3. IMPLEMENTATION INSTRUCTIONS FOR THE CODING MODEL
**[FOR YOU — GEMINI CLI]**

Most operating rules already live in `AI_instructions/` and apply here unchanged — inspect before you build, don't duplicate authentication, don't leak ORM models, don't refactor unrelated code, run tests before declaring anything done. Three things specific to this module, worth stating plainly rather than assuming they follow automatically:

1. **Never derive a role from anything the caller sends.** Not a header, not a query parameter, not a JWT claim you add yourself later "for convenience." Every role, every time, comes from `RoleRepository` or `ProfileProvider` — both server-side, both re-checked on every request. If you find yourself trusting a role value that arrived in a request, stop — that's the exact bypass Section 1's quality bar (Part AN) exists to prevent.
2. **`authorize()` takes an `identity_id`, never a pre-built `Principal`.** If a use case elsewhere in the codebase already has a `Principal` in hand (from `get_current_principal`, Chunk 9) and wants to check a permission, it still calls `authorize()` with the identity id from that principal — it does not pass the principal object itself into anything that makes a security decision. This is ADR-040, and it's the kind of rule that's easy to quietly erode "for convenience" later — don't.
3. **Do not touch Identity's or Profile's existing use cases, domain, or persistence.** Chunk 10 adds two new *routes* to Identity's existing router, calling Identity's *existing* `DisableAccount`/`ReactivateAccount` use cases exactly as they already are. If those use cases don't do quite what you'd want, that's a signal to stop and report it, not to modify Identity's application layer as a side effect of this module.


---

## 4. CHUNKED CODING INSTRUCTIONS

### CHUNK 1 — Inspect Foundation & Confirm Contract Assumptions
**[FOR YOU — GEMINI CLI]**

**Objective:** Confirm this document's assumptions against the real codebase before writing anything.

**Implementation instructions:**
1. Read `AI_instructions/00_START_HERE.md` onward, and `AI_state/CURRENT_STATE.md`, `ARCHITECTURE_STATE.md`, `DATABASE_STATE.md`, `API_STATE.md`.
2. Read `docs/modules/identity.md` and `docs/modules/profile.md`.
3. Inspect Identity's `DisableAccount`/`ReactivateAccount` use cases and their exact request/response shapes (Chunk 10 will call these directly).
4. Inspect `platform/security/authentication.py` (Module 2's relocated `get_current_identity_id`) and confirm exactly what it returns and raises.
5. Inspect Profile's `GetCurrentUserProfile` use case — confirm it accepts an arbitrary `identity_id`, not only "the caller's own" (Chunk 6 will call it for identities other than whoever happens to be logged in when the check runs).
6. Report back: confirm all four match this document's assumptions, or flag exactly what doesn't before proceeding.

**Acceptance criteria:** a written report; no files created or modified.

---

### CHUNK 2 — Module Scaffolding
**[FOR YOU — GEMINI CLI]**

**Files to create:**
```
src/camp_match/modules/security/__init__.py
src/camp_match/modules/security/domain/__init__.py
src/camp_match/modules/security/domain/value_objects.py
src/camp_match/modules/security/domain/policy.py
src/camp_match/modules/security/application/__init__.py
src/camp_match/modules/security/application/errors.py
src/camp_match/modules/security/application/ports/__init__.py
src/camp_match/modules/security/application/ports/inbound.py
src/camp_match/modules/security/application/ports/outbound.py
src/camp_match/modules/security/application/use_cases/__init__.py
src/camp_match/modules/security/adapters/__init__.py
src/camp_match/modules/security/adapters/persistence/__init__.py
src/camp_match/modules/security/adapters/profile/__init__.py
src/camp_match/modules/security/adapters/api/__init__.py
tests/unit/security/__init__.py
tests/unit/security/domain/__init__.py
tests/unit/security/application/__init__.py
tests/integration/security/__init__.py
tests/api/security/__init__.py
```
`domain/policy.py` is a new file name not used in the previous two modules — it exists because this module's one genuine piece of domain logic (the role↔permission mapping and the ownership rule) deserves its own clearly-named home rather than being buried in `value_objects.py` alongside the plain data types.

**Acceptance criteria:** all files importable.

---

### CHUNK 3 — Domain Model
**[FOR YOU — GEMINI CLI]**

**Files to modify:** `domain/value_objects.py`, `domain/policy.py`.

**`value_objects.py`:** `Role`, `Permission`, `Principal`, `AuthorizationOutcome`, `AuthorizationDecision` — exactly as specified in Section 2. `Principal` is a frozen dataclass; nothing in this file should offer a way to construct one outside of passing in an already-resolved `identity_id` and `roles` — there's no builder or default constructor shortcut that produces an "empty" or "trusted-by-default" principal.

**`policy.py`:** the static role→permission mapping, and a declaration of which permissions are ownership-scoped vs role-scoped (per Section 2 — for now, `ADMIN_USERS_MANAGE` is role-scoped; there are no ownership-scoped permissions with a real name yet, so also define one clearly-marked **test-only** example, e.g. `_EXAMPLE_OWNERSHIP_SCOPED_PERMISSION`, used only by this chunk's own and Chunk 8's unit tests to prove the ownership-comparison logic works — never referenced by any real endpoint, and named so nobody mistakes it for a real permission later). Two functions: `permissions_for(role: Role) -> frozenset[Permission]` and `is_ownership_scoped(permission: Permission) -> bool`.

**Tests you must write:** `tests/unit/security/domain/test_policy.py` — `ADMIN` maps to a set containing `ADMIN_USERS_MANAGE`; `STUDENT`/`SCOUT`/`OPERATIONS` map to empty sets; `is_ownership_scoped` returns the right answer for the real permission and the test-only example.

**Acceptance criteria:** new tests pass; no import outside stdlib + shared-kernel `EntityId`.

---

### CHUNK 4 — Application Errors
**[FOR YOU — GEMINI CLI]**

**Files to modify:** `application/errors.py`.

The six errors from Section 2's table, each extending the shared-kernel category shown there. No shared-kernel changes needed this time.

**Tests you must write:** `tests/unit/security/application/test_errors.py` — same pattern as the previous two modules: each error's parent class and `code` match Section 2's table exactly.

**Acceptance criteria:** new tests pass.

---

### CHUNK 5 — Ports
**[FOR YOU — GEMINI CLI]**

**Files to modify:** `application/ports/inbound.py`, `application/ports/outbound.py`.

`AuthorizationService` as a `Protocol` with the single `authorize` method from Section 2 — request/response as a plain dataclass pair, same convention as Identity and Profile, not raw positional arguments if you'd rather bundle them (your call — document which in the Completion Report). `RoleRepository` and `ProfileProvider` as `Protocol`s with the methods listed in Section 2. No implementation anywhere in this chunk.

**Acceptance criteria:** `poetry run mypy` clean; every method from Section 2's port tables exists with matching signatures.

---

### CHUNK 6 — Profile Integration Adapter
**[FOR YOU — GEMINI CLI]**

**Objective:** The one place this module reaches toward Profile — same narrow, explicit pattern as Module 2's `InProcessIdentityProvider`.

**Files to create:** `adapters/profile/profile_provider.py`.

Implement `ProfileProvider` as `InProcessProfileProvider`, constructed with a reference to Profile's own `GetCurrentUserProfile` use case instance. Its `get_profile_type` method calls that use case with the given `identity_id`; if it raises `ProfileNotFound`, return `None` (a normal state, not an error to propagate); otherwise map Profile's `profile_type` string (`"STUDENT"`/`"SCOUT"`) onto this module's own `Role.STUDENT`/`Role.SCOUT` — do not import Profile's `ProfileType` enum directly, translate the string value instead, the same boundary discipline Module 2 used for Identity's response shape.

**Prohibition:** this file may import Profile's `application.ports`/`application.use_cases` module surface only — never `modules.profile.adapters` or `modules.profile.domain`.

**Tests you must write:** `tests/unit/security/adapters/test_profile_provider.py` — using a fake `GetCurrentUserProfile`, a Student profile maps to `Role.STUDENT`, a Scout profile maps to `Role.SCOUT`, a not-found profile maps to `None` without raising.

**Acceptance criteria:** new test passes.

---

### CHUNK 7 — Persistence
**[FOR YOU — GEMINI CLI]**

**Files to create:** `adapters/persistence/models.py`, `adapters/persistence/repository.py`.

The single `security_user_roles` table from Section 2, inheriting the shared `Base`. `SqlAlchemyRoleRepository` implementing `RoleRepository`: `get_assigned_roles` returns a `frozenset` (empty if none assigned — not an error); `assign_role` inserts, translating a unique-constraint violation (identity already has this role) into a harmless no-op rather than an error, since re-assigning a role someone already has isn't a meaningful failure; `revoke_role` deletes the matching row if present, and is a no-op (not an error) if it wasn't there — same idempotency discipline as Identity's logout.

**Migration:** `poetry run alembic revision --autogenerate -m "add security_user_roles table"`, read before applying.

**For now, assigning the first `ADMIN`** (there being no HTTP endpoint for this yet, per ADR-036/the handoff's own instruction not to build role-management endpoints speculatively) happens by calling `assign_role` directly from a one-off script or a Python shell against the running app — document the exact one-liner in `docs/modules/security.md` (Section 9) so this isn't tribal knowledge.

**Tests you must write:** `tests/integration/security/test_role_repository.py` (marked `integration`) — assign then retrieve; assigning twice doesn't error or duplicate; revoke removes it; revoking something never assigned doesn't error.

**Acceptance criteria:** new tests pass against the local Termux Postgres; migration applies cleanly.

---

### CHUNK 8 — Application Layer
**[FOR YOU — GEMINI CLI]**

**Objective:** `AuthorizeAction`, implementing the `AuthorizationService` port — the one real piece of business logic in this module.

**Files to create:** `application/use_cases/authorize_action.py`.

**Steps, precisely:**
1. Resolve the principal's roles: call `RoleRepository.get_assigned_roles(identity_id)` for `ADMIN`/`OPERATIONS`, and `ProfileProvider.get_profile_type(identity_id)` for `STUDENT`/`SCOUT` (mapping `None` to "no role from this source," not an error). Union the results into one `roles` set. Construct a `Principal` from `identity_id` and this resolved set — this is the **only** place in the entire codebase a `Principal` gets constructed (ADR-040).
2. Look up which permissions the resolved roles grant, via `policy.permissions_for` for each role, unioned together.
3. If the requested `permission` isn't in that granted set: return `AuthorizationDecision(DENIED, ...)` and **log at WARNING** — `identity_id`, the permission requested, and the resolved roles (this is one of the most security-relevant log lines in the project; make sure it's genuinely there, not an afterthought).
4. If it is granted, and `policy.is_ownership_scoped(permission)` is true: if `resource_owner_id` was not supplied at all, return `AuthorizationDecision(INVALID_CONTEXT, ...)` and log at WARNING (this shouldn't happen with a well-written caller — it's a signal something upstream is misusing the contract). Otherwise, `ALLOWED` if `identity_id == resource_owner_id` **or** `Role.ADMIN` is in the resolved roles (ADR-041); `DENIED` (logged at WARNING, including both ids) otherwise.
5. If it's granted and not ownership-scoped: `ALLOWED`, no further check.
6. Log every `ALLOWED` outcome too, but at a quieter level (INFO) — useful for audit trails without drowning the warning-level signal in noise.

**Tests you must write:** `tests/unit/security/application/test_authorize_action.py`, using fakes for both outbound ports — covering, at minimum, every row of Section 8's own logic: granted role-scoped permission → `ALLOWED`; missing permission → `DENIED`; ownership-scoped, matching owner → `ALLOWED`; ownership-scoped, mismatched owner, non-admin → `DENIED`; ownership-scoped, mismatched owner, `ADMIN` role → `ALLOWED` (the bypass); ownership-scoped with no `resource_owner_id` supplied → `INVALID_CONTEXT`; an identity with a Student profile and no admin assignment attempting `ADMIN_USERS_MANAGE` → `DENIED`.

**Acceptance criteria:** every scenario in Section 1's original test matrix (Part AC) that's actually reachable with this module's real permission set is covered here, against fakes — no real database, no real Profile code executed.


---

### CHUNK 9 — FastAPI Integration
**[FOR YOU — GEMINI CLI]**

**Objective:** The actual reusable mechanisms other modules will consume — this chunk is the module's real deliverable, per the handoff's own framing (Part P).

**Files to create:** `adapters/api/dependencies.py`.

- **`get_current_principal`** — a FastAPI dependency: calls `get_current_identity_id` (from `platform/security/authentication.py`) to get the identity id (this is what raises 401 if there's no valid token — reused, not duplicated), then calls the composed `AuthorizeAction`... no — calls the role-resolution logic directly to build a `Principal` for the caller to inspect. Note this dependency does **not** perform a permission check itself; it just tells a route "here's who's asking and what roles they currently have," for routes that want to branch on that without hard-failing.
- **`require_permission(permission: Permission)`** — a dependency **factory**: returns a FastAPI dependency that calls `get_current_identity_id`, then `AuthorizeAction.execute` with that identity id and the given permission (no `resource_owner_id` — this form only works for role-scoped permissions, which is the only kind this MVP has). Raises `Forbidden` if the outcome isn't `ALLOWED`, letting Identity's Chunk 8 error mapping turn that into a 403. This is what a route decorator uses: `Depends(require_permission(Permission.ADMIN_USERS_MANAGE))`.
- Ownership-scoped checks **cannot** be a route-level dependency in the general case — the resource has to be loaded first to know who owns it. Document (in `docs/modules/security.md`, Section 9) that the pattern for those is: the consuming use case loads the resource itself, then calls `AuthorizationService.authorize(identity_id, permission, resource_owner_id=resource.owner_id)` directly and handles the decision — see Section 5 below for the worked example.

**Tests you must write:** `tests/api/security/test_dependencies.py` — a temporary test-only route protected by `require_permission` with the real `ADMIN_USERS_MANAGE` permission: an identity with the role assigned gets through; one without gets 403; no token at all gets 401 (proving the reuse of Identity's existing dependency actually happens, not a second competing check).

**Acceptance criteria:** new tests pass.

---

### CHUNK 10 — Expose Identity's Admin Capability
**[FOR YOU — GEMINI CLI]**

**Objective:** The one genuinely cross-module change in this spec (ADR-039) — small, explicit, and bounded.

**Files to modify:** Identity's `adapters/api/router.py`, `adapters/api/schemas.py`, `adapters/api/dependencies.py` (only to add the two new routes and their request/response schemas — nothing else in these files changes).

**Two new endpoints, added to Identity's existing `/api/v1/auth` router:**

| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/v1/auth/{identity_id}/disable` | `require_permission(Permission.ADMIN_USERS_MANAGE)` | Calls Identity's existing `DisableAccount` use case |
| POST | `/api/v1/auth/{identity_id}/reactivate` | `require_permission(Permission.ADMIN_USERS_MANAGE)` | Calls Identity's existing `ReactivateAccount` use case |

Each route: parse `identity_id` from the path, call the matching Identity use case exactly as it already exists (no changes to `DisableAccount`/`ReactivateAccount` themselves), return the updated identity's status.

**Prohibition:** do not modify `DisableAccount`, `ReactivateAccount`, or anything in Identity's domain/application layers. If the existing use case's request/response shape doesn't fit cleanly, that's a signal to report back, not to change Identity's application layer as a side effect of adding a route.

**Tests you must write:** `tests/api/identity/test_admin_endpoints.py` (in Identity's own test folder, since these are Identity's endpoints) — a caller with `ADMIN_USERS_MANAGE` can disable then reactivate another account, and the disabled account genuinely can't log in during that window (reuse Identity's own login flow to prove it, not just check the status field); a caller without the permission gets 403; confirm Identity's full pre-existing test suite is unaffected.

**Acceptance criteria:** new tests pass; `poetry run pytest tests/unit/identity tests/integration/identity tests/api/identity` shows the same results as before this chunk, plus the two new tests.

---

### CHUNK 11 — Testing & Verification
**[FOR YOU — GEMINI CLI]**

**Files to create:** `tests/api/security/test_authorization_matrix.py`; extend the import-linter contract list.

**`test_authorization_matrix.py`:** the real end-to-end version of Section 1's test matrix, through actual HTTP calls — register two accounts, assign `ADMIN` to one via direct repository access (same one-liner as Chunk 7's note — there's no endpoint for this), confirm the admin account can disable the other via the new endpoint and the non-admin account gets 403 attempting the same; confirm an unauthenticated request to either new endpoint gets 401 before any permission logic runs; confirm a manipulated/garbage `Authorization` header doesn't grant anything (same rejection as an absent one).

**Extend import-linter:** `camp_match.modules.security.domain` and `.application` must not import `fastapi` or `sqlalchemy`; nothing outside `camp_match.modules.security` may import `camp_match.modules.security.adapters.persistence` or `.profile` directly — only `adapters.api.dependencies` and `application.ports` are meant to be imported by other modules; `camp_match.modules.security.adapters.profile` may import Profile's `application` layer only, never its `adapters`/`domain`.

**Run everything:** `poetry run pytest`, `poetry run ruff check .`, `poetry run mypy src`, `poetry run lint-imports` — the whole project, all three modules and the foundation, green.

**Acceptance criteria:** every scenario above passes; a deliberate, temporary violation of the new cross-module contracts genuinely fails `lint-imports` before you remove it, same verification discipline as the previous two modules.

---

### CHUNK 12 — Documentation & AI State Update
**[FOR YOU — GEMINI CLI]**

See Section 9 for what `docs/modules/security.md` must cover and Section 10 for the `AI_state/` updates. Set `AI_state/CURRENT_TASK.md` to "Security & Authorization complete. Awaiting Module 4 specification from Claude."

**Acceptance criteria:** Section 11's checklist is entirely true.


---

## 5. SECURITY CONTRACT FOR OTHER MODULES
**[FOR YOU — GEMINI CLI, and reference material for whichever module comes next]**

This is what Housing, Booking, Messaging, or any future module actually needs to know to use Security — nothing about how any of it is implemented.

**Two ways to consume this module, matching the two kinds of permission:**

**Pattern one — role-scoped, gate the whole endpoint:** if the permission doesn't depend on which specific resource is being touched (an admin-only action, for instance), protect the route directly: add `Depends(require_permission(Permission.YOUR_NEW_PERMISSION))` to the route. Nothing else to do — a 401 or 403 happens before your route function body ever runs.

**Pattern two — ownership-scoped, check after loading the resource:** if the permission depends on whether the caller owns the specific thing being acted on (a Scout editing *their own* listing, for instance), you can't gate this at the route level, because nobody knows the owner until the resource is loaded. Instead: your use case loads the resource itself (you already have to, to do anything with it), then calls `AuthorizationService.authorize(identity_id, permission, resource_owner_id=<the resource's actual owner field>)`, and handles the returned `AuthorizationDecision` — or, more simply, use the equivalent of `require_permission` at the use-case level rather than the route level once your resource is in hand, raising `Forbidden` yourself on anything but `ALLOWED`.

**To add a new permission:** add one value to `Permission` in `modules/security/domain/value_objects.py`, add one line to the role→permission mapping in `modules/security/domain/policy.py`, and mark it ownership-scoped or not in the same file. That's the entire integration surface — you do not need to modify anything else inside Security.

**What you must never do:** import anything from `modules.security.adapters.persistence` or `modules.security.adapters.profile` — those are private. Import only `modules.security.application.ports` (for the port shape, if you're writing something that takes an `AuthorizationService` as a dependency) and `modules.security.adapters.api.dependencies` (for `get_current_principal`/`require_permission`, the actual public contract).

**What Security guarantees you, in return:** every role is resolved fresh, server-side, on every call — nothing your module sends is ever trusted as a role or permission claim. An `ADMIN` bypasses ownership checks; nothing else does. A denial always logs, at WARNING, with enough context to investigate later.

---

## 6. FRONT END DOCUMENTATION [FOR NSISONG — copy into your Front End Doc]

**No direct frontend-facing Security endpoints are required for this MVP. Authorization is enforced internally by backend APIs.**

The two endpoints this module makes possible belong under **Identity's** section of your Front End Doc, not a new Security section — append these there:

### POST /api/v1/auth/{identity_id}/disable
**Purpose:** Disable a user account (administrative action).
**Authentication:** required. **Authorization:** caller must hold the `admin.users.manage` permission.
**Path parameters:** `identity_id` (the account to disable).
**Success response — 200:** `{ "id", "email", "status": "DISABLED", "created_at" }`
**Errors:** 401 unauthenticated; 403 `forbidden` (caller lacks the admin permission); 404 if the identity doesn't exist.
**Frontend notes:** this exists for an internal admin tool, not the main student/scout-facing app — don't surface it in the regular client unless you're building that tool.

### POST /api/v1/auth/{identity_id}/reactivate
**Purpose:** Reactivate a previously disabled account.
**Authentication / Authorization:** identical to the disable endpoint above.
**Success response — 200:** same shape, `status: "ACTIVE"`.
**Errors:** identical to the disable endpoint above.

---

## 7. MANUAL TESTING GUIDE [FOR NSISONG]

**Preconditions:** `scripts/db_start.sh` running; the app running; two registered/logged-in test accounts — call them Admin and Target.

1. **Assign the admin role** to the Admin account — for now this is a direct database/Python action, not an API call (documented in `docs/modules/security.md`): connect via `psql` or a Python shell against the running app and insert a row into `security_user_roles` for Admin's identity id with `role = 'ADMIN'` (or call `assign_role` directly if you're comfortable in a Python shell with the app's dependencies loaded).
2. **Confirm the permission works:** `POST /api/v1/auth/{Target's identity_id}/disable` using the **Admin** account's access token. Expect `200`, `status: "DISABLED"`.
3. **Confirm the disabled account actually can't log in:** try `POST /api/v1/auth/login` as Target. Expect `403`, `account_disabled` — same behavior Identity's own manual guide already describes, now actually reachable.
4. **Reactivate:** `POST /api/v1/auth/{Target's identity_id}/reactivate` as Admin. Expect `200`, `status: "ACTIVE"`; confirm Target can log in again.
5. **Confirm the permission is actually checked, not just present:** repeat step 2, this time using **Target's own** access token (who has no admin role) against a third account, or against Admin's own account. Expect `403`.
6. **Confirm authentication still comes first:** repeat step 2 with no `Authorization` header at all. Expect `401`, not `403` — the check should fail before Security's own logic ever runs.

**Failure interpretation:** if step 5 succeeds, the permission check isn't real — this is the single most important thing to verify before trusting this module with anything else, and should block moving to Module 4 until fixed.

---

## 8. AUTOMATED TESTING GUIDE [FOR NSISONG]

- Just Security: `poetry run pytest tests/unit/security tests/integration/security tests/api/security`
- Just the domain/policy logic (fast, no database): `poetry run pytest tests/unit/security -v`
- The full authorization matrix specifically: `poetry run pytest tests/api/security/test_authorization_matrix.py -v`
- The new Identity admin endpoints (they live in Identity's own test folder): `poetry run pytest tests/api/identity/test_admin_endpoints.py -v`
- Full verification, exactly as Chunk 11 runs it: `poetry run pytest && poetry run ruff check . && poetry run mypy src && poetry run lint-imports`
- **After this module specifically**, re-run Identity's full suite in isolation and confirm nothing changed except the two new tests — Chunk 10 touched Identity's router, and this is how you'd notice if it broke anything it shouldn't have.


---

## 9. MODULE DOCUMENTATION REQUIREMENTS [FOR YOU — GEMINI CLI, part of Chunk 12]

Write `docs/modules/security.md` per `AI_instructions/09_DOCUMENTATION_RULES.md`. For this module specifically, make sure it covers:

- **Purpose / responsibilities / non-responsibilities** — the "capability provider, not a dumping ground" framing from the Final Architectural Principle, and the explicit non-list (no identity, no profile data, no Housing/Booking/Messaging domain rules).
- **Domain model** — `Role`, `Permission`, `Principal`, `AuthorizationOutcome`/`AuthorizationDecision`, the role→permission mapping, the ownership rule and the `ADMIN` bypass (ADR-041), stated plainly enough that a future reader doesn't mistake the bypass for a bug.
- **Application** — `AuthorizeAction`'s exact steps, referencing Chunk 8 rather than re-deriving them.
- **Ports** — the full table from Section 2.
- **Adapters** — `SqlAlchemyRoleRepository`, `InProcessProfileProvider`.
- **Authorization model, roles, permissions, policy system** — Section 2's tables, verbatim or close to it.
- **Integration with Identity** — that `get_current_identity_id` is reused, not duplicated, and exactly what `get_current_principal` adds on top of it.
- **The exact one-liner or script for assigning `ADMIN`/`OPERATIONS`** (Chunk 7's note) — this needs a real, precise, copy-pasteable answer here, not "use the repository."
- **Integration contract exposed to other modules** — point to Section 5 rather than duplicating it.
- **Database** — the one table, and why `identity_id` has no foreign key (same reasoning as Profile's `identity_id`).
- **Security considerations** — explicitly: roles are never trusted from the client (state this as a guarantee, not an aspiration); `authorize()` never accepts a pre-built principal (ADR-040).
- **Known limitations** — no role-assignment HTTP endpoint yet (manual/scripted only); the ownership-check path has no live consumer yet (ADR-042); only one real permission exists; `Unauthenticated`, `RoleNotFound`, and `PolicyViolation` are defined but not currently triggered by any real code path — named explicitly, not discovered later by surprise.
- **Extension points** — precisely how a future module adds a permission (Section 5's recipe); where a real role-assignment admin endpoint would go once Admin & Operations exists; where `OPERATIONS`'s actual permission set gets filled in once something needs it.

---

## 10. AI STATE UPDATE REQUIREMENTS [FOR YOU — GEMINI CLI, part of Chunk 12]

Update, at minimum:
- **`CURRENT_STATE.md`** — Security & Authorization complete: role-based and ownership-based checks both implemented and tested; Identity now has two admin-gated endpoints; no HTTP surface of Security's own.
- **`PROGRESS.md`** — check off all twelve chunks.
- **`COMPLETED_WORK.md`** — one line per chunk.
- **`ARCHITECTURE_STATE.md`** — Security added; note it has zero HTTP endpoints of its own, and that other modules should import `get_current_principal`/`require_permission` from `modules/security/adapters/api/dependencies.py`.
- **`DATABASE_STATE.md`** — the one new table and its migration.
- **`API_STATE.md`** — the two endpoints, listed under Identity (since that's where they physically live), each noted as requiring `admin.users.manage`.
- **`TEST_STATE.md`** — Security's counts by layer, and a note that Identity's suite grew by two tests.
- **`DECISIONS.md`** — append ADR-035 through ADR-043.
- **`SESSION_HANDOFF.md`** — final entry: Security complete, next authorized work is Module 4, pending its specification.

---

## 11. COMPLETION CHECKLIST [FOR NSISONG]

- [ ] `authorize()` correctly allows and denies for both role-scoped and ownership-scoped permissions, verified in automated tests.
- [ ] `ADMIN` bypasses ownership matching — verified deliberately, not assumed.
- [ ] No role is ever accepted from anything the client sends — confirmed by reading Chunk 8's use case, which only ever takes an `identity_id` as trusted input.
- [ ] `STUDENT`/`SCOUT` roles are never stored in Security's own table — confirmed by inspecting `security_user_roles`' `CHECK` constraint.
- [ ] The two new Identity admin endpoints work, are gated by the real permission, and Identity's account-disable behavior (can't log in while disabled) is verified end-to-end, not just a status field flip.
- [ ] Identity's pre-existing test suite is unchanged apart from the two new tests.
- [ ] No import of Security's persistence or Profile-adapter internals from outside the module.
- [ ] Unit, integration, API, and architecture tests all pass — Security's, Identity's, Profile's, together.
- [ ] `docs/modules/security.md` exists and covers every item in Section 9, including the exact role-assignment one-liner.
- [ ] All `AI_state/` files listed in Section 10 are updated.
- [ ] Known limitations (no role-assignment endpoint, no live ownership-check consumer, single real permission) are documented, not silently left implicit.

