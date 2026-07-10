import hashlib
import io
import re
from datetime import datetime, UTC
from pathlib import Path
from typing import Optional

import google.oauth2.credentials
from docx import Document as DocxDocument
from firebase_admin import firestore
from flask import session
from googleapiclient.discovery import build
from loguru import logger
from pypdf import PdfReader
from werkzeug.utils import secure_filename

import app.google_forms as google_forms
from app.config import db_client
from app.mcp_client import (
    MCPConnectionError,
    MCPTimeoutError,
    MCPToolError,
    get_mcp_helper,
)
from app.models import SimpleForm

ALLOWED_EXTENSIONS = {'pdf', 'docx', 'png', 'jpg', 'jpeg', 'webp'}
MAX_COLLISION_ATTEMPTS = 1000
MAX_FILE_SIZE_MB = 20
MAX_FILE_SIZE_BYTES = MAX_FILE_SIZE_MB * 1024 * 1024


def credentials_to_dict(credentials):
    return {
        "token": credentials.token,
        "refresh_token": credentials.refresh_token,
        "token_uri": credentials.token_uri,
        "client_id": credentials.client_id,
        "client_secret": credentials.client_secret,
        "scopes": credentials.scopes,
    }


def get_credentials():
    creds_dict = session.get("credentials")
    if creds_dict:
        return google.oauth2.credentials.Credentials(**creds_dict)
    return None


def cache_credentials(creds_dict):
    """Securely cache credentials to current users session
    """
    if creds_dict:
        session["credentials"] = creds_dict
        session.permanent = True
        logger.info("User credentials saved to secure session")
    else:
        logger.warning("Attempted to save empty credentials")


def get_user_profile(creds):
    service = build("people", "v1", credentials=creds)
    profile = service.people().get(resourceName="people/me", personFields="names,emailAddresses,metadata").execute()

    user_id = None
    if profile.get("metadata") and profile["metadata"].get("sources"):
        for source in profile["metadata"]["sources"]:
            if source.get("type") == "PROFILE" and source.get("id"):
                user_id = source["id"]
                break

    name = profile["names"][0]["displayName"] if profile.get("names") else "No name found"
    email = profile["emailAddresses"][0]["value"] if profile.get("emailAddresses") else "No email found"

    return {"name": name, "email": email, "id": user_id}


def sanitize_db_user_key(email: str) -> str:
    """
    Sanitize user email for use as Firestore document ID.
    Firestore document IDs cannot contain certain characters.
    """
    if not email:
        raise ValueError("Email cannot be empty")
    
    sanitized = email.replace("@", "_at_").replace(".", "_dot_")
    sanitized = hashlib.sha256(sanitized.encode()).hexdigest()[:50]
    return sanitized


def sanitize_exception_message(exc_msg, max_length=500):
    """
    Sanitize exception messages to prevent sensitive data leakage in logs.
    """
    if not exc_msg:
        return "Unknown error occurred"
    
    sensitive_patterns = [
        r'token["\s]*[:=]["\s]*[A-Za-z0-9_-]+',
        r'key["\s]*[:=]["\s]*[A-Za-z0-9_-]+',
        r'secret["\s]*[:=]["\s]*[A-Za-z0-9_-]+',
        r'password["\s]*[:=]["\s]*\S+',
    ]
    
    sanitized = str(exc_msg)
    for pattern in sensitive_patterns:
        sanitized = re.sub(pattern, '[REDACTED]', sanitized, flags=re.IGNORECASE)
    
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length] + "... [TRUNCATED]"
    
    return sanitized



