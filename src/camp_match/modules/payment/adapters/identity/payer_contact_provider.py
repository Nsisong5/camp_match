from __future__ import annotations

from camp_match.modules.identity.application.ports.outbound import IdentityRepository
from camp_match.shared_kernel.domain.identifiers import EntityId

class IdentityBackedPayerContactProvider:
    def __init__(self, account_repo: IdentityRepository) -> None:
        self._account_repo = account_repo

    async def get_payer_email(self, payer_id: EntityId) -> str:
        account = await self._account_repo.get_by_id(payer_id)
        if not account or not account.email:
            return "scout@campmatch.com"
        return str(account.email.value)
