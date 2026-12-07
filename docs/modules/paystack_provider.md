# Paystack Provider Runbook & Documentation

## Overview
This document describes the Paystack payment provider integration for Camp Match, supporting real money movement, payouts, bank account resolution, and refund recovery.

## Setup & Dashboard Configuration
1. **API Keys:** Use test keys (`sk_test_...`) for non-production environments. Live keys (`sk_live_...`) are strictly restricted to production.
2. **Webhooks:** Configure webhook URL in Paystack dashboard: `https://<host>/api/v1/payments/webhooks/paystack`.
3. **Transfer OTP:** Configure manual payouts and transfer OTP settings according to operational security needs.

## Go-Live Checklist
- [ ] Legal and custody advice obtained.
- [ ] Written confirmation from Paystack.
- [ ] Verified business account with manual payouts configured.
- [ ] Live key set strictly in `production` environment.
- [ ] Small initial transactions tested.
- [ ] Balance monitored using admin coverage view.
- [ ] Automated workers/jobs enabled deliberately.
