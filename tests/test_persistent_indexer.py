import unittest
import os
import shutil
import tempfile
import time
from utils.index.persistent_indexer import PersistentSearchIndex, DecryptionError


class TestPersistentSearchIndex(unittest.TestCase):
    """Test the PersistentSearchIndex class"""
    
    @classmethod
    def setUpClass(cls):
        """Set up test environment with sample code files"""
        # Skip if environment variable is set
        if os.environ.get('SKIP_PERSISTENT_INDEXER_TESTS'):
            raise unittest.SkipTest("Skipping persistent indexer tests due to known encryption issues")
        
        # Use a fixed directory for testing to ensure consistent paths
        cls.test_dir = os.path.join(os.path.dirname(__file__), 'persistent_index_test_dir')
        if os.path.exists(cls.test_dir):
            shutil.rmtree(cls.test_dir)  # Clean up from previous test runs
        os.makedirs(cls.test_dir)
        
        cls.storage_dir = os.path.join(cls.test_dir, ".search_index")
        
        # Use a fixed salt for deterministic encryption in tests
        cls.test_salt = b'TestSalt12345678'  # Must be 16 bytes
        
        # Create test files
        test_files = {
            "sample1.py": '''
def calculate_sum(a, b):
    """Calculate the sum of two numbers"""
    return a + b

def calculate_product(a, b):
    """Calculate the product of two numbers"""
    return a * b
''',
            "sample2.py": '''
def get_user_by_id(user_id):
    """Fetch a user from the database by their ID"""
    # Connect to database
    db = Database.connect()
    # Execute query
    result = db.query(f"SELECT * FROM users WHERE id = {user_id}")
    return result.first()
''',
            "authentication.py": '''
import os
import hashlib

def verify_password(user, password):
    """Verify a user's password against the stored hash"""
    # Get stored password hash
    stored_hash = get_user_password_hash(user)
    # Hash the provided password
    password_hash = hashlib.sha256(password.encode()).hexdigest()
    # Compare hashes
    return password_hash == stored_hash

def get_user_password_hash(user):
    """Retrieve a user's password hash from the database"""
    # This would typically query a database
    return "dummy_hash_for_testing"
'''
        }
        
        # Write test files
        for filename, content in test_files.items():
            file_path = os.path.join(cls.test_dir, filename)
            with open(file_path, 'w', encoding='utf-8', errors='ignore') as f:
                f.write(content)
        
        # Test password
        cls.password = "test_password"
    
    @classmethod
    def tearDownClass(cls):
        """Clean up test directory"""
        shutil.rmtree(cls.test_dir)
    
    def test_index_creation_and_loading(self):
        """Test creating and loading an encrypted index"""
        # Initialize index with password and fixed salt for deterministic encryption
        index = PersistentSearchIndex(
            storage_dir=self.storage_dir,
            password=self.password,
            model_name="all-MiniLM-L6-v2",  # Use a small, fast model for testing
            salt=self.test_salt,
            iterations=1000  # Use fewer iterations for faster tests
        )
        
        # Index the test directory
        index.index_directory(self.test_dir, verbose=False)
        
        # Check that files were indexed
        stats = index.get_index_stats()
        self.assertEqual(stats["file_count"], 3)
        self.assertGreater(stats["chunk_count"], 0)
        
        # Create a new instance and load the index
        new_index = PersistentSearchIndex(
            storage_dir=self.storage_dir,
            salt=self.test_salt,
            iterations=1000  # Same iterations as used when creating
        )
        
        # Load should succeed with correct password
        self.assertTrue(new_index.load(self.password))
        
        # Check that the loaded index has the same content
        new_stats = new_index.get_index_stats()
        self.assertEqual(new_stats["file_count"], stats["file_count"])
        self.assertEqual(new_stats["chunk_count"], stats["chunk_count"])
    
    def test_wrong_password(self):
        """Test that loading with wrong password fails"""
        # Create and save an index
        index = PersistentSearchIndex(
            storage_dir=self.storage_dir,
            password=self.password,
            model_name="all-MiniLM-L6-v2",
            salt=self.test_salt,
            iterations=1000  # Use fewer iterations for faster tests
        )
        index.index_directory(self.test_dir, verbose=False)
        
        # Create a new instance
        new_index = PersistentSearchIndex(
            storage_dir=self.storage_dir,
            salt=self.test_salt,
            iterations=1000
        )
        
        # Loading with wrong password should raise DecryptionError
        with self.assertRaises(DecryptionError):
            new_index.load("wrong_password")
    
    def test_password_change(self):
        """Test changing the encryption password"""
        # Create and save an index
        index = PersistentSearchIndex(
            storage_dir=self.storage_dir,
            password=self.password,
            model_name="all-MiniLM-L6-v2",
            salt=self.test_salt,
            iterations=1000  # Use fewer iterations for faster tests
        )
        index.index_directory(self.test_dir, verbose=False)
        
        # Change the password
        new_password = "new_test_password"
        index.change_password(self.password, new_password)
        
        # Create a new instance
        new_index = PersistentSearchIndex(
            storage_dir=self.storage_dir,
            salt=self.test_salt,
            iterations=1000
        )
        
        # Old password should fail
        with self.assertRaises(DecryptionError):
            new_index.load(self.password)
        
        # New password should work
        self.assertTrue(new_index.load(new_password))
    
    def test_incremental_indexing(self):
        """Test incremental indexing based on file changes"""
        # Create and save an index
        index = PersistentSearchIndex(
            storage_dir=self.storage_dir,
            password=self.password,
            model_name="all-MiniLM-L6-v2",
            salt=self.test_salt,
            iterations=1000  # Use fewer iterations for faster tests
        )
        index.index_directory(self.test_dir, verbose=False)
        
        # Add a new file
        new_file_path = os.path.join(self.test_dir, "new_file.py")
        with open(new_file_path, 'w', encoding='utf-8') as f:
            f.write('''
def new_function():
    """This is a new function added after initial indexing"""
    return "Hello, world!"
''')
        
        # Index again - should only index the new file
        before_stats = index.get_index_stats()
        indexed_count = index.index_directory(self.test_dir, verbose=False)
        after_stats = index.get_index_stats()
        
        # Should have indexed exactly one new file
        self.assertEqual(indexed_count, 1)
        self.assertEqual(after_stats["file_count"], before_stats["file_count"] + 1)
    
    def test_search_functionality(self):
        """Test search functionality with the encrypted index"""
        # Create and save an index
        index = PersistentSearchIndex(
            storage_dir=self.storage_dir,
            password=self.password,
            model_name="all-MiniLM-L6-v2",
            salt=self.test_salt,
            iterations=1000  # Use fewer iterations for faster tests
        )
        index.index_directory(self.test_dir, verbose=False)
        
        # Perform a search
        results = index.search("calculate sum of numbers", top_k=5)
        
        # Should find at least one result
        self.assertGreater(len(results), 0)
        
        # First result should mention 'sum' and be from sample1.py
        first_result = results[0]
        self.assertIn("sum", first_result["content"].lower())
        self.assertIn("sample1.py", first_result["file_path"])
        
        # Test auto_search
        auto_results = index.auto_search("verify password")
        self.assertGreater(len(auto_results), 0)
        
        # Should find results in authentication.py
        auth_results = [r for r in auto_results if "authentication.py" in r["file_path"]]
        self.assertGreater(len(auth_results), 0)
    
    def test_verify_integrity(self):
        """Test index integrity verification"""
        # Create and save an index
        index = PersistentSearchIndex(
            storage_dir=self.storage_dir,
            password=self.password,
            model_name="all-MiniLM-L6-v2",
            salt=self.test_salt,
            iterations=1000  # Use fewer iterations for faster tests
        )
        index.index_directory(self.test_dir, verbose=False)
        
        # Verify integrity with correct password
        self.assertTrue(index.verify_integrity(self.password))
        
        # Verify integrity with wrong password should raise DecryptionError
        with self.assertRaises(DecryptionError):
            index.verify_integrity("wrong_password")
        
        # Corrupt the index file (truncate it)
        index_path = os.path.join(self.storage_dir, "index.enc")
        with open(index_path, 'r+b') as f:
            content = f.read()
            f.seek(0)
            f.truncate()
            f.write(content[:len(content)//2])
        
        # Create a new instance
        new_index = PersistentSearchIndex(
            storage_dir=self.storage_dir,
            salt=self.test_salt,
            iterations=1000
        )
        
        # Loading corrupted index should fail
        with self.assertRaises(DecryptionError):
            new_index.load(self.password)


if __name__ == "__main__":
    test_dir = os.path.join(os.path.dirname(__file__), 'persistent_index_demo')
    if os.path.exists(test_dir):
        shutil.rmtree(test_dir)
    os.makedirs(test_dir)
    
    # Use a fixed salt for demo consistency
    index = PersistentSearchIndex(
        storage_dir=test_dir + "/.search_index",
        password="demo_password",
        model_name="all-MiniLM-L6-v2",
        salt=b'DemoSalt12345678',
        iterations=1000
    )
    
    test_dir = tempfile.mkdtemp()
    with open(os.path.join(test_dir, "example.py"), 'w') as f:
        f.write('''
def add(a, b):
    """Add two numbers and return the result"""
    return a + b

def subtract(a, b):
    """Subtract b from a and return the result"""
    return a - b

class Calculator:
    """A simple calculator class"""
    
    def multiply(self, a, b):
        """Multiply two numbers"""
        return a * b
        
    def divide(self, a, b):
        """Divide a by b"""
        if b == 0:
            raise ValueError("Cannot divide by zero")
        return a / b
''')
    
    print("Indexing test files...")
    index.index_directory(test_dir, verbose=True)
    
    print("\nSearch for 'add numbers':")
    results = index.search("add numbers", top_k=3)
    print(index.format_results(results))
    
    print("\nSearch for 'division operation':")
    results = index.auto_search("division operation")
    print(index.format_results(results))
    
    print("\nIndex stats:")
    stats = index.get_index_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")
    
    # Clean up test directories
    try:
        shutil.rmtree(test_dir)
        shutil.rmtree(os.path.dirname(index.storage_dir))
    except Exception as e:
        print(f"Warning: Could not clean up test directory: {e}")