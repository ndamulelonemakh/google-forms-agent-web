---
applyTo: "**/*.py"
---

# Python Code Instructions

When writing Python code in this project:

## Type Hints
- Include type hints for all function parameters and return values
- Use `Optional[T]` or `T | None` for nullable types
- Use `List`, `Dict`, `Tuple` from typing module

## Imports
- Standard library imports first
- Third-party imports second
- Local imports last
- Use absolute imports: `from app.models import SimpleForm`

## Pydantic Patterns
- Inherit from `pydantic.BaseModel`
- Use `Field()` for validation constraints and aliases
- Set `model_config = ConfigDict(extra="ignore")` when appropriate
- Use `model_dump()` instead of deprecated `.dict()`
- Use `model_validate()` instead of deprecated `.parse_obj()`

## Logging
- Import: `from loguru import logger`
- Use `logger.info()`, `logger.error()`, `logger.exception()`, `logger.debug()`
- Never use `print()` for logging

## Error Handling
- Use try/except with specific exception types when possible
- Log exceptions with `logger.exception()` for stack traces
- Re-raise or return appropriate error responses

## Flask-Specific
- Access request data via `request.form`, `request.args`, `request.json`
- Use `session` for user state (not global variables)
- Return `render_template()` for HTML, `jsonify()` for API responses
- Use `url_for()` for URL generation
