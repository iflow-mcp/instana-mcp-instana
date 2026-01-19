"""
Multi-Technology Router Module (DEPRECATED)

⚠️ DEPRECATED: This module is no longer used for technology routing.
The LLM agent now makes routing decisions directly via the smart router tool.

This file is kept for backward compatibility and will be removed in a future version.
For the new LLM-based routing approach, see docs/LLM_BASED_ROUTING.md
"""

import logging

logger = logging.getLogger(__name__)

# Log deprecation warning when module is imported
logger.warning(
    "multi_tech_router module is deprecated. "
    "LLM-based routing is now used via smart_router_tool. "
    "See docs/LLM_BASED_ROUTING.md for details."
)
