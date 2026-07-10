import firebase_admin
from firebase_admin import credentials
from firebase_admin import firestore
from loguru import logger


class FirestoreCRUD:
    def __init__(
        self,
        credentials_path: str,
        project_id: str | None = None,
        database_name: str = "(default)",
    ) -> None:
        """
        Initializes the Firebase Admin SDK and Firestore client.

        Args:
            credentials_path (str): Path to the Firebase service account key JSON file.
            project_id (str, optional): Your Firebase project ID. 
                                       If None, it's often inferred from the credentials.
        """
        try:
            cred = credentials.Certificate(credentials_path)
            if not firebase_admin._apps:
                if project_id:
                    firebase_admin.initialize_app(cred, {'projectId': project_id})
                else:
                    firebase_admin.initialize_app(cred)
            self.db = firestore.client(database_id=database_name)
            logger.info("Firestore client initialized successfully")
        except Exception as e:
            logger.error(f"Error initializing Firestore client: {e}")
            self.db = None

    def create_document(self, collection_name, data, document_id=None):
        """
        Creates a new document in the specified collection.

        Args:
            collection_name (str): The name of the collection.
            data (dict): The data to store in the document.
            document_id (str, optional): The ID for the document. 
                                       If None, Firestore auto-generates an ID.

        Returns:
            str: The ID of the created document, or None if an error occurred.
        """
        if not self.db:
            logger.warning("Firestore client not initialized")
            return None
        try:
            if document_id:
                doc_ref = self.db.collection(collection_name).document(document_id)
                doc_ref.set(data)
                logger.info(f"Document '{document_id}' created successfully in '{collection_name}'")
                return document_id
            else:
                doc_ref = self.db.collection(collection_name).add(data)
                new_doc_id = doc_ref[1].id
                logger.info(f"Document '{new_doc_id}' created successfully with auto-ID in '{collection_name}'")
                return new_doc_id
        except Exception as e:
            logger.error(f"Error creating document in '{collection_name}': {e}")
            return None

    def get_document(self, collection_name, document_id):
        """
        Retrieves a document from the specified collection.

        Args:
            collection_name (str): The name of the collection.
            document_id (str): The ID of the document to retrieve.

        Returns:
            dict: The document data if found, otherwise None.
        """
        if not self.db:
            logger.warning("Firestore client not initialized")
            return None
        try:
            doc_ref = self.db.collection(collection_name).document(document_id)
            doc = doc_ref.get()
            if doc.exists:
                logger.info(f"Document '{document_id}' retrieved successfully from '{collection_name}'")
                return doc.to_dict()
            else:
                logger.info(f"Document '{document_id}' not found in '{collection_name}'")
                return None
        except Exception as e:
            logger.error(f"Error retrieving document '{document_id}' from '{collection_name}': {e}")
            return None

    def get_collection(self, collection_name):
        """
        Retrieves all documents from the specified collection.

        Args:
            collection_name (str): The name of the collection.

        Returns:
            list: A list of dictionaries, where each dictionary is a document 
                  (including its ID as 'id').
                  Returns an empty list if the collection is empty or an error occurs.
        """
        if not self.db:
            logger.warning("Firestore client not initialized")
            return []
        try:
            docs_stream = self.db.collection(collection_name).stream()
            documents = []
            for doc in docs_stream:
                doc_data = doc.to_dict()
                doc_data['id'] = doc.id
                documents.append(doc_data)
            logger.info(f"Retrieved {len(documents)} documents from '{collection_name}'")
            return documents
        except Exception as e:
            logger.error(f"Error retrieving collection '{collection_name}': {e}")
            return []

    def update_document(self, collection_name, document_id, data):
        """
        Updates an existing document in the specified collection.

        Args:
            collection_name (str): The name of the collection.
            document_id (str): The ID of the document to update.
            data (dict): The data to update. This will be merged with existing data.
                         To overwrite, use create_document with the same document_id.

        Returns:
            bool: True if the update was successful, False otherwise.
        """
        if not self.db:
            logger.warning("Firestore client not initialized")
            return False
        try:
            doc_ref = self.db.collection(collection_name).document(document_id)
            doc_ref.update(data)
            logger.info(f"Document '{document_id}' updated successfully in '{collection_name}'")
            return True
        except Exception as e:
            logger.error(f"Error updating document '{document_id}' in '{collection_name}': {e}")
            return False

    def delete_document(self, collection_name, document_id):
        """
        Deletes a document from the specified collection.

        Args:
            collection_name (str): The name of the collection.
            document_id (str): The ID of the document to delete.

        Returns:
            bool: True if the deletion was successful, False otherwise.
        """
        if not self.db:
            logger.warning("Firestore client not initialized")
            return False
        try:
            doc_ref = self.db.collection(collection_name).document(document_id)
            doc_ref.delete()
            logger.info(f"Document '{document_id}' deleted successfully from '{collection_name}'")
            return True
        except Exception as e:
            logger.error(f"Error deleting document '{document_id}' from '{collection_name}': {e}")
            return False

# Example Usage::
if __name__ == '__main__':
    CREDENTIALS_PATH = '.google/firebase_credentials.json' 

    # Initialize FirestoreCRUD
    # firestore_ops = FirestoreCRUD(CREDENTIALS_PATH, project_id=PROJECT_ID)
    firestore_ops = FirestoreCRUD(CREDENTIALS_PATH)

    if firestore_ops.db:
        # --- Create Operations ---
        # Create a document with a specific ID
        user_data_ada = {'first': 'Ada', 'last': 'Lovelace', 'born': 1815}
        firestore_ops.create_document('users', user_data_ada, 'alovelace')

        # Create a document with an auto-generated ID
        user_data_alan = {'first': 'Alan', 'middle': 'Mathison', 'last': 'Turing', 'born': 1912}
        alan_doc_id = firestore_ops.create_document('users', user_data_alan)
        if alan_doc_id:
            print(f"Alan Turing added with ID: {alan_doc_id}")

        # --- Read Operations ---
        # Get a specific document
        ada = firestore_ops.get_document('users', 'alovelace')
        if ada:
            print(f"Retrieved Ada: {ada}")

        if alan_doc_id:
            alan = firestore_ops.get_document('users', alan_doc_id)
            if alan:
                print(f"Retrieved Alan: {alan}")
        
        # Get all documents in a collection
        all_users = firestore_ops.get_collection('users')
        print(f"All users: {all_users}")

        # --- Update Operation ---
        if alan_doc_id:
            update_data = {'nickname': 'Prof'}
            firestore_ops.update_document('users', alan_doc_id, update_data)
            alan_updated = firestore_ops.get_document('users', alan_doc_id)
            if alan_updated:
                print(f"Updated Alan: {alan_updated}")

        # --- Delete Operations ---
        # Delete a document
        # firestore_ops.delete_document('users', 'alovelace')
        # if alan_doc_id:
        #     firestore_ops.delete_document('users', alan_doc_id)

        print("\nExample operations complete.")
    else:
        print("Could not run examples as Firestore client is not initialized.")

