"""Application exception hierarchy."""


class SoulCompanionError(Exception):
    """Base exception for SoulCompanion."""


class ConfigurationError(SoulCompanionError):
    """Raised when configuration is invalid."""


class DependencyError(SoulCompanionError):
    """Raised when an optional runtime dependency is missing."""


class ProviderError(SoulCompanionError):
    """Raised when LLM provider call fails."""

