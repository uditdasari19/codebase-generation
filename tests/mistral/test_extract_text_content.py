import os
import sys
import tempfile
import shutil
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

# Import the modules before patching
import models
import utils.cbimport.get_content
from utils.cbimport.filetyping import is_binary_or_media_file, get_file_type

# Track call statistics
api_calls = {
    'pixtral_image': 0,
    'pixtral_video': 0,
    'mistral_ocr': 0
}

# Define mock functions that will replace the original ones
def mock_call_pixtral(prompt, image_paths=None, video_path=None, **kwargs):
    if image_paths:
        api_calls['pixtral_image'] += 1
        print(f"✓ Called Pixtral for image: {image_paths}")
        return f"Mock Pixtral image analysis for {image_paths}"
    elif video_path:
        api_calls['pixtral_video'] += 1
        print(f"✓ Called Pixtral for video: {video_path}")
        return f"Mock Pixtral video analysis for {video_path}"
    return "No media provided"

def mock_extract_text_with_mistral_ocr(file_path, **kwargs):
    api_calls['mistral_ocr'] += 1
    print(f"✓ Called Mistral OCR for document: {file_path}")
    return f"Mock OCR text extraction from {file_path}"

# Store original functions for restoration
original_call_pixtral = models.call_pixtral
original_extract_text_with_mistral_ocr = models.extract_text_with_mistral_ocr