def validate_uploaded_file(uploaded_file):
    if not uploaded_file or not uploaded_file.filename:
        return True, None, None, None, None

    original_filename = uploaded_file.filename
    safe_filename = secure_filename(original_filename)

    if not safe_filename:
        logger.warning("Invalid filename provided after sanitization.")
        return False, "Invalid filename provided.", None, None, None

    file_extension = safe_filename.rsplit('.', 1)[1].lower() if '.' in safe_filename else ''
    if file_extension not in ALLOWED_EXTENSIONS:
        logger.warning(f"File type not allowed: {file_extension}. Allowed: {ALLOWED_EXTENSIONS}")
        return False, f"File type not allowed. Allowed types: {', '.join(ALLOWED_EXTENSIONS)}", None, None, None

    uploaded_file.seek(0)
    file_bytes = uploaded_file.read(MAX_FILE_SIZE_BYTES + 1)
    uploaded_file.seek(0)

    if len(file_bytes) > MAX_FILE_SIZE_BYTES:
        logger.warning(f"File size exceeds {MAX_FILE_SIZE_MB}MB limit: {len(file_bytes)} bytes for {safe_filename}")
        return False, f"File size exceeds {MAX_FILE_SIZE_MB}MB limit.", None, None, None

    return True, None, safe_filename, file_extension, file_bytes


def extract_file_content(file_bytes, file_extension, safe_filename):
    file_stream = io.BytesIO(file_bytes)
    extracted_content = None

    try:
        if file_extension == 'pdf':
            reader = PdfReader(file_stream)
            text_parts = [page.extract_text() for page in reader.pages if page.extract_text()]
            extracted_content = "\n".join(text_parts).strip()
            if not extracted_content:
                extracted_content = "PDF file contains no extractable text."
                logger.info(f"No text extracted from PDF: {safe_filename}")
        elif file_extension == 'docx':
            doc = DocxDocument(file_stream)
            text_parts = [p.text for p in doc.paragraphs if p.text]
            extracted_content = "\n".join(text_parts).strip()
            if not extracted_content:
                extracted_content = "DOCX file contains no extractable text."
                logger.info(f"No text extracted from DOCX: {safe_filename}")
        elif file_extension in {'png', 'jpg', 'jpeg', 'gif', 'webp'}:
            extracted_content = f"Image file: {safe_filename}, type: {file_extension}. Ready for vision model."
            logger.info(f"Image file detected: {safe_filename}, type: {file_extension}")
        return extracted_content, None
    except Exception as e:
        error_msg = sanitize_exception_message(str(e))
        logger.error(f"Error extracting content from {file_extension.upper()} {safe_filename}: {error_msg}")
        return None, f"Error processing {file_extension.upper()} file. Details: {error_msg}"


def save_uploaded_file(file_bytes, safe_filename):
    try:
        ts = datetime.now().strftime("%Y%m%d%H%M%S")
        uploads_dir = Path(".uploads")
        uploads_dir.mkdir(mode=0o755, exist_ok=True)

        if len(safe_filename) > 100:
            name, ext = safe_filename.rsplit('.', 1) if '.' in safe_filename else (safe_filename, '')
            max_name_len = 95 - (len(ts) + 1 + 5)  # 5 for potential _counter and dot
            safe_filename = f"{name[:max_name_len]}.{ext}" if ext else name[:max_name_len]

        dest_filename_base = f"{ts}_{safe_filename}"
        dest_filename = uploads_dir / dest_filename_base
        counter = 1

        while dest_filename.exists():
            name_part, ext_part = dest_filename_base.rsplit('.', 1) if '.' in dest_filename_base else (
                dest_filename_base, '')
            new_name = f"{name_part}_{counter}{'.' + ext_part if ext_part else ''}"
            dest_filename = uploads_dir / new_name
            counter += 1
            if counter > MAX_COLLISION_ATTEMPTS:
                logger.error(
                    f"Could not create unique filename for {safe_filename} after {MAX_COLLISION_ATTEMPTS} attempts.")
                return False, "Could not create unique filename after multiple attempts."

        with open(dest_filename, "wb") as f:
            f.write(file_bytes)

        uploaded_file_path = str(dest_filename)
        logger.info(f"File uploaded securely: {safe_filename} to {uploaded_file_path}")
        return True, uploaded_file_path

    except Exception as e:
        error_msg = sanitize_exception_message(str(e))
        logger.exception(f"Error saving uploaded file {safe_filename}: {error_msg}")
        return False, "Error saving uploaded file. Please try again."


