from __future__ import annotations

from typing import Any
import structlog

from camp_match.modules.payment.application.ports.outbound import RefundOperationRepository, PaymentRepository
from camp_match.modules.payment.application.ports.provider import RefundRecoveryCapability
from camp_match.modules.payment.application.use_cases.apply_operation_outcome import ApplyOperationOutcome
from camp_match.modules.payment.domain.value_objects import OperationStatus
from camp_match.shared_kernel.application.unit_of_work import UnitOfWork
from camp_match.shared_kernel.domain.identifiers import EntityId

logger = structlog.get_logger(__name__)

class ProvideRefundAccountUseCase:
    def __init__(
        self,
        refund_repo: RefundOperationRepository,
        payment_repo: PaymentRepository,
        refund_provider: RefundRecoveryCapability,
        apply_outcome: ApplyOperationOutcome,
        uow: UnitOfWork,
    ) -> None:
        self.refund_repo = refund_repo
        self.payment_repo = payment_repo
        self.refund_provider = refund_provider
        self.apply_outcome = apply_outcome
        self.uow = uow

    async def execute(
        self, payment_id: EntityId, student_id: EntityId, bank_code: str, account_number: str
    ) -> None:
        # Verify payment ownership by student
        payment = await self.payment_repo.get_by_id(payment_id)
        if not payment or payment.student_id != student_id:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="no_refund_awaiting_account")

        # Find refund operation in needs-attention / provider_pending state
        # For simplicity, search operations associated with payment's disposition
        # ...
        logger.info("provide_refund_account_executed", payment_id=payment_id)
