# AGENTS.md

> Instructions for AI coding agents working on this repository.

## Project Overview

**Google Forms AI Agent** is a Flask web application that creates Google Forms from natural language instructions using a hosted generation service. The Flask app owns OAuth, validation, Google Forms creation, and optional Firestore persistence.

### Tech Stack
- **Backend**: Flask 3.x with Python 3.11+
- **AI/LLM**: Hosted generation service accessed through `app/mcp_client.py`
- **APIs**: Google Forms API, Google Drive API, OAuth 2.0
- **Data Validation**: Pydantic v2
- **Frontend**: Jinja2 templates with Bootstrap 5
- **Logging**: Loguru

## Setup Commands

```bash
# Install dependencies (requires uv)
uv sync

# Generate SSL certificates for local HTTPS
make devssl

# Full setup (install + SSL)
make setup

# Start development server
make dev
```

## Code Style Guidelines

- **Python version**: 3.11+ (aligned with Docker image)
- **Style guide**: PEP 8 conventions
- **Type hints**: Required for all function signatures and return types
- **Imports**: Use `isort` for sorting, group standard library → third-party → local
- **Formatting**: Use `ruff` for linting and formatting
- **Docstrings**: Google-style docstrings for public functions
- **Logging**: Use `loguru.logger` instead of Python's built-in logging
- **Models**: Use Pydantic `BaseModel` for all data structures
- **Async**: This project uses synchronous Flask; avoid async/await patterns

## Code Patterns to Follow

### Logging
```python
from loguru import logger
logger.info("Processing form request")
logger.error(f"Failed: {error}")
```

### Pydantic Models
```python
from pydantic import BaseModel, Field, ConfigDict

class MyModel(BaseModel):
    model_config = ConfigDict(extra="ignore")
    field: str = Field(..., description="Required field")
```

### Flask Routes
```python
@app.route("/endpoint")
def endpoint():
    if "credentials" not in session:
        return redirect(url_for("login"))
    # ... logic
    return render_template("template.html", data=data)
```

## Testing Instructions

```bash
# Run all tests
PYTHONPATH=. uv run pytest app/tests/

# Run specific test file
uv run pytest app/tests/test_server.py

# Run with verbose output
PYTHONPATH=. uv run pytest -v app/tests/
```

- All new features must include corresponding tests
- Test files go in `app/tests/` directory
- Use pytest fixtures for common test setup
- Mock external APIs (Google Forms API, hosted generation service)

## Architecture Notes

### Core Files
| File | Purpose |
|------|---------|
| `app/server.py` | Flask application, routes, OAuth flow |
| `app/mcp_client.py` | HTTP client for hosted generation service communication |
| `app/models.py` | Pydantic models for Google Forms structures |
| `app/google_forms.py` | Google Forms API interaction logic |
| `app/services.py` | Business logic (form generation via MCP) |
| `app/config.py` | Settings loaded from environment variables |

### Key Models
- `SimpleForm`: Simplified representation of a Google Form
- `SimpleQuestion`: Individual form field with type, options, validation
- `QuestionType`: Enum of supported question types (CHOICE, TEXT, SCALE, DATE, TIME, FILE_UPLOAD, RATING)

### OAuth Flow
1. User clicks "Login" → redirected to Google OAuth consent
2. Callback at `/callback` exchanges code for tokens
3. Tokens stored in session for API calls
4. Forms created via Google Forms API with user's credentials

## Environment Variables

Required variables (see `env.example`):
- `AUTH_SECRET`: Flask secret key for sessions
- `GOOGLE_CREDENTIALS_FILE`: Path to OAuth client credentials JSON
- `AUTH_CALLBACK_URL`: OAuth callback URL (e.g., `https://localhost:5000/callback`)
- `MCP_SERVER_URL`: Hosted generation service URL (pre-filled in `env.example`)
- `MCP_AUTH_SECRET`: Demo JWT obtained from the hosted server's `/client/request-test-token` endpoint

Optional variables:
- `DEFAULT_UPLOAD_FOLDER_ID`: Google Drive folder ID for file uploads
- `FIREBASE_CREDENTIALS_PATH`: Firebase service account path for Firestore persistence

## PR and Commit Guidelines

- Run `PYTHONPATH=. uv run pytest app/tests/` before committing
- Run `uv run ruff check app/` for linting
- Follow conventional commits format:
  - `feat:` new features
  - `fix:` bug fixes
  - `docs:` documentation changes
  - `refactor:` code refactoring
  - `test:` adding/updating tests
- Update `README.md` if adding new endpoints or features
- Do not commit credentials or `.env` files

## Common Tasks

### Form Generation Flow

1. User submits form description on Flask UI
2. Flask app sends description to the hosted generation service via HTTP
3. Hosted generation service returns a form schema
4. Flask creates Google Form using user's OAuth credentials
5. Form URL returned to user

### Adding a New Route
1. Add route function in `app/server.py`
2. Create template in `app/templates/` if needed
3. Add corresponding test in `app/tests/test_server.py`

### Modifying Form Generation

- Form generation logic lives in the hosted generation service (not in this repo)
- Do not change `MCP_SERVER_URL` unless the hosted deployment URL itself changes
- Update `app/mcp_client.py` if changing the MCP API contract

## Security Considerations

- Never log or expose OAuth tokens
- Use CSRF protection (already enabled via Flask-WTF)
- Session cookies are HTTPOnly and Secure
- Validate all user inputs before passing to AI agent
- Sanitize form descriptions to prevent prompt injection
