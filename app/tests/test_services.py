import unittest
from pathlib import Path as PyPath  # Use PyPath to avoid conflict with mock Path
from unittest.mock import MagicMock, mock_open, patch

from app.models import SimpleForm  # For mocking generate_form return value
from app.services import MAX_FILE_SIZE_BYTES, handle_form_submission


class TestHandleFormSubmission(unittest.TestCase):

    def setUp(self):
        self.mock_creds = MagicMock()
        self.mock_form_data = {
            'formDescription': 'Test form description',
            'language': 'en',
            'enableValidation': 'on',
            'collectEmail': 'on'
        }
        self.mock_uploaded_file = MagicMock()
        self.mock_uploaded_file.filename = None # Default to no file initially
        self.mock_uploaded_file.read = MagicMock()
        self.mock_uploaded_file.seek = MagicMock()


        # Patch external dependencies
        self.mock_db_client_patch = patch('app.services.db_client')
        self.mock_google_forms_create_patch = patch('app.services.google_forms.create_form')
        self.mock_generate_form_patch = patch('app.services.generate_form_via_mcp')
        self.mock_get_user_profile_patch = patch('app.services.get_user_profile')
        self.mock_secure_filename_patch = patch('app.services.secure_filename')
        self.mock_datetime_patch = patch('app.services.datetime')
        self.mock_path_patch = patch('app.services.Path') # Mocking the Path class from pathlib
        self.mock_open_patch = patch("builtins.open", mock_open())
        self.mock_pypdf_patch = patch('app.services.PdfReader')
        self.mock_docx_patch = patch('app.services.DocxDocument')

        # Start patches
        self.mock_db_client = self.mock_db_client_patch.start()
        self.mock_google_forms_create = self.mock_google_forms_create_patch.start()
        self.mock_generate_form = self.mock_generate_form_patch.start()
        self.mock_get_user_profile = self.mock_get_user_profile_patch.start()
        self.mock_secure_filename = self.mock_secure_filename_patch.start()
        self.mock_datetime = self.mock_datetime_patch.start()
        self.mock_path_constructor = self.mock_path_patch.start() # This is the Path class itself
        self.mock_builtin_open = self.mock_open_patch.start()
        self.mock_pdf_reader = self.mock_pypdf_patch.start()
        self.mock_docx_document = self.mock_docx_patch.start()


        # Configure default mock behaviors
        self.mock_get_user_profile.return_value = {'email': 'test@example.com', 'name': 'Test User', 'id': '123'}
        self.mock_db_client.db.collection().where().limit().stream.return_value = [] # No duplicate forms
        self.mock_generate_form.return_value = SimpleForm(
            title="Generated Test Form",
            description="Desc",
            is_quiz=False,
            fields=[],
        )
        self.mock_google_forms_create.return_value = {'formId': 'fake_form_id', 'responderUri': 'fake_uri'}

        # Default secure_filename just returns the filename as is for most tests
        self.mock_secure_filename.side_effect = lambda f: f if f else ""

        # Mock datetime
        mock_now = MagicMock()
        mock_now.strftime.return_value = '20230101000000'
        self.mock_datetime.now.return_value = mock_now

        # Mock Path object interactions
        # Path() constructor returns a mock path instance
        self.mock_path_instance = MagicMock(spec=PyPath) # Use spec for better mocking
        self.mock_path_instance.exists.return_value = False # Default: file/dir does not exist
        self.mock_path_instance.is_file.return_value = True
        self.mock_path_instance.mkdir = MagicMock()
        self.mock_dest_path = MagicMock(spec=PyPath)
        self.mock_dest_path.exists.return_value = False
        self.mock_dest_path.__str__.return_value = ".uploads/20230101000000_uploaded_file"
        self.mock_path_instance.__truediv__.return_value = self.mock_dest_path
        self.mock_path_constructor.return_value = self.mock_path_instance


    def tearDown(self):
        self.mock_db_client_patch.stop()
        self.mock_google_forms_create_patch.stop()
        self.mock_generate_form_patch.stop()
        self.mock_get_user_profile_patch.stop()
        self.mock_secure_filename_patch.stop()
        self.mock_datetime_patch.stop()
        self.mock_path_patch.stop()
        self.mock_open_patch.stop()
        self.mock_pypdf_patch.stop()
        self.mock_docx_patch.stop()

    def test_handle_submission_with_pdf_file(self):
        filename = "test.pdf"
        pdf_content_bytes = b"Dummy PDF content bytes"
        extracted_text = "Extracted PDF text"

        self.mock_uploaded_file.filename = filename
        self.mock_uploaded_file.read.return_value = pdf_content_bytes

        mock_pdf_reader_instance = self.mock_pdf_reader.return_value
        mock_page = MagicMock()
        mock_page.extract_text.return_value = extracted_text
        mock_pdf_reader_instance.pages = [mock_page]

        success, result = handle_form_submission(self.mock_creds, self.mock_form_data, self.mock_uploaded_file)

        self.assertTrue(success)
        self.assertEqual(result.get('formId'), 'fake_form_id')
        self.mock_uploaded_file.read.assert_called_once_with(MAX_FILE_SIZE_BYTES + 1)
        self.mock_pdf_reader.assert_called_once()
        self.mock_generate_form.assert_called_once()
        args, kwargs = self.mock_generate_form.call_args
        self.assertIn(self.mock_form_data["formDescription"], args[0])
        self.assertIn(extracted_text, args[0])
        self.assertEqual(kwargs, {})

    def test_handle_submission_with_docx_file(self):
        filename = "test.docx"
        docx_content_bytes = b"Dummy DOCX content bytes"
        extracted_text = "Extracted DOCX text"

        self.mock_uploaded_file.filename = filename
        self.mock_uploaded_file.read.return_value = docx_content_bytes

        mock_docx_doc_instance = self.mock_docx_document.return_value
        mock_paragraph = MagicMock()
        mock_paragraph.text = extracted_text
        mock_docx_doc_instance.paragraphs = [mock_paragraph]

        success, result = handle_form_submission(self.mock_creds, self.mock_form_data, self.mock_uploaded_file)

        self.assertTrue(success)
        self.assertEqual(result.get('formId'), 'fake_form_id')
        self.mock_docx_document.assert_called_once()
        self.mock_generate_form.assert_called_once()
        args, kwargs = self.mock_generate_form.call_args
        self.assertIn(self.mock_form_data["formDescription"], args[0])
        self.assertIn(extracted_text, args[0])
        self.assertEqual(kwargs, {})

    def test_handle_submission_with_image_file(self):
        filename = "test.png"
        image_content_bytes = b"dummy image bytes"

        self.mock_uploaded_file.filename = filename
        self.mock_uploaded_file.read.return_value = image_content_bytes

        success, result = handle_form_submission(self.mock_creds, self.mock_form_data, self.mock_uploaded_file)

        self.assertTrue(success)
        self.assertEqual(result.get('formId'), 'fake_form_id')
        self.mock_generate_form.assert_called_once()
        args, kwargs = self.mock_generate_form.call_args
        expected_placeholder = f"Image file: {filename}, type: png. Ready for vision model."
        self.assertIn(expected_placeholder, args[0])
        self.assertEqual(kwargs, {})

    def test_file_type_not_allowed(self):
        self.mock_uploaded_file.filename = "test.txt" # .txt is not in default ALLOWED_EXTENSIONS
        self.mock_uploaded_file.read.return_value = b"text content"

        success, message = handle_form_submission(self.mock_creds, self.mock_form_data, self.mock_uploaded_file)

        self.assertFalse(success)
        self.assertIn("File type not allowed", message)
        self.mock_generate_form.assert_not_called()

    def test_file_size_exceeds_limit(self):
        self.mock_uploaded_file.filename = "large_file.pdf"
        # Create bytes slightly larger than the limit
        oversized_content = b"a" * (MAX_FILE_SIZE_BYTES + 1)
        self.mock_uploaded_file.read.return_value = oversized_content

        success, message = handle_form_submission(self.mock_creds, self.mock_form_data, self.mock_uploaded_file)

        self.assertFalse(success)
        self.assertIn("File size exceeds", message)
        self.mock_generate_form.assert_not_called()

    def test_filename_sanitization_and_uniqueness(self):
        original_filename = "test file with spaces & chars.pdf"
        sanitized_filename = "test_file_with_spaces_chars.pdf"

        self.mock_uploaded_file.filename = original_filename
        self.mock_uploaded_file.read.return_value = b"some pdf content"

        self.mock_secure_filename.return_value = sanitized_filename

        # Mock Path().exists() to simulate file collision for the first two attempts
        # Path(".uploads") / f"{timestamp}_{sanitized_filename}" -> exists
        # Path(".uploads") / f"{timestamp}_{name}_1.{ext}" -> exists
        # Path(".uploads") / f"{timestamp}_{name}_2.{ext}" -> does not exist

        # We need to mock multiple Path instances, one for .uploads dir, then for each file check
        mock_uploads_dir_path = MagicMock(spec=PyPath)
        mock_file_path1 = MagicMock(spec=PyPath) # Initial name
        mock_file_path2 = MagicMock(spec=PyPath) # name_1.ext
        mock_file_path3 = MagicMock(spec=PyPath) # name_2.ext

        # Path(".uploads")
        mock_uploads_dir_path.mkdir = MagicMock()

        self.mock_path_constructor.return_value = mock_uploads_dir_path
        mock_uploads_dir_path.__truediv__.side_effect = [
            mock_file_path1,
            mock_file_path2,
            mock_file_path3,
        ]

        mock_file_path1.exists.return_value = True  # First attempt (original name) collides
        mock_file_path2.exists.return_value = True  # Second attempt (_1) collides
        mock_file_path3.exists.return_value = False # Third attempt (_2) is unique

        # Mock PdfReader as it's a PDF file
        mock_pdf_reader_instance = self.mock_pdf_reader.return_value
        mock_page = MagicMock()
        mock_page.extract_text.return_value = "PDF content"
        mock_pdf_reader_instance.pages = [mock_page]

        success, result = handle_form_submission(self.mock_creds, self.mock_form_data, self.mock_uploaded_file)

        self.assertTrue(success)
        self.mock_secure_filename.assert_called_with(original_filename)

        # Check that Path(".uploads").mkdir was called
        mock_uploads_dir_path.mkdir.assert_called_with(mode=0o755, exist_ok=True)

        # Check existence calls
        mock_file_path1.exists.assert_called_once()
        mock_file_path2.exists.assert_called_once()
        mock_file_path3.exists.assert_called_once() # Should be checked before writing

        # Check that the file was opened with the unique name
        self.mock_builtin_open.assert_called_with(mock_file_path3, "wb")
        handle = self.mock_builtin_open()
        handle.write.assert_called_once_with(b"some pdf content")

        # Check that generate_form_via_mcp was called with extracted file content
        self.mock_generate_form.assert_called_once()
        args, kwargs = self.mock_generate_form.call_args
        self.assertIn("PDF content", args[0])
        self.assertEqual(kwargs, {})

    def test_handle_submission_succeeds_without_firestore(self):
        with patch("app.services.db_client", None):
            success, result = handle_form_submission(
                self.mock_creds, self.mock_form_data, self.mock_uploaded_file
            )

        self.assertTrue(success)
        self.assertEqual(result.get("formId"), "fake_form_id")
        self.mock_generate_form.assert_called_once_with(
            self.mock_form_data["formDescription"]
        )
        self.mock_google_forms_create.assert_called_once()


if __name__ == '__main__':
    unittest.main()
