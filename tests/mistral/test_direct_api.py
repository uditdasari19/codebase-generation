import os
import sys
import glob
import time
import base64
import requests
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from models import call_mistral, call_pixtral, extract_text_with_mistral_ocr, SUPPORTED_OCR_EXTS

def find_test_file(directory, extensions):
    """Find a test file with any of the given extensions in the directory."""
    for ext in extensions:
        files = glob.glob(os.path.join(directory, f"*{ext}"))
        if files:
            return files[0]
    return None

def create_sample_text_file(directory):
    """Create a sample text file for testing."""
    file_path = os.path.join(directory, "sample_text.txt")
    with open(file_path, "w") as f:
        f.write("""This is a sample text file for OCR testing.
It contains multiple lines of text.
The Mistral API should be able to extract this text.

Testing 1, 2, 3...""")
    print(f"Created sample text file: {file_path}")
    return file_path

def test_mistral_ocr_direct_api(file_path, model="mistral-ocr-latest"):
    """Test Mistral OCR directly using the API."""
    
    print("\n" + "="*50)
    print("MISTRAL OCR DIRECT API TEST")
    print("="*50)
    
    # Verify file exists
    if not os.path.exists(file_path):
        print(f"Error: File {file_path} does not exist")
        return
    
    # Get file information
    file_name = os.path.basename(file_path)
    file_size = os.path.getsize(file_path) / 1024  # Size in KB
    ext = os.path.splitext(file_path)[1].lower()
    
    print(f"Testing file: {file_name} ({file_size:.1f} KB)")
    
    # Check if file type is supported
    supported_img_exts = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp', '.pdf']
    if ext not in supported_img_exts:
        print(f"Error: Unsupported file type '{ext}'")
        return
    
    api_key = os.getenv("MISTRAL_API_KEY")
    if not api_key:
        print("Error: MISTRAL_API_KEY environment variable not set")
        return
    
    # Read and encode the file
    with open(file_path, "rb") as f:
        file_bytes = f.read()
    b64 = base64.b64encode(file_bytes).decode("utf-8")
    
    # Get MIME type
    mime_type = SUPPORTED_OCR_EXTS.get(ext, f"application/{ext[1:]}")
    
    # Create API request
    url = "https://api.mistral.ai/v1/ocr"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": model,
        "document": {
            "type": "document_url",
            "document_url": f"data:{mime_type};base64,{b64}"
        },
        "include_image_base64": False
    }
    
    # Make API request
    print(f"Sending request to {url}")
    print(f"Using model: {model}")
    
    start_time = time.time()
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=(5, 120))
        elapsed = time.time() - start_time
        
        print(f"Response received in {elapsed:.2f} seconds")
        print(f"Status: {resp.status_code} {resp.reason}")
        
        if resp.status_code == 200:
            data = resp.json()
            
            # Process 'pages' response format
            if "pages" in data and isinstance(data["pages"], list):
                pages_content = []
                for i, page in enumerate(data["pages"]):
                    if "markdown" in page:
                        page_text = page["markdown"]
                        pages_content.append(page_text)
                        print(f"Page {i+1}: {len(page_text)} characters")
                
                if pages_content:
                    result = "\n\n".join(pages_content)
                    print(f"\nTotal extracted: {len(result)} characters from {len(pages_content)} pages")
                    
                    # Show preview
                    preview_length = min(300, len(result))
                    print("\nText preview:")
                    print("-" * 40)
                    print(result[:preview_length] + ("..." if len(result) > preview_length else ""))
                    print("-" * 40)
                else:
                    print("No pages content found in the response")
            
            # Try direct text field
            elif "text" in data:
                text = data["text"]
                print(f"Extracted {len(text)} characters")
                
                # Show preview
                preview_length = min(300, len(text))
                print("\nText preview:")
                print("-" * 40)
                print(text[:preview_length] + ("..." if len(text) > preview_length else ""))
                print("-" * 40)
            else:
                print("No text content found in the response")
                print(f"Response structure: {data.keys()}")
        else:
            print(f"Error response: {resp.text}")
    
    except Exception as e:
        elapsed = time.time() - start_time
        print(f"Error after {elapsed:.2f} seconds: {str(e)}")
    
    print("\n" + "="*50)
    print("TEST COMPLETED")
    print("="*50)

def test_direct_api():
    """Test the direct API implementation for Mistral."""
    
    print("\n" + "="*50)
    print("MISTRAL API TEST")
    print("="*50)
    
    # Test text-only call
    print("\nTesting text-only call...")
    start_time = time.time()
    result = call_mistral("What is the capital of France?")
    elapsed = time.time() - start_time
    print(f"Result (took {elapsed:.2f}s): {result}")
    
    # Test directory paths
    test_files_dir = os.path.join(os.path.dirname(__file__), "test_files")
    test_videos_dir = os.path.join(os.path.dirname(__file__), "test_videos")
    
    # Create test_files directory if it doesn't exist
    if not os.path.exists(test_files_dir):
        os.makedirs(test_files_dir)
        print(f"Created directory: {test_files_dir}")
    
    if not os.path.exists(test_videos_dir):
        os.makedirs(test_videos_dir)
        print(f"Created directory: {test_videos_dir}")
    
    # Create sample text file if no text file exists
    doc_path = find_test_file(test_files_dir, ['.txt', '.pdf'])
    if not doc_path:
        doc_path = create_sample_text_file(test_files_dir)
    
    # Test image call if there's a test image
    image_path = find_test_file(test_files_dir, ['.jpg', '.jpeg', '.png', '.gif', '.webp'])
    if image_path:
        print(f"\nTesting image call with: {os.path.basename(image_path)}...")
        start_time = time.time()
        result = call_pixtral("Describe this image in detail.", image_paths=[image_path])
        elapsed = time.time() - start_time
        print(f"Result (took {elapsed:.2f}s): {result}")
    else:
        print("\nNo test image found. Skipping image test.")
        print(f"Please add an image file (jpg, png, etc.) to {test_files_dir}")
    
    # Test video call if there's a test video
    video_path = find_test_file(test_videos_dir, ['.mp4', '.mov', '.avi', '.mkv', '.webm'])
    if video_path:
        print(f"\nTesting video call with: {os.path.basename(video_path)}...")
        start_time = time.time()
        result = call_pixtral("Describe what's happening in this video.", video_path=video_path)
        elapsed = time.time() - start_time
        print(f"Result (took {elapsed:.2f}s): {result}")
    else:
        print("\nNo test video found. Skipping video test.")
        print(f"Please add a video file (mp4, mov, etc.) to {test_videos_dir}")
    
    # Test OCR if there's a test document
    if doc_path:
        print(f"\nTesting OCR with: {os.path.basename(doc_path)}...")
        start_time = time.time()
        result = extract_text_with_mistral_ocr(doc_path)
        elapsed = time.time() - start_time
        print(f"Result (took {elapsed:.2f}s): {result}")
    else:
        print("\nNo test document found. Skipping OCR test.")
        print(f"Please add a document file (txt, pdf, image with text) to {test_files_dir}")
    
    print("\n" + "="*50)
    print("TEST COMPLETED")
    print("="*50)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_direct_api.py <path_to_file>")
        print("Example: python test_direct_api.py tests/mistral/test_pdfs/sample.pdf")
        sys.exit(1)
    
    test_mistral_ocr_direct_api(sys.argv[1]) 