def process_uploaded_file(uploaded_file):
    if not uploaded_file or not uploaded_file.filename:
        return True, None, None, None, None

    is_valid, error_message, safe_filename, file_extension, file_bytes = validate_uploaded_file(uploaded_file)
    if not is_valid:
        return False, error_message, None, None, None

    extracted_content, extraction_error = extract_file_content(file_bytes, file_extension, safe_filename)
    if extraction_error:
        return False, extraction_error, None, None, None

    save_success, result = save_uploaded_file(file_bytes, safe_filename)
    if not save_success:
        return False, result, None, None, None

    uploaded_file_path = result
    return True, None, uploaded_file_path, extracted_content, safe_filename



def check_duplicate_form(user_key, form_title):
    if not db_client or not db_client.db:
        logger.info("Firestore client not available; skipping duplicate form check")
        return False, None

    user_forms_collection = f"users/{user_key}/forms"
    try:
        title_filter = firestore.FieldFilter("title", "==", form_title)
        query = db_client.db.collection(user_forms_collection).where(filter=title_filter).limit(1)
        existing_forms = list(query.stream())

        if existing_forms:
            logger.info(f"Duplicate form title detected: {form_title}")
            return True, f"A form with the title '{form_title}' already exists. Please use a different title."

        return False, None
    except Exception as e:
        error_msg = sanitize_exception_message(str(e))
        logger.error(f"Error checking for duplicate forms: {error_msg}")
        return False, "Error checking for existing forms. Please try again."


def save_form_metadata(user_key, user_email, form_obj, google_form_id, response, uploaded_file_path, sanitized_data):
    if not db_client or not db_client.db:
        logger.info("Firestore client not available; skipping form metadata persistence")
        return False

    user_forms_collection = f"users/{user_key}/forms"
    try:
        form_metadata = {
            "title": form_obj.title,
            "description": form_obj.description or "",
            "google_form_id": google_form_id,
            "responder_uri": response.get("responderUri", ""),
            "created_at": datetime.now(UTC).isoformat(),
            "language": sanitized_data.get("language", "en"),
            "enable_validation": sanitized_data.get("enableValidation", False),
            "collect_email": sanitized_data.get("collectEmail", False),
            "user_email": user_email,  # Store for audit purposes
        }

        if response.get("uploadFolderId"):
            form_metadata["upload_folder_id"] = response.get("uploadFolderId")

        if uploaded_file_path:
            form_metadata["template_file"] = uploaded_file_path

        db_client.create_document(user_forms_collection, form_metadata, document_id=google_form_id)
        logger.info(f"Form metadata saved for user {user_key}")
        return True

    except Exception as e:
        error_msg = sanitize_exception_message(str(e))
        logger.error(f"Error saving form metadata: {error_msg}")
        return False


def save_generation_history(user_key, form_title, google_form_id, status="success", error_message=None):
    if not db_client or not db_client.db:
        logger.info("Firestore client not available; skipping generation history persistence")
        return

    user_history_collection = f"users/{user_key}/generation_history"
    try:
        history_entry = {
            "form_title": form_title[:100] if form_title else "Unknown Title",
            "google_form_id": google_form_id,
            "status": status,
            "timestamp": datetime.now(UTC).isoformat(),
        }

        if status == "success":
            history_entry["details"] = f"Successfully created form: {form_title}"
        else:
            history_entry["error_message"] = error_message[:500] if error_message else "Unknown error"

        db_client.create_document(user_history_collection, history_entry)

        # Efficient history cleanup - keep only latest 20 entries
        try:
            old_entries_query = (db_client.db.collection(user_history_collection)
                                 .order_by("timestamp", direction=firestore.Query.DESCENDING)
                                 .offset(20))

            old_entries = list(old_entries_query.stream())
            if old_entries:
                logger.info(f"Cleaning up {len(old_entries)} old history entries for user {user_key}")
                for entry in old_entries:
                    entry.reference.delete()

        except Exception as cleanup_error:
            logger.warning(f"History cleanup failed: {sanitize_exception_message(str(cleanup_error))}")

    except Exception as e:
        error_msg = sanitize_exception_message(str(e))
        logger.error(f"Error saving generation history: {error_msg}")



