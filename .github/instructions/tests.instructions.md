---
applyTo: "app/tests/**/*.py"
---

# Test Code Instructions

When writing tests in this project:

## Framework
- Use `pytest` as the testing framework
- Tests should be in `app/tests/` directory
- Test file names must start with `test_`

## Structure
```python
import pytest
from app.server import app

@pytest.fixture
def client():
    """Create test client."""
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client

def test_feature_description(client):
    """Test that feature works as expected."""
    # Arrange
    expected = "value"
    
    # Act
    response = client.get("/endpoint")
    
    # Assert
    assert response.status_code == 200
```

## Mocking External Services
- Mock Google APIs (Forms, Drive, OAuth)
- Mock Gemini/Pydantic AI agent calls
- Use `unittest.mock.patch` or `pytest-mock`

## Assertions
- Use plain `assert` statements (pytest style)
- Be specific in assertions
- Test both success and failure cases

## Test Naming
- Use descriptive names: `test_create_form_with_valid_input`
- Include the scenario being tested
- Prefix with `test_`
