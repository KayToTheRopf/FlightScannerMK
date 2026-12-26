from __future__ import annotations

import logging
from typing import List, Optional

from src.models import EvaluatedDeal

logger = logging.getLogger(__name__)


class DiscordNotifier:
    """Deaktivierter Kompatibilitäts-Adapter. Führt keine Netzwerkaufrufe aus."""

    def __init__(self, webhook_url: Optional[str] = None, timeout: int = 15) -> None:
        pass

    def send_deals(self, deals: List[EvaluatedDeal]) -> bool:
        logger.info("Discord-Benachrichtigungen sind deaktiviert.")
        return False

    def send_deal_summary(self, deals: List[EvaluatedDeal], page_url: str) -> bool:
        return self.send_deals(deals)
