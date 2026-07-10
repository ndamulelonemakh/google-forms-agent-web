import json
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from datetime import datetime
from loguru import logger
from googleapiclient.errors import HttpError

from app.models import SimpleForm, QuestionType
from app.config import settings


def create_drive_folder_for_form(drive_service, form_title: str, form_id: str) -> str | None:
    folder_name = f"{form_title} - File Uploads ({form_id[:10]}...)" 
    # Limit folder name length (Google Drive has limits, though not strictly 255 everywhere)
    max_folder_name_len = 200
    if len(folder_name) > max_folder_name_len:
        folder_name = folder_name[:max_folder_name_len]

    file_metadata = {"name": folder_name, "mimeType": "application/vnd.google-apps.folder"}
    try:
        folder = drive_service.files().create(body=file_metadata, fields="id").execute()
        folder_id = folder.get("id")
        logger.info(f"Created Drive folder '{folder_name}' with ID: {folder_id} for form {form_id}")
        return folder_id
    except HttpError as e:
        logger.error(f"Failed to create Drive folder for form {form_id}: {e}")
        if not settings.DEFAULT_UPLOAD_FOLDER_ID:
            raise ValueError(
                "Failed to create a dedicated upload folder and no default folder ID is set in the config."
            )
        logger.warning(
            f"Using default upload folder ID {settings.DEFAULT_UPLOAD_FOLDER_ID} for form {form_id}."
        )
        return settings.DEFAULT_UPLOAD_FOLDER_ID


def create_form(credentials: Credentials, form_data: SimpleForm) -> dict:
    """Creates a new Google Form based on the provided form data."""

    forms_service = build("forms", "v1", credentials=credentials)

    new_form_info = {
        "info": {
            "title": form_data.title,
            "documentTitle": form_data.title,  # documentTitle is usually the same as title
        }
    }
    logger.info(f"Creating new form:\n{new_form_info}")
    created_form_result = forms_service.forms().create(body=new_form_info).execute()
    form_id = created_form_result["formId"]
    logger.info(f"Form created ok: {form_id=}")

    upload_folder_id = None
    if any(field.type == QuestionType.FILE_UPLOAD_QUESTION for field in form_data.fields):
        logger.info(f"Form {form_id} contains file upload questions. Creating a dedicated Drive folder.")
        drive_service = build("drive", "v3", credentials=credentials)
        upload_folder_id = create_drive_folder_for_form(drive_service, form_data.title, form_id)
        if not upload_folder_id:
            logger.warning(
                f"Proceeding without a dedicated upload folder for form {form_id} due to creation error."
            )

    logger.info(f"Adding fields to form {form_id} with batchUpdate. Using upload folder: {upload_folder_id}")
    update_requests = []
    form_items_payload = form_data.to_google_form(form_id, upload_folder_id=upload_folder_id)

    for idx, item_request in enumerate(form_items_payload["items"]):
        update_requests.append(
            {
                "createItem": {"item": item_request, "location": {"index": idx}},
            }
        )

    update_requests.append(
        {
            "updateFormInfo": {
                "info": {
                    "description": form_data.description or form_data.title,
                },
                "updateMask": "description",
            }
        }
    )

    batch_update_body = {"requests": update_requests}
    try:
        batch_result = forms_service.forms().batchUpdate(formId=form_id, body=batch_update_body).execute()
        logger.info(f"batchUpdate for form {form_id} successful: {batch_result}")
        final_response = batch_result
        final_response["formId"] = form_id
        final_response["responderUri"] = created_form_result.get("responderUri")
        final_response["uploadFolderId"] = upload_folder_id
        return final_response
    except HttpError as e:
        logger.exception(f"Batch update for form {form_id} failed: {e}. Request body: {batch_update_body}")
        raise


if __name__ == "__main__":
    creds = None
    test_title = f"My-New-Form-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    with open(".google/credentials.json", "r") as token_file:
        d = json.load(token_file)
        creds = Credentials.from_authorized_user_info(d)

    with open("./docs/test_data.json", "r") as form_file:
        test_data = SimpleForm.from_dict(json.load(form_file))
        logger.debug("Test data loaded ok")

    print(test_data)
    print("---")
    print(test_data.to_google_form("1234"))

    test_data.title = test_title
    res = create_form(creds, test_data)
    print(type(res))
