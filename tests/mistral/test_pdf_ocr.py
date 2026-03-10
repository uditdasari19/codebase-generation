import os
import sys
import time
import glob
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from models import extract_text_with_mistral_ocr

def test_pdf_ocr():
    """Simple test for the extract_text_with_mistral_ocr function."""
    
    print("\n" + "="*50)
    print("MISTRAL PDF OCR TEST")
    print("="*50)
    
    # Find PDF files in the test_pdfs directory
    test_pdfs_dir = os.path.join(os.path.dirname(__file__), "test_pdfs")
    
    if not os.path.exists(test_pdfs_dir):
        print(f"Creating directory: {test_pdfs_dir}")
        os.makedirs(test_pdfs_dir)
    
    pdf_files = glob.glob(os.path.join(test_pdfs_dir, "*.pdf"))
    
    if not pdf_files:
        print(f"No PDF files found in {test_pdfs_dir}")
        print("Please add PDF files to the test_pdfs directory")
        return
    
    # Test each PDF file
    for pdf_path in pdf_files:
        file_name = os.path.basename(pdf_path)
        file_size = os.path.getsize(pdf_path) / 1024  # Size in KB
        
        print(f"\nProcessing: {file_name} ({file_size:.1f} KB)")
        
        start_time = time.time()
        try:
            result = extract_text_with_mistral_ocr(pdf_path)
            elapsed = time.time() - start_time
            
            preview_length = min(500, len(result))
            print(f"✅ Completed in {elapsed:.2f} seconds")
            print(f"Extracted {len(result)} characters")
            print("\nText preview:")
            print("-" * 40)
            print(result[:preview_length] + ("..." if len(result) > preview_length else ""))
            print("-" * 40)
            
        except Exception as e:
            elapsed = time.time() - start_time
            print(f"❌ Error after {elapsed:.2f} seconds: {str(e)}")
    
    print("\n" + "="*50)
    print("TEST COMPLETED")
    print("="*50)

if __name__ == "__main__":
    test_pdf_ocr() 