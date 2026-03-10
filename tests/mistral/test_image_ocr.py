import os
import sys
import time
import base64
import requests
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from models import extract_text_with_mistral_ocr

def test_image_ocr(image_path):
    """Test Mistral OCR specifically on an image file."""
    
    print("\n" + "="*50)
    print("MISTRAL IMAGE OCR TEST")
    print("="*50)
    
    # Verify file exists
    if not os.path.exists(image_path):
        print(f"Error: File {image_path} does not exist")
        return
    
    # Get file information
    file_name = os.path.basename(image_path)
    file_size = os.path.getsize(image_path) / 1024  # Size in KB
    ext = os.path.splitext(image_path)[1].lower()
    
    print(f"Testing file: {file_name} ({file_size:.1f} KB)")
    
    # Check if file type is supported
    supported_img_exts = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp']
    if ext not in supported_img_exts:
        print(f"Error: Unsupported file type '{ext}'")
        return
    
    # Try to extract text using Mistral OCR
    start_time = time.time()
    try:
        result = extract_text_with_mistral_ocr(image_path)
        elapsed = time.time() - start_time
        
        print(f"✅ OCR completed in {elapsed:.2f} seconds")
        print(f"Extracted {len(result)} characters")
        
        # Show the extracted text
        print("\nExtracted text:")
        print("-" * 40)
        print(result)
        print("-" * 40)
        
    except Exception as e:
        elapsed = time.time() - start_time
        print(f"❌ OCR failed after {elapsed:.2f} seconds: {str(e)}")
    
    print("\n" + "="*50)
    print("TEST COMPLETED")
    print("="*50)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python test_image_ocr.py <path_to_image>")
        print("Example: python test_image_ocr.py test_files/newspaper-cutting.jpg")
        sys.exit(1)
    
    test_image_ocr(sys.argv[1]) 