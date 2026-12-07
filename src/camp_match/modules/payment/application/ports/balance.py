from __future__ import annotations

from typing import Protocol

from camp_match.modules.payment.domain.value_objects import Money

class ProviderBalanceCapability(Protocol):
    async def get_available_balance(self) -> Money:
        ...
