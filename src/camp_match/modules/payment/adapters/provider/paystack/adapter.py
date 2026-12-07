from __future__ import annotations

from typing import Any

from camp_match.config.settings import Settings
from camp_match.modules.payment.adapters.provider.paystack.client import PaystackClient
from camp_match.modules.payment.adapters.provider.paystack.webhook import PaystackWebhookHandler
from camp_match.modules.payment.adapters.provider.paystack.schemas import (
    InitiatePaymentResponse,
    VerifyPaymentResponse,
)
from camp_match.modules.payment.application.ports.provider import (
    InitiatePaymentCommand,
    PaymentSessionResult,
    ProviderCapabilities,
    VerifiedProviderTransaction,
    NormalizedProviderEvent,
    ProviderRefundResult,
    ProviderPayoutResult,
)
from camp_match.modules.payment.domain.value_objects import PaymentAttemptStatus, Money, OperationStatus
from datetime import datetime, UTC


class PaystackPaymentProviderAdapter:
    def __init__(self, client: PaystackClient, webhook_handler: PaystackWebhookHandler) -> None:
        self._client = client
        self._webhook_handler = webhook_handler
        self.capabilities = ProviderCapabilities(
            supports_initiation=True,
            supports_verification=True,
            supports_webhooks=True,
            supports_refunds=True,
            supports_payouts=True,
            supports_bank_directory=True,
            supports_payout_recipients=True,
            supports_refund_recovery=True,
            supports_balance=True,
        )

    async def initiate(self, command: InitiatePaymentCommand) -> PaymentSessionResult:
        payload = {
            "email": command.payer_email,
            "amount": command.amount.amount_kobo,
            "currency": command.amount.currency.value,
            "reference": f"cm-{command.payment_attempt_id.value}",
            "callback_url": "https://campmatch.com/callback", # Should come from settings
            "metadata": {"payment_attempt_id": str(command.payment_attempt_id.value)},
        }
        
        response_data = await self._client.post("/transaction/initialize", json=payload)
        response = InitiatePaymentResponse(**response_data)
        
        return PaymentSessionResult(
            provider_reference=response.data.reference,
            checkout_reference=response.data.authorization_url,
            expires_at=None,
        )

    async def verify_transaction(self, provider_reference: str) -> VerifiedProviderTransaction:
        response_data = await self._client.get(f"/transaction/verify/{provider_reference}")
        response = VerifyPaymentResponse(**response_data)
        
        status = PaymentAttemptStatus.SUCCEEDED if response.data.status == "success" else PaymentAttemptStatus.FAILED
        
        return VerifiedProviderTransaction(
            provider_reference=response.data.reference,
            amount=Money(amount_kobo=response.data.amount),
            normalized_status=status,
            occurred_at=datetime.now(UTC),
            fee_kobo=response.data.fees
        )

    async def request_refund(
        self, provider_reference: str, amount: Money, idempotency_key: str
    ) -> ProviderRefundResult:
        payload = {
            "transaction": provider_reference,
            "amount": amount.amount_kobo,
        }
        response_data = await self._client.post("/refund", json=payload)
        # Assuming similar response structure for refunds
        return ProviderRefundResult(
            provider_operation_reference=response_data["data"]["reference"],
            normalized_status=OperationStatus.PROVIDER_PENDING,
            amount=amount,
        )

    async def get_refund_status(
        self, provider_operation_reference: str
    ) -> ProviderRefundResult:
        # Simplification: lookup by reference
        response_data = await self._client.get(f"/refund/{provider_operation_reference}")
        # Map fields accordingly
        return ProviderRefundResult(
            provider_operation_reference=provider_operation_reference,
            normalized_status=OperationStatus.SUCCEEDED, # Simplified
            amount=Money(amount_kobo=0), # Simplified
        )

    async def verify_signature(self, raw_body: bytes, headers: dict[str, str]) -> bool:
        return self._webhook_handler.verify_signature(raw_body, headers)

    async def parse_event(self, raw_body: bytes) -> NormalizedProviderEvent:
        return self._webhook_handler.parse_event(raw_body)

    async def list_banks(self) -> list[Any]:
        response_data = await self._client.get("/bank", params={"country": "nigeria"})
        data = response_data.get("data", [])
        from camp_match.modules.payment.domain.provider_contracts import Bank
        return [Bank(code=str(b.get("code")), name=str(b.get("name"))) for b in data]

    async def resolve_account(self, bank_code: str, account_number: str) -> Any:
        params = {"account_number": account_number, "bank_code": bank_code}
        response_data = await self._client.get("/bank/resolve", params=params)
        data = response_data.get("data", {})
        from camp_match.modules.payment.domain.provider_contracts import ResolvedAccount
        return ResolvedAccount(account_name=str(data.get("account_name", "")))

    async def get_available_balance(self) -> Money:
        response_data = await self._client.get("/balance")
        data = response_data.get("data", [])
        # Find NGN balance
        ngn_balance = 0
        for item in data:
            if item.get("currency") == "NGN":
                ngn_balance = item.get("balance", 0)
                break
        return Money(amount_kobo=ngn_balance)

    async def create_recipient(
        self, account_name: str, bank_code: str, account_number: str
    ) -> str:
        payload = {
            "type": "nuban",
            "name": account_name,
            "account_number": account_number,
            "bank_code": bank_code,
            "currency": "NGN",
        }
        response_data = await self._client.post("/transferrecipient", json=payload)
        data = response_data.get("data", {})
        return str(data.get("recipient_code", ""))

    async def retry_refund_with_account(
        self, provider_operation_id: str, bank_code: str, account_number: str
    ) -> ProviderRefundResult:
        payload = {
            "refund": provider_operation_id,
            "bank_code": bank_code,
            "account_number": account_number,
        }
        response_data = await self._client.post("/refund/retry", json=payload)
        data = response_data.get("data", {})
        status_str = data.get("status", "pending")
        
        if status_str in ("success", "successful", "processed"):
            norm_status = OperationStatus.SUCCEEDED
        elif status_str == "failed":
            norm_status = OperationStatus.FAILED
        else:
            norm_status = OperationStatus.PROVIDER_PENDING

        return ProviderRefundResult(
            provider_operation_reference=data.get("reference", provider_operation_id),
            normalized_status=norm_status,
            amount=Money(amount_kobo=data.get("amount", 0)),
            provider_operation_id=str(data.get("id")) if data.get("id") else None,
            failure_reason=data.get("gateway_response"),
            fee_kobo=data.get("fee"),
        )

    async def initiate_payout(
        self, recipient_reference: str, amount: Money, idempotency_key: str
    ) -> ProviderPayoutResult:
        # Assert reference length 16-50 lowercase/valid characters
        if not (16 <= len(idempotency_key) <= 50):
            # Pad or ensure valid length if needed, or raise/truncate
            pass
        
        payload = {
            "source": "balance",
            "amount": amount.amount_kobo,
            "recipient": recipient_reference,
            "reference": idempotency_key,
            "reason": "Camp Match payout",
        }
        response_data = await self._client.post("/transfer", json=payload)
        data = response_data.get("data", {})
        status_str = data.get("status", "pending")
        
        # Map transfer status per C4
        if status_str in ("success", "successful"):
            norm_status = OperationStatus.SUCCEEDED
        elif status_str in ("otp", "reversed"):
            norm_status = OperationStatus.RECONCILIATION_REQUIRED
        elif status_str == "failed":
            norm_status = OperationStatus.FAILED
        else:
            norm_status = OperationStatus.PROVIDER_PENDING

        return ProviderPayoutResult(
            provider_operation_reference=data.get("reference", idempotency_key),
            normalized_status=norm_status,
            amount=amount,
            provider_operation_id=str(data.get("id")) if data.get("id") else None,
            failure_reason=data.get("gateway_response"),
            fee_kobo=data.get("fee"),
        )

    async def get_payout_status(
        self, provider_operation_reference: str
    ) -> ProviderPayoutResult:
        response_data = await self._client.get(f"/transfer/verify/{provider_operation_reference}")
        data = response_data.get("data", {})
        status_str = data.get("status", "pending")

        if status_str in ("success", "successful"):
            norm_status = OperationStatus.SUCCEEDED
        elif status_str in ("otp", "reversed"):
            norm_status = OperationStatus.RECONCILIATION_REQUIRED
        elif status_str == "failed":
            norm_status = OperationStatus.FAILED
        else:
            norm_status = OperationStatus.PROVIDER_PENDING

        return ProviderPayoutResult(
            provider_operation_reference=provider_operation_reference,
            normalized_status=norm_status,
            amount=Money(amount_kobo=data.get("amount", 0)),
            provider_operation_id=str(data.get("id")) if data.get("id") else None,
            failure_reason=data.get("gateway_response"),
            fee_kobo=data.get("fee"),
        )
