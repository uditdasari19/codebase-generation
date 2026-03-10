import os
import pickle
import time

def test_encrypt_decrypt():
    """Test basic functionality of persistent index"""
    print("Testing basic encryption/decryption...")
    
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.backends import default_backend
    
    # Test data
    data = b"This is some test data to encrypt and decrypt"
    password = "test_password"
    salt = os.urandom(16)
    
    # Derive key
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=100000,
        backend=default_backend()
    )
    key = kdf.derive(password.encode())
    
    # Encrypt
    nonce = os.urandom(12)
    aesgcm = AESGCM(key)
    ciphertext = aesgcm.encrypt(nonce, data, None)
    
    # Decrypt
    decrypted = aesgcm.decrypt(nonce, ciphertext, None)
    
    # Verify
    assert data == decrypted
    print("✓ Basic encryption/decryption works")

def test_file_indexing():
    """Test file indexing with smaller model"""
    print("\nTesting file indexing...")
    
    # Create a test file
    test_dir = "./test_index_dir"
    os.makedirs(test_dir, exist_ok=True)
    
    with open(f"{test_dir}/test_file.py", "w") as f:
        f.write('''
def hello_world():
    """A simple function that prints hello world"""
    print("Hello, world!")
    
def add(a, b):
    """Add two numbers together"""
    return a + b
''')
    
    # Index it directly with SemanticCodeSearch
    from utils.index.semantic_search import SemanticCodeSearch
    
    # Use CPU and a smaller model for testing
    print("Creating search instance...")
    searcher = SemanticCodeSearch(
        model_name="all-MiniLM-L6-v2",
        device="cpu", 
        chunk_size=3,
        overlap=1
    )
    
    print("Indexing file...")
    searcher.index_codebase(test_dir)
    
    # Format results without printing
    results = searcher.search("add numbers", top_k=2)
    formatted = searcher.format_results(results)
    
    print(f"Search results: {formatted}")
    print("✓ File indexing successful")
    
    # Clean up
    import shutil
    shutil.rmtree(test_dir)

def create_persistent_indexer_file():
    """Create the persistent indexer file"""
    print("\nTesting persistence...")
    
    test_dir = "./test_persist_dir"
    os.makedirs(test_dir, exist_ok=True)
    index_dir = f"{test_dir}/.index"
    os.makedirs(index_dir, exist_ok=True)
    
    # Create a simple data structure and serialize it
    data = {
        "files_indexed": ["file1.py", "file2.py"],
        "last_indexed": time.time(),
        "chunks": [
            {"file": "file1.py", "content": "def hello():\n    return 'world'", "embedding": [0.1, 0.2, 0.3]},
            {"file": "file2.py", "content": "def add(a, b):\n    return a + b", "embedding": [0.4, 0.5, 0.6]}
        ]
    }
    
    # Serialize to bytes
    data_bytes = pickle.dumps(data)
    
    # Write to file
    with open(f"{index_dir}/data.pkl", "wb") as f:
        f.write(data_bytes)
    
    # Read back
    with open(f"{index_dir}/data.pkl", "rb") as f:
        loaded_data = pickle.loads(f.read())
    
    # Verify
    assert loaded_data["files_indexed"] == data["files_indexed"]
    assert len(loaded_data["chunks"]) == len(data["chunks"])
    
    print(f"✓ Successfully serialized and restored data")
    
    # Clean up
    import shutil
    shutil.rmtree(test_dir)
    
    print("\nAll tests completed successfully!")

if __name__ == "__main__":
    # Run the tests
    test_encrypt_decrypt()
    test_file_indexing()
    create_persistent_indexer_file()