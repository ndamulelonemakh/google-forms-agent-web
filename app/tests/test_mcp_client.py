import unittest

import jwt

from app.config import settings
from app.mcp_client import (
    MCPHelper,
    MCPToolError,
    _create_mcp_server_jwt,
    _get_mcp_auth_headers,
)
import app.mcp_client as mcp_client_module


def _reset_token_cache():
    """Reset module-level token cache for test isolation."""
    mcp_client_module._cached_token = None
    mcp_client_module._token_expiry = 0
    mcp_client_module._cached_client = None


class TestMCPHelperAuth(unittest.TestCase):

    def setUp(self):
        _reset_token_cache()

    def tearDown(self):
        _reset_token_cache()

    def test_jwt_generation_with_valid_secret(self):
        original_secret = settings.MCP_AUTH_SECRET
        original_client_id = settings.MCP_AUTH_CLIENT_ID
        original_ttl = settings.MCP_AUTH_TOKEN_TTL_SECONDS

        try:
            settings.MCP_AUTH_SECRET = "a" * 48
            settings.MCP_AUTH_CLIENT_ID = "test-client"
            settings.MCP_AUTH_TOKEN_TTL_SECONDS = 3600

            token = _create_mcp_server_jwt()

            payload = jwt.decode(
                token,
                settings.MCP_AUTH_SECRET,
                algorithms=["HS256"],
                audience="google-forms-mcp-server",
                issuer="google-forms-mcp-server",
            )
            self.assertEqual(payload["sub"], "test-client")
            self.assertEqual(payload["iss"], "google-forms-mcp-server")
            self.assertEqual(payload["aud"], "google-forms-mcp-server")
            self.assertIn("exp", payload)
            self.assertIn("iat", payload)

        finally:
            settings.MCP_AUTH_SECRET = original_secret
            settings.MCP_AUTH_CLIENT_ID = original_client_id
            settings.MCP_AUTH_TOKEN_TTL_SECONDS = original_ttl

    def test_jwt_generation_raises_error_when_secret_is_unset(self):
        original_secret = settings.MCP_AUTH_SECRET

        try:
            settings.MCP_AUTH_SECRET = ""

            with self.assertRaisesRegex(
                MCPToolError, "MCP authentication is required"
            ):
                _create_mcp_server_jwt()

        finally:
            settings.MCP_AUTH_SECRET = original_secret

    def test_jwt_generation_raises_error_when_secret_is_too_short(self):
        original_secret = settings.MCP_AUTH_SECRET

        try:
            settings.MCP_AUTH_SECRET = "short"

            with self.assertRaisesRegex(
                MCPToolError, "at least 32 characters"
            ):
                _create_mcp_server_jwt()

        finally:
            settings.MCP_AUTH_SECRET = original_secret

    def test_mcp_auth_headers_are_empty_when_secret_is_unset(self):
        original_secret = settings.MCP_AUTH_SECRET

        try:
            settings.MCP_AUTH_SECRET = ""

            headers = _get_mcp_auth_headers()

            self.assertEqual(headers, {})

        finally:
            settings.MCP_AUTH_SECRET = original_secret

    def test_jwt_token_is_cached(self):
        original_secret = settings.MCP_AUTH_SECRET
        original_ttl = settings.MCP_AUTH_TOKEN_TTL_SECONDS

        try:
            settings.MCP_AUTH_SECRET = "a" * 48
            settings.MCP_AUTH_TOKEN_TTL_SECONDS = 3600

            token1 = _create_mcp_server_jwt()
            token2 = _create_mcp_server_jwt()

            # Same token should be returned (cached)
            self.assertEqual(token1, token2)

        finally:
            settings.MCP_AUTH_SECRET = original_secret
            settings.MCP_AUTH_TOKEN_TTL_SECONDS = original_ttl

    def test_mcp_helper_instantiation(self):
        helper = MCPHelper(timeout=60.0)
        self.assertEqual(helper.timeout, 60.0)
