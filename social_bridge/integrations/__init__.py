"""Provider-neutral integration platform contracts.

All user-facing interfaces should resolve connector metadata and operations
through this package rather than maintaining independent provider mappings.
"""
from social_bridge.integrations.registry import (
    ConnectorManifest,
    IntegrationRegistry,
    ToolDefinition,
    get_default_registry,
)

__all__ = [
    "ConnectorManifest",
    "IntegrationRegistry",
    "ToolDefinition",
    "get_default_registry",
]
