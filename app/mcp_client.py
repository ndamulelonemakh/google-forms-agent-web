import asyncio
import threading
import time
from typing import Any, Optional

import jwt
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport
from loguru import logger

from app.config import settings


DEFAULT_ERROR_MESSAGE = "An unexpected error occurred. Please try again."
CONNECTION_ERROR_MESSAGE = "Service temporarily unavailable."
TIMEOUT_ERROR_MESSAGE = "Request timed out. Please try again."

_TOKEN_REFRESH_BUFFER_SECONDS = 60

_cached_token: Optional[str] = None
_token_expiry: int = 0
_token_lock = threading.Lock()
_cached_client: Optional[Client] = None
_client_lock = threading.Lock()


class MCPConnectionError(Exception):
    pass


class MCPTimeoutError(Exception):
    pass


class MCPToolError(Exception):
    def __init__(self, message: str, error_code: Optional[int] = None):
        super().__init__(message)
        self.error_code = error_code


def _create_mcp_server_jwt() -> str:
    """Create or return cached HS256 JWT for MCP server authentication.

    Token is cached and reused until 60 seconds before expiry.
    """
    global _cached_token, _token_expiry

    if not settings.MCP_AUTH_SECRET:
        raise MCPToolError(
            "MCP authentication is required: MCP_AUTH_SECRET is not configured."
        )
    if len(settings.MCP_AUTH_SECRET) < 32:
        raise MCPToolError(
            "MCP authentication is required: MCP_AUTH_SECRET must be at least 32 characters."
        )

    now = int(time.time())

    with _token_lock:
        if _cached_token and now < (_token_expiry - _TOKEN_REFRESH_BUFFER_SECONDS):
            return _cached_token

        expiry = now + settings.MCP_AUTH_TOKEN_TTL_SECONDS
        payload = {
            "sub": settings.MCP_AUTH_CLIENT_ID,
            "iss": "google-forms-mcp-server",
            "aud": "google-forms-mcp-server",
            "iat": now,
            "exp": expiry,
        }
        _cached_token = jwt.encode(payload, settings.MCP_AUTH_SECRET, algorithm="HS256")
        _token_expiry = expiry
        logger.debug("Generated new MCP auth token")
        return _cached_token


def _get_mcp_auth_headers() -> dict[str, str]:
    """Return auth headers for private MCP deployments when configured."""
    if not settings.MCP_AUTH_SECRET:
        return {}
    return {"Authorization": f"Bearer {_create_mcp_server_jwt()}"}


def _get_fastmcp_client(timeout: float = 30.0) -> Client:
    """Get or create cached FastMCP Client with JWT auth headers.

    Client is cached and reused. Recreated when token is refreshed.
    """
    global _cached_client, _token_expiry

    now = int(time.time())

    with _client_lock:
        needs_new_client = _cached_client is None
        if settings.MCP_AUTH_SECRET:
            needs_new_client = needs_new_client or now >= (
                _token_expiry - _TOKEN_REFRESH_BUFFER_SECONDS
            )

        if needs_new_client:
            transport = StreamableHttpTransport(
                url=settings.MCP_SERVER_URL,
                headers=_get_mcp_auth_headers(),
            )
            _cached_client = Client(transport, timeout=timeout)
            logger.debug("Created new MCP client instance")

        return _cached_client


async def _call_tool_async(
    tool_name: str, arguments: dict, timeout: float = 30.0
) -> Any:
    """Call an MCP tool asynchronously via FastMCP Client."""
    start_time = time.time()

    try:
        async with _get_fastmcp_client(timeout) as client:
            result = await client.call_tool(tool_name, arguments)
    except ConnectionError as e:
        logger.error(f"MCP connection failed: {e}")
        raise MCPConnectionError(CONNECTION_ERROR_MESSAGE) from e
    except TimeoutError as e:
        logger.error(f"MCP request timed out: {e}")
        raise MCPTimeoutError(TIMEOUT_ERROR_MESSAGE) from e
    except Exception as e:
        logger.error(f"MCP tool error: {e}")
        raise MCPToolError(str(e)) from e

    duration = time.time() - start_time
    logger.info(f"MCP tool '{tool_name}' completed in {duration:.2f}s")
    if hasattr(result, "data"):
        return result.data
    return result


def _call_tool_sync(tool_name: str, arguments: dict, timeout: float = 30.0) -> Any:
    return asyncio.run(_call_tool_async(tool_name, arguments, timeout))


class MCPHelper:

    def __init__(self, server_url: Optional[str] = None, timeout: float = 30.0) -> None:
        self.timeout = timeout
        self.server_url = server_url or settings.MCP_SERVER_URL

    def generate_form(
        self,
        description: str,
        image_data: Optional[str] = None,
        filename: Optional[str] = None,
    ) -> Any:
        """Generate a Google Form structure from natural language description.

        Args:
            description: Natural language description of the form.
            image_data: Optional base64-encoded image data.
            filename: Optional filename for the image.

        Returns:
            dict: Generated form schema with status and form data.
        """
        arguments: dict[str, Any] = {"description": description}
        if image_data:
            arguments["image_data"] = image_data
        if filename:
            arguments["filename"] = filename

        return _call_tool_sync("generate_form", arguments, self.timeout)

    def create_google_form(
        self,
        credentials_info: dict,
        form_schema: dict,
        create_upload_folder: bool = True,
    ) -> Any:
        """Create a Google Form from schema.

        Args:
            credentials_info: OAuth credentials dictionary.
            form_schema: Form schema with title, description, and fields.
            create_upload_folder: Whether to create a Drive folder for uploads.

        Returns:
            dict: Response with form_id, responder_url, edit_url.
        """
        return _call_tool_sync(
            "create_google_form",
            {
                "credentials_info": credentials_info,
                "form_schema": form_schema,
                "create_upload_folder": create_upload_folder,
            },
            self.timeout,
        )

    def list_user_forms(
        self,
        credentials_info: dict,
        max_results: int = 20,
    ) -> Any:
        """List Google Forms owned by the authenticated user.

        Args:
            credentials_info: OAuth credentials dictionary.
            max_results: Maximum number of forms to return.

        Returns:
            dict: Response with forms list and count.
        """
        return _call_tool_sync(
            "list_user_forms",
            {
                "credentials_info": credentials_info,
                "max_results": max_results,
            },
            self.timeout,
        )

    def get_form_details(
        self,
        credentials_info: dict,
        form_id: str,
    ) -> Any:
        """Get detailed information about a specific Google Form.

        Args:
            credentials_info: OAuth credentials dictionary.
            form_id: Google Form ID.

        Returns:
            dict: Form details including title, description, items.
        """
        return _call_tool_sync(
            "get_form_details",
            {
                "credentials_info": credentials_info,
                "form_id": form_id,
            },
            self.timeout,
        )


def get_mcp_helper(
    server_url: Optional[str] = None, timeout: float = 30.0
) -> MCPHelper:
    return MCPHelper(server_url=server_url, timeout=timeout)