def list_forms(creds):
    logger.debug("Reading forms using google drive...")
    service = build("drive", "v3", credentials=creds)
    results = (
        service.files()
        .list(q="mimeType='application/vnd.google-apps.form' and trashed = false",
              spaces="drive",
              fields="nextPageToken, files(id, name)")
        .execute()
    )

    items = results.get("files", [])

    if not items:
        logger.info("Forms not found in google drive")
        return []

    logger.debug(f"Found {len(items)} forms from Google Drive")
    form_info = []
    for item in items:
        form_info.append({"title": item["name"], "formId": item["id"]})
    return form_info

def get_all_forms(creds):
    logger.debug("Reading forms using google forms API...")
    service = build("forms", "v1", credentials=creds)
    results = service.forms().list().execute()
    forms = results.get("forms", [])

    if not forms:
        return "No forms found."

    logger.debug(f"Found {len(forms)} forms from Google Forms API")
    form_info = []
    for form in forms:
        form_info.append({"title": form["info"]["title"], "formId": form["formId"]})
    return form_info

def validate_form_input(form_data):
    logger.debug("Validating form input data...")
    errors = []
    sanitized = {}
    
    form_description = form_data.get("formDescription", "").strip()
    if not form_description:
        errors.append("Form description is required")
    elif len(form_description) > 256_000:
        errors.append("Form description is too long (maximum 256000 characters)")
    else:
        sanitized["formDescription"] = re.sub(r'[<>"\']', '', form_description)
    
    language = form_data.get("language", "en").strip()
    sanitized["language"] = re.sub(r'[<>"\']', '', language)
    
    sanitized["enableValidation"] = form_data.get("enableValidation") == "on"
    sanitized["collectEmail"] = form_data.get("collectEmail") == "on"
    
    is_valid = len(errors) == 0
    error_message = "; ".join(errors) if errors else None
    
    return is_valid, error_message, sanitized


def generate_form_via_mcp(
    description: str,
    image_data: Optional[str] = None,
    filename: Optional[str] = None,
) -> SimpleForm:
    """Generate form schema using MCP server.
    
    Args:
        description: Natural language description of the form.
        image_data: Optional base64-encoded image data.
        filename: Optional filename for the image.
        
    Returns:
        SimpleForm: Generated form schema.
        
    Raises:
        MCPConnectionError: When MCP server is unreachable.
        MCPTimeoutError: When request times out.
        MCPToolError: When MCP tool returns an error.
    """
    mcp = get_mcp_helper()
    result = mcp.generate_form(description, image_data, filename)
    
    if result.get("status") == "success" and "form" in result:
        form_data = result["form"]
        return SimpleForm.from_dict(form_data)
    
    error_msg = result.get("error", "Failed to generate form")
    raise MCPToolError(error_msg)


def create_google_form_via_mcp(
    credentials_info: dict,
    form_schema: SimpleForm,
    create_upload_folder: bool = True,
) -> dict:
    """Create Google Form using MCP server.
    
    Args:
        credentials_info: OAuth credentials dictionary.
        form_schema: SimpleForm object with form structure.
        create_upload_folder: Whether to create Drive folder for uploads.
        
    Returns:
        dict: Response with form_id, responder_url, edit_url.
        
    Raises:
        MCPConnectionError: When MCP server is unreachable.
        MCPTimeoutError: When request times out.
        MCPToolError: When MCP tool returns an error.
    """
    mcp = get_mcp_helper()
    schema_dict = form_schema.model_dump()
    result = mcp.create_google_form(credentials_info, schema_dict, create_upload_folder)
    
    if result.get("status") == "success":
        return {
            "formId": result.get("form_id"),
            "responderUri": result.get("responder_url"),
            "editUrl": result.get("edit_url"),
            "uploadFolderId": result.get("upload_folder_id"),
        }
    
    error_msg = result.get("error", "Failed to create form")
    raise MCPToolError(error_msg, result.get("error_code"))


