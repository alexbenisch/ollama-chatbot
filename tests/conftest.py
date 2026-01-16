"""Pytest configuration for RAG testing"""

import pytest
import random


def pytest_configure(config):
    """Configure pytest"""
    # Set random seed for reproducibility
    random.seed(42)

    # Register custom markers
    config.addinivalue_line(
        "markers", "slow: marks tests as slow (deselect with '-m \"not slow\"')"
    )
    config.addinivalue_line(
        "markers", "integration: marks tests as integration tests"
    )


def pytest_collection_modifyitems(config, items):
    """Modify test collection"""
    # Add integration marker to all tests
    for item in items:
        item.add_marker(pytest.mark.integration)
