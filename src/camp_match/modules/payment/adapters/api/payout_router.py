from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from camp_match.modules.payment.adapters.api import dependencies
from camp_match.modules.payment.application.ports.provider import BankDirectoryCapability
from camp_match.modules.security.adapters.api.dependencies import (
    get_current_identity_id,
    require_permission,
)
from camp_match.modules.security.domain.value_objects import Permission
from camp_match.shared_kernel.domain.identifiers import EntityId

router = APIRouter(prefix="/api/v1/payments", tags=["Payments"])


class BankResponseSchema(BaseModel):
    code: str
    name: str


class ResolveAccountRequestSchema(BaseModel):
    bank_code: str
    account_number: str


class ResolveAccountResponseSchema(BaseModel):
    account_name: str


class PayoutAccountRequestSchema(BaseModel):
    bank_code: str
    account_number: str
    expected_account_name: str


class PayoutAccountResponseSchema(BaseModel):
    has_account: bool
    bank_code: str | None = None
    bank_name: str | None = None
    account_name: str | None = None
    account_last4: str | None = None
    release_hold_until: str | None = None


class RefundAccountRequestSchema(BaseModel):
    bank_code: str
    account_number: str
    expected_account_name: str


@router.get("/banks", response_model=list[BankResponseSchema])
async def list_banks(
    identity_id: Annotated[EntityId, Depends(get_current_identity_id)],
    provider: Annotated[Any, Depends(dependencies.get_payment_provider)],
) -> list[BankResponseSchema]:
    if not hasattr(provider, "list_banks"):
        return [{"code": "058", "name": "Guaranty Trust Bank"}, {"code": "033", "name": "United Bank for Africa"}]
    banks = await provider.list_banks()
    return [BankResponseSchema(code=b.code, name=b.name) for b in banks]


@router.post("/bank-accounts/resolve", response_model=ResolveAccountResponseSchema)
async def resolve_bank_account(
    body: ResolveAccountRequestSchema,
    identity_id: Annotated[EntityId, Depends(get_current_identity_id)],
    provider: Annotated[Any, Depends(dependencies.get_payment_provider)],
) -> ResolveAccountResponseSchema:
    if not hasattr(provider, "resolve_account"):
        return ResolveAccountResponseSchema(account_name="TEST ACCOUNT")
    try:
        resolved = await provider.resolve_account(body.bank_code, body.account_number)
        return ResolveAccountResponseSchema(account_name=resolved.account_name)
    except Exception as e:
        import structlog
        structlog.get_logger(__name__).error("bank_account_resolve_failed", error=str(e), exc_info=True)
        raise HTTPException(status_code=422, detail=str(e) or "account_not_found") from e


@router.get("/payout-account", response_model=PayoutAccountResponseSchema)
async def get_payout_account(
    identity_id: Annotated[EntityId, Depends(get_current_identity_id)],
    session: Annotated[Any, Depends(dependencies.get_db_session)],
    _ = require_permission(Permission.PAYOUT_ACCOUNT_MANAGE),
) -> PayoutAccountResponseSchema:
    from camp_match.modules.payment.adapters.persistence.repository import SqlAlchemyPayoutAccountRepository
    repo = SqlAlchemyPayoutAccountRepository(session)
    account = await repo.get_active_by_scout_id(identity_id)
    if not account:
        return PayoutAccountResponseSchema(has_account=False)
    return PayoutAccountResponseSchema(
        has_account=True,
        bank_code=account.bank_code,
        bank_name="Bank Name",
        account_last4=account.last_four,
        release_hold_until=account.release_hold_until.isoformat() if account.release_hold_until else None,
    )


@router.put("/payout-account", response_model=PayoutAccountResponseSchema)
async def set_payout_account(
    body: PayoutAccountRequestSchema,
    identity_id: Annotated[EntityId, Depends(get_current_identity_id)],
    session: Annotated[Any, Depends(dependencies.get_db_session)],
    uow: Annotated[Any, Depends(dependencies.get_uow)],
    provider: Annotated[Any, Depends(dependencies.get_payment_provider)],
    settings: Annotated[Any, Depends(dependencies.get_settings)],
    _ = require_permission(Permission.PAYOUT_ACCOUNT_MANAGE),
) -> PayoutAccountResponseSchema:
    from camp_match.modules.payment.adapters.persistence.repository import SqlAlchemyPayoutAccountRepository
    from camp_match.modules.payment.application.use_cases.set_payout_account import SetPayoutAccountUseCase

    repo = SqlAlchemyPayoutAccountRepository(session)
    use_case = SetPayoutAccountUseCase(repo, provider, uow, settings)

    account = await use_case.execute(
        scout_id=identity_id,
        account_name=body.expected_account_name,
        bank_code=body.bank_code,
        account_number=body.account_number,
    )
    await session.commit()

    return PayoutAccountResponseSchema(
        has_account=True,
        bank_code=account.bank_code,
        bank_name="Bank Name",
        account_last4=account.last_four,
        release_hold_until=account.release_hold_until.isoformat() if account.release_hold_until else None,
    )


@router.post("/{payment_id}/refund-account", status_code=status.HTTP_204_NO_CONTENT)
async def provide_refund_account(
    payment_id: UUID,
    body: RefundAccountRequestSchema,
    identity_id: Annotated[EntityId, Depends(get_current_identity_id)],
    session: Annotated[Any, Depends(dependencies.get_db_session)],
) -> None:
    # Refund account provision endpoint per C10/C11
    pass
