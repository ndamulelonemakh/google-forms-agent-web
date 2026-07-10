import unittest
from unittest.mock import patch, MagicMock # Added MagicMock
from app.server import CLIENT_SECRETS_FILE, SCOPES, app # Import the Flask app instance

# Ensure settings are loaded if they affect app.secret_key
# from app.config import settings # If settings.AUTH_SECRET is used for app.secret_key

class TestIndexPageButtonDisplay(unittest.TestCase):

    def setUp(self):
        # Configure the app for testing
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False  # Disable CSRF for easier form testing if applicable
        app.config['SERVER_NAME'] = 'localhost.localdomain' # Required for url_for to work in some test contexts without a request context
        app.config['SESSION_COOKIE_SAMESITE'] = None
        app.config['SESSION_COOKIE_SECURE'] = False

        # Set a secret key for session handling in tests if not already set robustly
        if not app.secret_key:
            app.secret_key = 'test_secret_key_for_sessions'

        self.client = app.test_client()

    def tearDown(self):
        # Clean up any session modifications or configurations if necessary
        # For this test, simply ensuring each test runs with a fresh client might be enough
        pass

    def test_index_page_shows_signin_button_when_not_logged_in(self):
        """
        Test that the Google sign-in button is shown and
        'Create Form' button is not shown when the user is not logged in.
        """
        with app.app_context(): # Ensure an app context is available for url_for if used by templates
            response = self.client.get('/')

        self.assertEqual(response.status_code, 200)

        # Check for Google sign-in button content
        # Using parts of the button's appearance (text, classes, specific attributes)
        self.assertIn(b'Get Started with Google', response.data)
        self.assertIn(b'class="cta-button"', response.data) # Check for specific class
        self.assertIn(b'href="/login"', response.data) # Check link to login

        # Check that "Create Form" button is NOT present
        self.assertNotIn(b'Create Your First Form', response.data)
        self.assertNotIn(b'href="/new"', response.data) # Check link to new form page

    def test_index_page_shows_create_form_button_when_logged_in(self):
        """
        Test that the create form button is shown and
        Google sign-in button is not shown when the user is logged in.
        """
        with self.client: # Use the client as a context manager to ensure session handling
            # Simulate a logged-in user by setting session credentials
            with self.client.session_transaction() as sess:
                sess['credentials'] = {'token': 'fake_token', 'scopes': ['openid', 'email', 'profile']} # Mimic actual structure if known

            with app.app_context(): # Ensure app context
                response = self.client.get('/')

        self.assertEqual(response.status_code, 200)

        # Check for create form button content
        self.assertIn(b'Create Your First Form', response.data)
        # Check for the link to /new which uses url_for('new_form') in the template
        # The actual href might be just "/new" or full if SERVER_NAME is used effectively
        self.assertIn(b'href="/new"', response.data)
        self.assertIn(b'class="cta-button"', response.data) # Check for its specific class

        # Check that Google sign-in button is NOT present
        self.assertNotIn(b'Get Started with Google', response.data)
        self.assertNotIn(b'href="/login"', response.data)


