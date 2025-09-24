"""
Tests package

This package contains test modules for the application. It includes unit tests,
integration tests, and end-to-end tests to ensure the application works correctly.

To run the tests, use pytest:
    
    pytest tests/

"""

from .test_api import TestAPI

__all__ = ["TestAPI"]
