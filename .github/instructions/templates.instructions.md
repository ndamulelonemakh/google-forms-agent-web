---
applyTo: "app/templates/**/*.html"
---

# HTML Template Instructions

When working with Jinja2 templates in this project:

## Framework
- Uses Jinja2 templating via Flask
- Base template: `app/templates/base.html`
- Extend base: `{% extends "base.html" %}`

## Bootstrap 5
- Use Bootstrap 5 classes for styling
- Bootstrap CSS/JS loaded from `app/static/`
- Prefer Bootstrap utilities over custom CSS

## Template Blocks
```html
{% extends "base.html" %}

{% block title %}Page Title{% endblock %}

{% block content %}
<div class="container">
    <!-- Page content -->
</div>
{% endblock %}
```

## Forms
- Use `{{ form.csrf_token }}` for CSRF protection
- Use Bootstrap form classes: `form-control`, `form-label`, `btn`
- Display flash messages with `get_flashed_messages()`

## Security
- Escape user content: `{{ user_input | e }}`
- Use `url_for()` for links: `{{ url_for('route_name') }}`
- Never output raw HTML from user input

## Accessibility
- Include proper `alt` text for images
- Use semantic HTML elements
- Ensure form labels are properly associated
