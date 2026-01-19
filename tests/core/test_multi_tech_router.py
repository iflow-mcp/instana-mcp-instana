"""
Tests for Multi-Technology Router (DEPRECATED)

⚠️ DEPRECATED: These tests are for the deprecated multi_tech_router module.
The module has been replaced with LLM-based routing via smart_router_tool.

This file is kept for reference and will be removed in a future version.
For the new approach, see docs/LLM_BASED_ROUTING.md
"""

import pytest

# Mark all tests in this module as deprecated
pytestmark = pytest.mark.skip(reason="multi_tech_router is deprecated - LLM-based routing is now used")


class TestMultiTechRouter:
    """Test cases for MultiTechRouter (DEPRECATED)."""
    
    def test_deprecated_module(self):
        """This test module is deprecated."""
        pytest.skip("multi_tech_router module is deprecated")


class TestTechnologyDetection:
    """Test cases for TechnologyDetection (DEPRECATED)."""
    
    def test_deprecated_module(self):
        """This test module is deprecated."""
        pytest.skip("multi_tech_router module is deprecated")


class TestRealWorldQueries:
    """Test with real-world query examples (DEPRECATED)."""
    
    def test_deprecated_module(self):
        """This test module is deprecated."""
        pytest.skip("multi_tech_router module is deprecated")

# Made with Bob
