"""
Scripts package

This package contains utility scripts for the application. These scripts can be used
for testing, data preparation, or other administrative tasks.

Available scripts:
- test_api.py: Tests the API endpoints by making HTTP requests to a running server
"""

from .test_api import run_tests

__all__ = ["run_tests"]
