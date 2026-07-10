"""
Shared pytest fixtures for MCP tools testing.

This module provides reusable fixtures for testing MCP form generator tools.
"""

import base64
from unittest.mock import patch

import pytest

from app.models import QuestionType, SimpleForm, SimpleQuestion


@pytest.fixture
def sample_form_description() -> str:
    """Sample form description for testing."""
    return "Create a customer feedback form with name, email, and satisfaction rating"


@pytest.fixture
def sample_simple_form() -> SimpleForm:
    """Sample SimpleForm for mocking agent responses."""
    return SimpleForm(
        title="Customer Feedback Form",
        description="Please share your feedback about our service",
        is_quiz=False,
        fields=[
            SimpleQuestion(
                title="Full Name",
                type=QuestionType.TEXT_QUESTION,
                required=True,
                multiple_choice=None,
                long_answer=False,
                choices=None,
                description=None,
            ),
            SimpleQuestion(
                title="Email Address",
                type=QuestionType.TEXT_QUESTION,
                required=True,
                multiple_choice=None,
                long_answer=False,
                choices=None,
                description=None,
            ),
            SimpleQuestion(
                title="Satisfaction Rating",
                type=QuestionType.RATING_QUESTION,
                required=True,
                multiple_choice=None,
                long_answer=None,
                choices=None,
                description=None,
            ),
        ],
    )


@pytest.fixture
def sample_base64_png() -> str:
    """Sample base64-encoded PNG (1x1 pixel transparent)."""
    png_bytes = bytes([
        0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A,  # PNG signature
        0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52,  # IHDR chunk
        0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,
        0x08, 0x06, 0x00, 0x00, 0x00, 0x1F, 0x15, 0xC4,
        0x89, 0x00, 0x00, 0x00, 0x0A, 0x49, 0x44, 0x41,
        0x54, 0x78, 0x9C, 0x63, 0x00, 0x01, 0x00, 0x00,
        0x05, 0x00, 0x01, 0x0D, 0x0A, 0x2D, 0xB4, 0x00,
        0x00, 0x00, 0x00, 0x49, 0x45, 0x4E, 0x44, 0xAE,
        0x42, 0x60, 0x82,
    ])
    return base64.b64encode(png_bytes).decode()


@pytest.fixture
def invalid_base64() -> str:
    """Invalid base64 string for testing error handling."""
    return "not_valid_base64!!!"


@pytest.fixture
def mock_form_agent(sample_simple_form: SimpleForm):
    """Mock the form agent for testing without actual API calls."""
    with patch("app.services.generate_form_via_mcp") as mock_generate:
        mock_generate.return_value = sample_simple_form
        yield mock_generate


@pytest.fixture
def mock_form_agent_async(sample_simple_form: SimpleForm):
    """Mock the form agent for async testing without actual API calls."""
    with patch("app.services.generate_form_via_mcp") as mock_generate:
        mock_generate.return_value = sample_simple_form
        yield mock_generate


@pytest.fixture
def mock_form_agent_error():
    """Mock the form agent to raise an error for testing error handling."""
    with patch("app.services.generate_form_via_mcp") as mock_generate:
        mock_generate.side_effect = Exception("Connection error during form generation")
        yield mock_generate


@pytest.fixture
def mock_form_agent_error_async():
    """Mock the form agent to raise an error for async testing."""
    with patch("app.services.generate_form_via_mcp") as mock_generate:
        mock_generate.side_effect = Exception("Connection error during form generation")
        yield mock_generate


@pytest.fixture
def mock_mcp_helper():
    """Mock MCP helper for tool calls."""
    with patch("app.mcp_client.MCPHelper") as mock_helper:
        yield mock_helper
