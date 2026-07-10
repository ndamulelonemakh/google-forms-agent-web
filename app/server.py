from datetime import timedelta

import google_auth_oauthlib.flow
from flask import Flask, request, redirect, session, render_template, url_for
from flask_wtf.csrf import CSRFProtect
from loguru import logger
from werkzeug.exceptions import HTTPException

import app.services as services
from app.config import settings

app = Flask(__name__, static_folder='static', template_folder='templates')

app.secret_key = settings.AUTH_SECRET
app.config.update(
    SESSION_COOKIE_SECURE=True,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(hours=1),
    WTF_CSRF_TIME_LIMIT=3600,  # 1 hour CSRF token validity
)

csrf = CSRFProtect(app)


CLIENT_SECRETS_FILE = settings.GOOGLE_CREDENTIALS_FILE
SCOPES = [
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/forms.body",
]

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/login")
def login():
    # Learn more: https://developers.google.com/identity/protocols/oauth2/web-server
    flow = google_auth_oauthlib.flow.Flow.from_client_secrets_file(
        client_secrets_file=CLIENT_SECRETS_FILE, scopes=SCOPES
    )

    flow.redirect_uri = settings.AUTH_CALLBACK_URL  # Make sure this matches the redirect URI in Google console
    authorization_url, state = flow.authorization_url(
        # Recommended, enable offline access so that you can refresh an access token without
        # re-prompting the user for permission. Recommended for web server apps.
        access_type="offline",
        # Optional, enable incremental authorization. Recommended as a best practice.
        include_granted_scopes="false",
        prompt="consent",
    )
    session["state"] = state
    session["code_verifier"] = flow.code_verifier
    return redirect(authorization_url)


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


@app.route("/callback")
def callback():
    state = session.get("state")
    code_verifier = session.get("code_verifier")
    flow = google_auth_oauthlib.flow.Flow.from_client_secrets_file(
        client_secrets_file=CLIENT_SECRETS_FILE,
        scopes=SCOPES,
        state=state,
        code_verifier=code_verifier,
        autogenerate_code_verifier=False,
    )
    flow.redirect_uri = settings.AUTH_CALLBACK_URL
    try:
        authorization_response = request.url
        flow.fetch_token(authorization_response=authorization_response)

        session["credentials"] = services.credentials_to_dict(flow.credentials)
        session.pop("code_verifier", None)
        services.cache_credentials(services.credentials_to_dict(flow.credentials))
        return redirect("/dashboard")
    except Exception as e:
        logger.error(f"Google Authentication failed: {e}", exc_info=True)
        return "Authentication failed. Please try again."


@app.route("/dashboard")
def dashboard():
    creds = services.get_credentials()
    if not creds or not creds.valid:
        return redirect("/login")

    try:
        forms_list = services.list_forms(creds)
        profile_data = services.get_user_profile(creds)

        return render_template("dashboard.html", forms=forms_list, profile=profile_data)
    except Exception as e:
        logger.error(f"Unable to load users dashboard: {e}", exc_info=True)
        return "An error occurred while loading the dashboard. Please try again later."


@app.route("/new", methods=["GET"])
def new_form():
    creds = services.get_credentials()
    if not creds or not creds.valid:
        return redirect("/login")
    return render_template("new.html")


@app.route("/create_form", methods=["POST"])
def create_form():
    creds = services.get_credentials()
    if not creds or not creds.valid:
        return redirect("/login")

    try:
        form_data = request.form
        uploaded_file = request.files.get("template") if "template" in request.files else None

        success, result = services.handle_form_submission(creds, form_data, uploaded_file)
        if not success:
            logger.error(result)
            return "Unfortunately, an error occurred while creating the form, please try again later."

        return redirect(url_for("forms_home", message="Your form is being created. See status below."))
    except Exception as e:
        logger.exception(f"Error creating form: {e}")
        return "Unfortunately, an error occurred while creating the form, please try again later."


@app.route("/forms", methods=["GET"])
def forms_home():
    creds = services.get_credentials()
    if not creds or not creds.valid:
        return redirect("/login")

    try:
        forms_list = services.list_forms(creds)
        message = request.args.get("message", "")
        return render_template("forms.html", forms=forms_list, message=message)
    except Exception as e:
        logger.error(f"Unable to load forms list: {e}", exc_info=True)
        return "An error occurred while loading the forms list. Please try again later."


@app.errorhandler(Exception)
def handle_exception(e):
    if isinstance(e, HTTPException):
        return e
    logger.exception("Unhandled exception")
    return render_template("error.html", error_message="An unexpected error occurred."), 500


if settings.FLASK_ENV == "development":
    if __name__ == "__main__":
        app.run(debug=True, host="0.0.0.0", ssl_context=(".ssl/cert.pem", ".ssl/key.pem"))
