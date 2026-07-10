devssl:
	mkdir -p .ssl
	openssl req -x509 -newkey rsa:4096 -nodes -out .ssl/cert.pem -keyout .ssl/key.pem -days 365

install:
	uv sync

setup: install devssl

dev:
	FLASK_ENV=development FLASK_DEBUG=1 \
	uv run flask --app app.server:app run --cert .ssl/cert.pem --key .ssl/key.pem --reload --debug

lint:
	uv run ruff check app/

format:
	uv run ruff check app/ --fix

test:
	PYTHONPATH=. uv run pytest app/tests/ -v