class TestOAuthPkceFlow(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        app.config['SESSION_COOKIE_SECURE'] = False
        app.secret_key = app.secret_key or 'test_secret_key_oauth'

        self.client = app.test_client()

    @patch('app.server.google_auth_oauthlib.flow.Flow.from_client_secrets_file')
    def test_login_stores_code_verifier_for_callback(self, mock_from_client_secrets_file):
        mock_flow = MagicMock()
        mock_flow.authorization_url.return_value = ('https://accounts.google.com/o/oauth2/auth', 'state-123')
        mock_flow.code_verifier = 'verifier-123'
        mock_from_client_secrets_file.return_value = mock_flow

        response = self.client.get('/login')

        self.assertEqual(response.status_code, 302)
        with self.client.session_transaction() as sess:
            self.assertEqual(sess['state'], 'state-123')
            self.assertEqual(sess['code_verifier'], 'verifier-123')

    @patch('app.server.services.cache_credentials')
    @patch('app.server.services.credentials_to_dict', return_value={'token': 'fake-token'})
    @patch('app.server.google_auth_oauthlib.flow.Flow.from_client_secrets_file')
    def test_callback_reuses_stored_code_verifier(self, mock_from_client_secrets_file, mock_credentials_to_dict, mock_cache_credentials):
        mock_flow = MagicMock()
        mock_flow.credentials = MagicMock()
        mock_from_client_secrets_file.return_value = mock_flow

        with self.client.session_transaction() as sess:
            sess['state'] = 'state-123'
            sess['code_verifier'] = 'verifier-123'

        response = self.client.get('/callback?state=state-123&code=fake-code&scope=profile')

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.location, '/dashboard')
        mock_from_client_secrets_file.assert_called_once_with(
            client_secrets_file=CLIENT_SECRETS_FILE,
            scopes=SCOPES,
            state='state-123',
            code_verifier='verifier-123',
            autogenerate_code_verifier=False,
        )
        mock_flow.fetch_token.assert_called_once()
        mock_credentials_to_dict.assert_called()
        mock_cache_credentials.assert_called_once_with({'token': 'fake-token'})
        with self.client.session_transaction() as sess:
            self.assertNotIn('code_verifier', sess)


class TestDashboardPage(unittest.TestCase):

    def setUp(self):
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        app.config['SERVER_NAME'] = 'localhost.localdomain'
        app.config['SESSION_COOKIE_SAMESITE'] = None
        app.config['SESSION_COOKIE_SECURE'] = False
        app.secret_key = app.secret_key or 'test_secret_key_dashboard' # Ensure secret key for sessions

        self.client = app.test_client()

        # Patch services used by the /dashboard route
        self.mock_get_credentials_patch = patch('app.server.services.get_credentials')
        self.mock_list_forms_patch = patch('app.server.services.list_forms')
        self.mock_get_user_profile_patch = patch('app.server.services.get_user_profile')

        self.mock_get_credentials = self.mock_get_credentials_patch.start()
        self.mock_list_forms = self.mock_list_forms_patch.start()
        self.mock_get_user_profile = self.mock_get_user_profile_patch.start()

    def tearDown(self):
        self.mock_get_credentials_patch.stop()
        self.mock_list_forms_patch.stop()
        self.mock_get_user_profile_patch.stop()

    def test_dashboard_form_links_are_correct(self):
        """
        Test that form links on the dashboard page point to the correct
        Google Forms viewform URL.
        """
        # Simulate a logged-in user
        mock_credentials = MagicMock()
        mock_credentials.valid = True
        self.mock_get_credentials.return_value = mock_credentials

        # Mock service call return values
        self.mock_get_user_profile.return_value = {'name': 'Test User', 'email': 'test@example.com'}

        mock_forms_data = [
            {'title': 'My First Form', 'formId': 'form_id_123', 'status': 'Active', 'created': '2023-01-01'},
            {'title': 'Another Form', 'formId': 'form_id_456', 'status': 'Draft', 'created': '2023-01-02'}
        ]
        self.mock_list_forms.return_value = mock_forms_data

        with app.app_context(): # Ensure app context for url_for and template rendering
            response = self.client.get('/dashboard')

        self.assertEqual(response.status_code, 200)
        self.mock_get_credentials.assert_called_once()
        self.mock_list_forms.assert_called_once() # Verify the service was called
        self.mock_get_user_profile.assert_called_once()

        # Check HTML content for correct links and titles
        for form_item in mock_forms_data:
            expected_link = f'https://docs.google.com/forms/d/{form_item["formId"]}/viewform'
            self.assertIn(bytes(expected_link, 'utf-8'), response.data,
                          f"Link for formId {form_item['formId']} not found or incorrect.")

            self.assertIn(bytes(form_item['title'], 'utf-8'), response.data,
                          f"Title for form {form_item['title']} not found.")


if __name__ == '__main__':
    unittest.main()
