"""Simple event logging."""

from __future__ import annotations

import logging

LOGGER = logging.getLogger("soulcompanion.events")


def log_event(name: str, payload: dict[str, object]) -> None:
    """Emit structured event log."""
    LOGGER.info("event=%s payload=%s", name, payload)

