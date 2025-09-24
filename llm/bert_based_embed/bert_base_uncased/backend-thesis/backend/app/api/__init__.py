"""
API Routes Package

This package contains the API routes and endpoints for the book recommendation
service. It includes the main API router and specific endpoint modules for
different functionality areas like books, recommendations, and health checks.
"""

from .api import api_router

__all__ = ["api_router"]