def create_test_files():
    """Create different test files to test file processing"""
    temp_dir = tempfile.mkdtemp()
    
    # Create test files
    files = {}
    
    # Create a text file
    text_file = os.path.join(temp_dir, "text_file.txt")
    with open(text_file, "w") as f:
        f.write("This is a sample text file.")
    files['text'] = text_file
    
    # Create a Python file
    py_file = os.path.join(temp_dir, "sample.py")
    with open(py_file, "w") as f:
        f.write("def hello():\n    return 'Hello, World!'\n")
    files['python'] = py_file
    
    # Create a PDF file with minimal header
    pdf_file = os.path.join(temp_dir, "document.pdf")
    with open(pdf_file, "wb") as f:
        f.write(b'%PDF-1.0\n%\xe2\xe3\xcf\xd3\n')
        f.write(b'1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n')
        f.write(b'2 0 obj\n<< /Type /Pages /Kids [] /Count 0 >>\nendobj\n')
        f.write(b'xref\n0 3\n0000000000 65535 f \n0000000010 00000 n \n0000000053 00000 n \n')
        f.write(b'trailer\n<< /Root 1 0 R /Size 3 >>\nstartxref\n100\n%%EOF\n')
    files['pdf'] = pdf_file
    
    # Create a JPEG image with minimal header
    jpg_file = os.path.join(temp_dir, "image.jpg")
    with open(jpg_file, "wb") as f:
        f.write(b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00H\x00H\x00\x00\xff\xdb\x00C\x00\x08\x06\x06')
        f.write(b'\x07\x06\x05\x08\x07\x07\x07\t\t\x08\n\x0c\x14\r\x0c\x0b\x0b\x0c\x19\x12\x13\x0f\x14\x1d\x1a')
    files['image'] = jpg_file
    
    # Create a MP4 video with minimal header
    mp4_file = os.path.join(temp_dir, "video.mp4")
    with open(mp4_file, "wb") as f:
        f.write(b'\x00\x00\x00\x14ftypmp42\x00\x00\x00\x00mp42mp41\x00\x00\x00\x00')
    files['video'] = mp4_file
    
    # Create a DOCX file with minimal header
    docx_file = os.path.join(temp_dir, "document.docx")
    with open(docx_file, "wb") as f:
        f.write(b'PK\x03\x04\x14\x00\x00\x00\x00\x00')  # Simple DOCX (ZIP) header
    files['docx'] = docx_file
    
    return temp_dir, files

def monkey_patch_functions():
    """Directly replace functions in all modules that might use them"""
    # Replace in models module
    models.call_pixtral = mock_call_pixtral
    models.extract_text_with_mistral_ocr = mock_extract_text_with_mistral_ocr
    
    # Replace in get_content module
    utils.cbimport.get_content.call_pixtral = mock_call_pixtral
    utils.cbimport.get_content.extract_text_with_mistral_ocr = mock_extract_text_with_mistral_ocr
    
    # Reset call statistics
    api_calls['pixtral_image'] = 0
    api_calls['pixtral_video'] = 0
    api_calls['mistral_ocr'] = 0

def restore_original_functions():
    """Restore original functions"""
    # Restore in models module
    models.call_pixtral = original_call_pixtral
    models.extract_text_with_mistral_ocr = original_extract_text_with_mistral_ocr
    
    # Restore in get_content module
    utils.cbimport.get_content.call_pixtral = original_call_pixtral
    utils.cbimport.get_content.extract_text_with_mistral_ocr = original_extract_text_with_mistral_ocr

def test_extract_text_content():
    """Test specifically the extract_text_content function with different file types"""
    # Replace functions with our mock versions
    monkey_patch_functions()
    
    try:
        # Create test files
        temp_dir, files = create_test_files()
        print(f"\nCreated test files in: {temp_dir}")
        
        print("\n" + "="*50)
        print("TESTING EXTRACT_TEXT_CONTENT (MISTRAL INTEGRATION)")
        print("="*50)
        
        # Test each file type
        file_types = ['text', 'python', 'pdf', 'image', 'video', 'docx']
        
        for file_type in file_types:
            if file_type in files:
                file_path = files[file_type]
                print(f"\nTesting {file_type.upper()} file: {os.path.basename(file_path)}")
                
                # Verify the file is correctly identified as binary/media when appropriate
                is_binary = is_binary_or_media_file(file_path)
                mime_type = get_file_type(file_path)
                print(f"  Is binary/media: {is_binary}")
                print(f"  Detected MIME type: {mime_type}")
                
                # Reset call counters for each test
                api_calls['pixtral_image'] = 0
                api_calls['pixtral_video'] = 0
                api_calls['mistral_ocr'] = 0
                
                # Call the extract_text_content function
                content = utils.cbimport.get_content.extract_text_content(file_path)
                
                # Output results
                print(f"  Content length: {len(content)} characters")
                print(f"  Content preview: {content[:60]}..." if content else "  No content extracted")
                
                # Check which API functions were called
                if api_calls['pixtral_image'] > 0:
                    print(f"  ✓ Called Pixtral for image analysis")
                if api_calls['pixtral_video'] > 0:
                    print(f"  ✓ Called Pixtral for video analysis")
                if api_calls['mistral_ocr'] > 0:
                    print(f"  ✓ Called Mistral OCR for text extraction")
                if api_calls['pixtral_image'] == 0 and api_calls['pixtral_video'] == 0 and api_calls['mistral_ocr'] == 0:
                    print(f"  ✓ No AI processing applied (direct text reading)")
                
                # Expected behaviors by file type
                if file_type == 'text' or file_type == 'python':
                    if api_calls['pixtral_image'] == 0 and api_calls['pixtral_video'] == 0 and api_calls['mistral_ocr'] == 0:
                        print("  ✓ PASS: Correctly processed as plain text (no AI processing)")
                    else:
                        print("  ❌ FAIL: Incorrectly used AI processing for text file")
                        
                elif file_type == 'pdf' or file_type == 'docx':
                    if api_calls['mistral_ocr'] > 0:
                        print("  ✓ PASS: Correctly used Mistral OCR for document")
                    else:
                        print("  ❌ FAIL: Did not use Mistral OCR for document")
                        
                elif file_type == 'image':
                    if api_calls['pixtral_image'] > 0 or api_calls['mistral_ocr'] > 0:
                        print("  ✓ PASS: Correctly used AI processing for image")
                    else:
                        print("  ❌ FAIL: Did not use AI processing for image")
                        
                elif file_type == 'video':
                    if api_calls['pixtral_video'] > 0:
                        print("  ✓ PASS: Correctly used Pixtral for video")
                    else:
                        print("  ❌ FAIL: Did not use Pixtral for video")
        
        # Summary of test results
        print("\nTEST SUMMARY:")
        total_tests = len(file_types)
        passed_tests = 0
        
        # Check each file type again to count passed tests
        for file_type in file_types:
            if file_type in files:
                file_path = files[file_type]
                
                # Reset call counters
                api_calls['pixtral_image'] = 0
                api_calls['pixtral_video'] = 0
                api_calls['mistral_ocr'] = 0
                
                # Call function again to get fresh API call counts
                utils.cbimport.get_content.extract_text_content(file_path)
                
                # Check if test passed based on file type
                passed = False
                
                if file_type == 'text' or file_type == 'python':
                    passed = (api_calls['pixtral_image'] == 0 and 
                              api_calls['pixtral_video'] == 0 and 
                              api_calls['mistral_ocr'] == 0)
                    
                elif file_type == 'pdf' or file_type == 'docx':
                    passed = (api_calls['mistral_ocr'] > 0)
                    
                elif file_type == 'image':
                    passed = (api_calls['pixtral_image'] > 0 or api_calls['mistral_ocr'] > 0)
                    
                elif file_type == 'video':
                    passed = (api_calls['pixtral_video'] > 0)
                
                if passed:
                    passed_tests += 1
                    print(f"  ✓ {file_type.upper()} file: PASS")
                else:
                    print(f"  ❌ {file_type.upper()} file: FAIL")
        
        # Print overall result
        print(f"\nPassed {passed_tests} out of {total_tests} tests")
        if passed_tests == total_tests:
            print("\n✅ SUCCESS: All tests passed - Mistral integration is working correctly!")
        else:
            print("\n❌ FAILURE: Some tests failed - Check the integration with Mistral")
    
    finally:
        # Clean up
        try:
            shutil.rmtree(temp_dir)
            print(f"\nRemoved test directory: {temp_dir}")
        except Exception as e:
            print(f"Error removing test directory: {str(e)}")
        
        # Restore original functions
        restore_original_functions()
    
    print("\n" + "="*50)
    print("TEST COMPLETED")
    print("="*50)

if __name__ == "__main__":
    test_extract_text_content() 