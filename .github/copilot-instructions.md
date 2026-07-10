# GitHub Copilot Instructions

> Repository-wide instructions for GitHub Copilot.

## Project Context

This is a **Flask + hosted generation service** application for generating Google Forms from natural language descriptions. The Flask app handles OAuth, UI, validation, and Google Forms creation; generation calls go through `app/mcp_client.py`.

## Libraries and Frameworks

- **Flask 3.x**: Web framework (synchronous, no async/await)
- **Pydantic v2**: Data validation and settings management
- **FastMCP client**: HTTP client for the hosted generation service
- **Google APIs**: Forms API, Drive API, OAuth 2.0
- **Loguru**: Logging (use `from loguru import logger`)
- **Bootstrap 5**: Frontend styling (no custom CSS framework)

## Coding Standards

### Python Conventions
- Use `snake_case` for functions, methods, and variables
- Use `PascalCase` for class names
- Use `SCREAMING_SNAKE_CASE` for constants
- Always include type hints for parameters and return values
- Use `Optional[T]` or `T | None` for nullable types
- Prefer early returns to reduce nesting

### Pydantic Models
- Inherit from `pydantic.BaseModel`
- Use `Field()` for validation and aliases
- Set `model_config = ConfigDict(...)` for model configuration
- Use `model_dump()` instead of deprecated `.dict()`

### Flask Routes
- Use `render_template()` for HTML responses
- Use `session` for user state (OAuth tokens)
- Wrap sensitive operations in try/except with proper logging
- Return appropriate HTTP status codes

### Error Handling
- Log errors with `logger.error()` or `logger.exception()`
- Use Flask's `abort()` for HTTP errors
- Create user-friendly error messages in templates

## Code Examples

### Creating a Pydantic Model
```python
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, List

class MyModel(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    name: str
    count: int = Field(default=0, ge=0)
    tags: Optional[List[str]] = None
```

### Flask Route with Error Handling
```python
from flask import render_template, session, redirect, url_for
from loguru import logger

@app.route("/my-route")
def my_route():
    if "credentials" not in session:
        return redirect(url_for("login"))
    
    try:
        result = some_operation()
        return render_template("result.html", data=result)
    except Exception as e:
        logger.exception("Failed to process request")
        return render_template("error.html", message="Something went wrong"), 500
```

### Using the Generation Service
```python
from app.services import generate_form_via_mcp
from app.models import SimpleForm

form: SimpleForm = generate_form_via_mcp(user_prompt)
```

## File Organization

- Routes and server logic → `app/server.py`
- Business logic → `app/services.py`
- Pydantic models → `app/models.py`
- Hosted generation client → `app/mcp_client.py`
- Configuration → `app/config.py`
- Templates → `app/templates/*.html`
- Static assets → `app/static/`
- Tests → `app/tests/`

## What NOT to Do

- Don't use `print()` for logging; use `loguru.logger`
- Don't use `async def` in Flask routes (this is a sync app)
- Don't hardcode credentials or API keys
- Don't use `.dict()` on Pydantic models (deprecated)
- Don't commit `.env` files or credential JSONs
