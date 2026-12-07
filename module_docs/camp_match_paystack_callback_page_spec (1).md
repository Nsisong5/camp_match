# Gemini CLI Implementation Specification
## Temporary Paystack Payment Callback Page for Camp Match

### Objective

Implement a small, temporary HTML payment callback page served by the existing Camp Match FastAPI application. This is needed because the project does not yet have a separate frontend.

The page must work with the existing Paystack payment flow and existing payment-status API. It must **not** replace or weaken server-side payment verification.

### Source-of-truth requirements

Follow the existing Camp Match Paystack amendment specification, especially:

- **Part F — Frontend Documentation, “What changes for payers (students)”**
- The existing `paystack_callback_url` setting and its startup validation rules.

Part F defines this flow:

1. The student starts payment through the existing initiate-payment API.
2. The API returns `checkout_reference`, which is a Paystack checkout URL. The client sends the student's browser to that URL.
3. Paystack redirects the browser to the configured `paystack_callback_url` with a reference in the URL.
4. The callback page asks the backend for the payment attempt's status using the **existing status API**.
5. The page displays “confirming…” until the backend reports `SUCCEEDED`.
6. The redirect itself is never proof of payment. The server confirms payment through its existing verification/webhook flow.
7. Paystack secret keys must never be sent to or embedded in the HTML/JavaScript.

### Required implementation

#### 1. Inspect before changing code

Before implementing anything:

- Inspect the current FastAPI application structure and route registration.
- Find the existing `paystack_callback_url` setting and confirm how it is consumed.
- Find the existing payment initiation response and establish exactly what reference/identifier is returned to the browser.
- Find the existing payment-attempt status endpoint, its request parameters, response schema, authentication requirements, and authorization rules.
- Inspect the current Paystack webhook route. Do not change its behavior.
- Check whether the app already serves static files or HTML pages and follow the project's existing conventions.

Do not invent a new status endpoint if an existing one can be used. Do not guess endpoint paths, response fields, or authentication behavior.

#### 2. Add a minimal callback page

Create a simple, responsive HTML page with a clean, readable interface. It should be served by the existing backend at a stable route, preferably:

`GET /payment/callback`

Use the project's established routing and template/static-file conventions. If there is no existing convention, choose the smallest maintainable implementation and document the files added.

The page should:

- Read the transaction reference supplied in the callback URL query parameters.
- Handle a missing or malformed reference with a clear message.
- Call the **existing** payment-attempt status API using the correct identifier and request format established during inspection.
- Follow the existing authentication/session mechanism required by that API. Do not invent a new authentication bypass, expose credentials in the URL, or weaken endpoint authorization.
- Display a clear “Confirming your payment…” state while the server-side status is pending or not yet final.
- Display a success message only when the existing API returns the authoritative `SUCCEEDED` state.
- Display an appropriate non-success message if the API reports a definitive failed/cancelled/expired state. Use the project's actual status values.
- Handle API/network errors with a calm message such as “We couldn't confirm your payment yet. Please check your booking/payment status or try again.”
- Provide a sensible way for the user to return to the application or booking page, using an existing route if one exists. Do not invent a broken destination.

#### 3. Status checking behavior

- Use the existing API's real response schema and status values.
- If the status is pending, poll at a modest interval with a bounded retry/time limit; avoid rapid or infinite polling.
- Stop polling immediately on a definitive terminal status, including `SUCCEEDED`.
- If the bounded wait expires, show that confirmation is still pending and instruct the student to check their booking/payment status later. Do not call it failed merely because the page timed out.
- Ensure repeated status checks are read-only and do not initiate another payment, refund, or other money movement.
- Do not rely on a query-string status value, a browser redirect, or any client-side claim as proof of payment.

If the existing status endpoint cannot safely be called from an unauthenticated callback page, do not weaken its security. Report the exact blocker and propose the smallest compatible approach using the project's existing identity/session design.

#### 4. URL/configuration

The intended callback URL for local tunnel testing will be:

`https://YOUR-NGROK-DOMAIN/payment/callback`

The actual domain will be supplied after the local backend is exposed through a tunnel.

Keep the existing `PAYSTACK_CALLBACK_URL` / `paystack_callback_url` configuration and validation behavior. Do not hardcode a tunnel hostname in source code or `.env.example`.

For local development, use the actual public HTTPS tunnel URL in the environment configuration if required by the existing setup. The webhook URL remains a separate endpoint:

`https://YOUR-NGROK-DOMAIN/api/v1/payments/webhooks/paystack`

Do not point the callback URL at the webhook endpoint or at the JSON status endpoint.

#### 5. Security and correctness requirements

- Never include `PAYSTACK_SECRET_KEY`, `sk_test_...`, `sk_live_...`, or any provider secret in HTML, JavaScript, browser-visible responses, or frontend configuration.
- Treat all URL query parameters as untrusted input.
- Do not inject the reference or API response into the page using unsafe HTML insertion. Render dynamic values as text.
- Do not log secret values or full sensitive payment data.
- Do not expose another student's payment details. Preserve the existing status endpoint's authorization and ownership checks.
- Do not mark a payment successful based solely on the presence of a reference or on Paystack redirecting the browser.
- Do not modify webhook signature verification, payment state transitions, ledger behavior, or the existing payment architecture as part of this task.

### Tests to add/run

Add focused tests consistent with the project's test conventions. Cover at least:

1. `GET /payment/callback` serves the HTML page successfully.
2. Missing/malformed callback reference is handled safely.
3. The page uses the real existing status endpoint contract (test the relevant backend integration or JavaScript behavior using the project's available test tooling).
4. Pending status displays a confirming/pending state and does not claim success.
5. `SUCCEEDED` is displayed as success only after the status API reports it.
6. Definitive failure/cancellation/expiry uses the project's actual status values and does not display success.
7. Network/API error and polling timeout do not falsely report payment failure or success.
8. Existing status endpoint authentication and ownership protections remain intact.
9. No Paystack secret is present in the served HTML or its JavaScript.
10. Existing payment, webhook, and full relevant test suites still pass.

If the repository has no JavaScript/browser test framework, do not add a large new frontend toolchain just for this page. Test the backend serving route and any testable helper logic using existing tools, and clearly report what browser behavior was not automatically tested.

### Scope boundaries

This is a **temporary callback client page only**.

Do not:
- Build the full Camp Match frontend.
- Rebuild the payment initiation flow.
- Create a second payment-status endpoint unnecessarily.
- Add a backend HTML success/failure decision that bypasses the existing status API.
- Change Paystack webhook handling or payment business logic.
- Add new payment, refund, payout, or ledger behavior.
- Add dependencies unless genuinely necessary; explain and justify any dependency.

### Required completion report

When finished, report:

1. Files created/modified.
2. The exact callback route and how it is served.
3. The exact existing status endpoint used and the request/response contract discovered.
4. How the callback reference is mapped to the identifier required by that endpoint.
5. How authentication/ownership is preserved.
6. The exact local `PAYSTACK_CALLBACK_URL` value format to configure once the tunnel URL is known (use a placeholder, not a fabricated hostname).
7. Tests run and their actual results.
8. Any browser-level behavior not verified.
9. Any blocker or mismatch found between the code and Part F.

Do not claim a test passed unless it was actually run and passed.
