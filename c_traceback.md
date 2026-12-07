INFO:     127.0.0.1:41928 - "GET /docs HTTP/1.1" 200 OK
INFO:     127.0.0.1:41928 - "GET /openapi.json HTTP/1.1" 200 OK
{"event_type": "UserRegistered", "event_id": "ce246a5c-c292-4463-9985-f0bc902dbc82", "event": "domain_event_published", "request_id": "5e23ac86-9429-43be-9e65-44659e4b5436", "level": "info", "timestamp": "2026-12-07T00:05:55.449029Z"}
{"account_id": "55b950df-8742-45e2-a81f-041711b5ecfd", "event": "verification_code_issued", "request_id": "5e23ac86-9429-43be-9e65-44659e4b5436", "level": "info", "timestamp": "2026-12-07T00:05:55.531567Z"}
{"error": "(501, 'Error: Bad sender address syntax', 'name')", "event": "smtp_delivery_failed", "request_id": "5e23ac86-9429-43be-9e65-44659e4b5436", "level": "error", "timestamp": "2026-12-07T00:05:58.156206Z"}
{"account_id": "55b950df-8742-45e2-a81f-041711b5ecfd", "error_type": "EmailDeliveryError", "event": "email_send_failed", "request_id": "5e23ac86-9429-43be-9e65-44659e4b5436", "level": "error", "timestamp": "2026-12-07T00:05:58.157035Z"}
{"identity_id": "55b950df-8742-45e2-a81f-041711b5ecfd", "email": "wilfredemem87@gmail.com", "event": "registration_succeeded", "request_id": "5e23ac86-9429-43be-9e65-44659e4b5436", "level": "info", "timestamp": "2026-12-07T00:05:58.157524Z"}
INFO:     127.0.0.1:42026 - "POST /api/v1/auth/register HTTP/1.1" 201 Created
{"account_id": "55b950df-8742-45e2-a81f-041711b5ecfd", "event": "verification_code_issued", "request_id": "aa41b6e8-6b0e-451b-8c1f-a4d4d4e4c5c7", "level": "info", "timestamp": "2026-12-07T00:08:01.570074Z"}
{"error": "(501, 'Error: Bad sender address syntax', 'name')", "event": "smtp_delivery_failed", "request_id": "aa41b6e8-6b0e-451b-8c1f-a4d4d4e4c5c7", "level": "error", "timestamp": "2026-12-07T00:08:04.109926Z"}
{"account_id": "55b950df-8742-45e2-a81f-041711b5ecfd", "error_type": "EmailDeliveryError", "event": "email_send_failed", "request_id": "aa41b6e8-6b0e-451b-8c1f-a4d4d4e4c5c7", "level": "error", "timestamp": "2026-12-07T00:08:04.110393Z"}
{"outcome": "SEND_FAILED", "account_id": "55b950df-8742-45e2-a81f-041711b5ecfd", "event": "resend_verification_finished", "request_id": "aa41b6e8-6b0e-451b-8c1f-a4d4d4e4c5c7", "level": "info", "timestamp": "2026-12-07T00:08:04.110930Z"}
INFO:     127.0.0.1:42042 - "POST /api/v1/auth/resend-verification HTTP/1.1" 202 Accepted