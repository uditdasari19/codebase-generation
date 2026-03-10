from pinecone import Pinecone
import os
import time
import asyncio
from dotenv import load_dotenv

load_dotenv()

DEFAULT_INDEX_NAME = "handles-index"
DEFAULT_DIMENSION = 1536
DEFAULT_CLOUD = "aws"
DEFAULT_REGION = "us-east-1"


def get_pinecone_client() -> Pinecone:
    api_key = os.getenv("PINECONE_API_KEY")
    if not api_key:
        raise EnvironmentError("PINECONE_API_KEY is not set in the environment.")
    return Pinecone(api_key=api_key)


def get_or_create_index(index_name: str = DEFAULT_INDEX_NAME, dimension: int = DEFAULT_DIMENSION):
    pc = get_pinecone_client()

    try:
        # Check if index already exists
        existing_indexes = pc.list_indexes().names()
        if index_name in existing_indexes:
            print(f"[INFO] Using existing Pinecone index: {index_name}")
            return pc.Index(index_name)

        print(f"[INFO] Creating new Pinecone index: {index_name}")
        
        # Use the newer serverless spec format
        from pinecone import ServerlessSpec
        
        pc.create_index(
            name=index_name,
            dimension=dimension,
            metric="cosine",
            spec=ServerlessSpec(
                cloud=DEFAULT_CLOUD,
                region=DEFAULT_REGION
            )
        )

        # Wait for index to be ready
        print(f"[INFO] Waiting for index {index_name} to be ready...")
        while not pc.describe_index(index_name).status["ready"]:
            time.sleep(3)
            
        print(f"[INFO] Index {index_name} is ready!")
        return pc.Index(index_name)
        
    except Exception as e:
        print(f"[ERROR] Failed to get or create Pinecone index: {e}")
        # Try with the old spec format as fallback
        try:
            print("[INFO] Trying with legacy spec format...")
            pc.create_index(
                name=index_name,
                dimension=dimension,
                metric="cosine",
                spec={"serverless": {"cloud": DEFAULT_CLOUD, "region": DEFAULT_REGION}}
            )
            
            while not pc.describe_index(index_name).status["ready"]:
                time.sleep(3)
                
            return pc.Index(index_name)
        except Exception as e2:
            print(f"[ERROR] Legacy format also failed: {e2}")
            raise e


def delete_index(index_name: str = DEFAULT_INDEX_NAME, timeout: int = 60):
    """Delete a Pinecone index with timeout handling."""
    pc = get_pinecone_client()
    
    print(f"🗑️ Attempting to delete Pinecone index: '{index_name}'")
    
    existing_indexes = pc.list_indexes().names()
    if index_name not in existing_indexes:
        print(f"ℹ️ Index '{index_name}' does not exist. Available indexes: {existing_indexes}")
        return True
    
    print(f"📋 Found index '{index_name}' in existing indexes: {existing_indexes}")
    print(f"🔄 Deleting index '{index_name}' with {timeout}s timeout...")
    
    try:
        # Try to delete with timeout
        pc.delete_index(name=index_name, timeout=timeout)
        print(f"✅ Index '{index_name}' deletion initiated successfully.")
        
        # Wait and verify deletion with shorter checks
        max_wait_time = 30  # Don't wait more than 30 seconds for verification
        start_time = time.time()
        
        while time.time() - start_time < max_wait_time:
            try:
                updated_indexes = pc.list_indexes().names()
                if index_name not in updated_indexes:
                    print(f"✅ Confirmed: Index '{index_name}' no longer exists. Current indexes: {updated_indexes}")
                    return True
                
                print(f"⏳ Still waiting for index '{index_name}' to be deleted... ({int(time.time() - start_time)}s)")
                time.sleep(3)
                
            except Exception as verify_error:
                print(f"⚠️ Error verifying deletion: {verify_error}")
                break
        
        # If we get here, deletion may still be in progress
        print(f"⚠️ Deletion may still be in progress after {max_wait_time}s. Proceeding anyway.")
        return True
        
    except Exception as e:
        error_msg = str(e).lower()
        
        if "timeout" in error_msg or "timed out" in error_msg:
            print(f"⏰ Delete operation timed out after {timeout}s. This may be a Pinecone API issue.")
            print(f"💡 Suggestion: The index deletion may still be in progress. Try again in a few minutes.")
            return False
        elif "not found" in error_msg or "does not exist" in error_msg:
            print(f"ℹ️ Index '{index_name}' was already deleted or doesn't exist.")
            return True
        else:
            print(f"❌ Failed to delete index '{index_name}': {e}")
            print(f"💡 This appears to be a Pinecone API issue. You may need to:")
            print(f"   1. Wait a few minutes and try again")
            print(f"   2. Check Pinecone dashboard manually")
            print(f"   3. Use a different index name temporarily")
            raise


def clear_index(index_name: str = DEFAULT_INDEX_NAME, dimension: int = DEFAULT_DIMENSION, skip_delete_on_error: bool = True):
    """Deletes and recreates the index — essentially resets it."""
    print(f"🔄 Clearing index '{index_name}' - this will delete and recreate it")
    print(f"📊 Index configuration: dimension={dimension}")
    
    try:
        # Try to delete the existing index
        deletion_success = delete_index(index_name, timeout=60)
        
        if not deletion_success and not skip_delete_on_error:
            raise Exception(f"Failed to delete index '{index_name}' and skip_delete_on_error=False")
        elif not deletion_success:
            print(f"⚠️ Index deletion failed, but proceeding with recreation (skip_delete_on_error=True)")
            
    except Exception as delete_error:
        if skip_delete_on_error:
            print(f"⚠️ Delete failed ({delete_error}), but proceeding with recreation (skip_delete_on_error=True)")
        else:
            print(f"❌ Delete failed and skip_delete_on_error=False. Aborting clear operation.")
            raise
    
    print(f"🆕 Recreating index '{index_name}' with dimension {dimension}")
    new_index = get_or_create_index(index_name, dimension)
    print(f"✅ Index '{index_name}' cleared and recreated successfully")
    
    return new_index


def safe_clear_index(index_name: str = DEFAULT_INDEX_NAME, dimension: int = DEFAULT_DIMENSION):
    """A safer version of clear_index that handles Pinecone API issues gracefully."""
    try:
        return clear_index(index_name, dimension, skip_delete_on_error=True)
    except Exception as e:
        print(f"⚠️ Clear index failed, trying to just create new index: {e}")
        
        # Try using a timestamped index name as fallback
        import datetime
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        fallback_name = f"{index_name}_{timestamp}"
        
        print(f"🔄 Trying fallback with new index name: '{fallback_name}'")
        return get_or_create_index(fallback_name, dimension)