def list_forms_via_mcp(credentials_info: dict, max_results: int = 20) -> list:
    """List user's Google Forms using MCP server.
    
    Args:
        credentials_info: OAuth credentials dictionary.
        max_results: Maximum number of forms to return.
        
    Returns:
        list: List of form summaries.
        
    Raises:
        MCPConnectionError: When MCP server is unreachable.
        MCPTimeoutError: When request times out.
        MCPToolError: When MCP tool returns an error.
    """
    mcp = get_mcp_helper()
    result = mcp.list_user_forms(credentials_info, max_results)
    
    if result.get("status") == "success":
        forms = result.get("forms", [])
        return [{"title": f.get("title"), "formId": f.get("id")} for f in forms]
    
    error_msg = result.get("error", "Failed to list forms")
    raise MCPToolError(error_msg, result.get("error_code"))


def handle_form_submission(creds, form_data, uploaded_file=None):
    """
    Receives user submited data and an optional file upload with requirments on what to include in Google Form.

    Args:
        creds: Google API credentials
        form_data: Form submission data from flask request
        uploaded_file: Optional file uploaded with the form

    Returns:
        tuple: (success, response)
    """
    try:
        is_valid, validation_error, sanitized_data = validate_form_input(form_data)
        if not is_valid:
            logger.warning(f"Form validation failed: {validation_error}")
            return False, f"Invalid input: {validation_error}"

        user_profile = get_user_profile(creds)
        user_email = user_profile.get("email")

        if not user_email:
            logger.warning("User email not found, cannot proceed with DB operations")
            return False, "User email not found. Cannot save form."

        user_key = sanitize_db_user_key(user_email)
        form_description = sanitized_data.get("formDescription")
        file_success, file_error, uploaded_file_path, extracted_file_content, safe_filename = process_uploaded_file(
            uploaded_file)
        if not file_success:
            return False, file_error

        try:
            full_description = form_description
            if extracted_file_content:
                full_description = f"{form_description}\n\nFile content:\n{extracted_file_content}"
            form_obj = generate_form_via_mcp(full_description)
            logger.info(f"[MCP] Form generated successfully: {form_obj.title}")
        except (MCPConnectionError, MCPTimeoutError, MCPToolError) as e:
            logger.exception(f"MCP form generation failed: {e}")
            return False, str(e)

        is_duplicate, duplicate_error = check_duplicate_form(user_key, form_obj.title)
        if is_duplicate:
            return False, duplicate_error
        
        try:
            response = google_forms.create_form(creds, form_data=form_obj)
            logger.info(f"Google Form created successfully: {response.get('formId')}")
            google_form_id = response.get("formId")
            if not google_form_id:
                logger.error("Google Form created but no formId returned")
                return False, "Error creating Google Form: No form ID returned"
        except Exception as e:
            error_msg = sanitize_exception_message(str(e))
            logger.error(f"Error creating Google Form: {error_msg}")
            save_generation_history(user_key, form_obj.title, None, "failure",
                                    f"Google Form creation failed: {error_msg}")
            return False, "Error creating Google Form. Please try again."

        metadata_saved = save_form_metadata(
            user_key, user_email, form_obj, google_form_id,
            response, uploaded_file_path, sanitized_data
        )
        save_generation_history(user_key, form_obj.title, google_form_id)
        return True, response

    except Exception as e:
        sanitized_error = sanitize_exception_message(str(e))
        logger.exception(f"Error in form submission: {sanitized_error}")

        if 'user_key' in locals() and 'form_obj' in locals() and user_key:
            form_title = form_obj.title if 'form_obj' in locals() else form_data.get("formDescription",
                                                                                     "Unknown Title")[:100]
            save_generation_history(user_key, form_title, None, "failure", sanitized_error)

        return False, "An error occurred while creating your form. Please try again."
