import os
import sys
import pytest
import tempfile
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# Add the project root to the Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.append(project_root)
    logging.info(f"Added {project_root} to Python path")

from utils.ctorust.translator import translate_c_to_rust, translate_single_file, _gemini_2_5_pro_translate

# Test data
SIMPLE_C_CODE = """
int add(int a, int b) {
    return a + b;
}
"""

EXPECTED_RUST_CODE = """
fn add(a: i32, b: i32) -> i32 {
    a + b
}
"""

@pytest.fixture
def temp_c_file():
    """Fixture to create a temporary C file for testing."""
    with tempfile.NamedTemporaryFile(suffix='.c', mode='w', delete=False) as f:
        f.write(SIMPLE_C_CODE)
        f.flush()
        logging.info(f"Created temporary C file at {f.name}")
        yield f.name
    # Cleanup
    if os.path.exists(f.name):
        os.remove(f.name)
        logging.info(f"Cleaned up C file {f.name}")
    # Also cleanup any generated .rs file
    rust_file = os.path.splitext(f.name)[0] + '.rs'
    if os.path.exists(rust_file):
        os.remove(rust_file)
        logging.info(f"Cleaned up Rust file {rust_file}")

@pytest.fixture
def temp_directory():
    """Fixture to create a temporary directory for testing."""
    with tempfile.TemporaryDirectory() as temp_dir:
        logging.info(f"Created temporary directory at {temp_dir}")
        yield temp_dir
    logging.info(f"Cleaned up temporary directory {temp_dir}")

def test_translate_c_to_rust_basic(temp_c_file):
    """Test basic C to Rust translation with file saving."""
    logging.info("Running basic translation test")
    result = translate_c_to_rust(temp_c_file)
    
    assert result is not None, "Translation result should not be None"
    assert isinstance(result, dict), "Result should be a dictionary"
    assert "rust_code" in result, "Result should contain 'rust_code'"
    assert "output_path" in result, "Result should contain 'output_path'"
    assert result["rust_code"] is not None, "Rust code should not be None"
    assert result["output_path"] is not None, "Output path should not be None"
    assert os.path.exists(result["output_path"]), f"Output file {result['output_path']} should exist"
    logging.info(f"Translation successful, output saved to {result['output_path']}")

def test_translate_c_to_rust_without_saving(temp_c_file):
    """Test C to Rust translation without file saving."""
    logging.info("Running translation test without file saving")
    result = translate_c_to_rust(temp_c_file, save_output=False)
    
    assert result is not None, "Translation result should not be None"
    assert isinstance(result, dict), "Result should be a dictionary"
    assert "rust_code" in result, "Result should contain 'rust_code'"
    assert "output_path" in result, "Result should contain 'output_path'"
    assert result["rust_code"] is not None, "Rust code should not be None"
    assert result["output_path"] is None, "Output path should be None when save_output is False"
    logging.info("Translation without saving successful")

def test_translate_c_to_rust_directory(temp_directory):
    """Test handling of directory input instead of file."""
    result = translate_c_to_rust(temp_directory)
    
    assert result is not None
    assert isinstance(result, dict)
    assert result["rust_code"] is None
    assert result["output_path"] is None

def test_translate_c_to_rust_nonexistent_file():
    """Test handling of non-existent input file."""
    nonexistent_file = "/path/to/nonexistent/file.c"
    with pytest.raises(FileNotFoundError):
        translate_c_to_rust(nonexistent_file)

def test_translate_single_file(temp_c_file):
    """Test the translate_single_file function."""
    result = translate_single_file(temp_c_file)
    assert result is not None
    assert isinstance(result, str)

def test_gemini_translation():
    """Test the Gemini model translation function."""
    result = _gemini_2_5_pro_translate(SIMPLE_C_CODE)
    assert result is not None
    assert isinstance(result, str)
    # The exact output might vary, but it should contain some Rust keywords
    assert any(keyword in result for keyword in ["fn", "->", "i32"])

def test_output_file_naming(temp_c_file):
    """Test that output files are named correctly."""
    result = translate_c_to_rust(temp_c_file)
    expected_output_path = os.path.splitext(temp_c_file)[0] + '.rs'
    assert result["output_path"] == expected_output_path

def test_file_content_preservation(temp_c_file):
    """Test that the translated content is properly saved to the output file."""
    result = translate_c_to_rust(temp_c_file)
    
    # Check that the output file exists and contains the translated code
    assert os.path.exists(result["output_path"])
    with open(result["output_path"], 'r') as f:
        saved_content = f.read()
    assert saved_content == result["rust_code"]

def test_translation_error_handling(monkeypatch):
    """Test handling of translation errors."""
    def mock_translate(*args):
        raise Exception("Translation error")
    
    monkeypatch.setattr("utils.ctorust.translator._gemini_2_5_pro_translate", mock_translate)
    
    with tempfile.NamedTemporaryFile(suffix='.c', mode='w') as f:
        f.write(SIMPLE_C_CODE)
        f.flush()
        with pytest.raises(Exception) as exc_info:
            translate_c_to_rust(f.name)
        assert "Translation error" in str(exc_info.value)

def test_file_write_permission_error(temp_c_file, monkeypatch):
    """Test handling of file write permission errors."""
    original_open = open  # Store the original open function
    def mock_write_open(*args, **kwargs):
        if 'w' in kwargs.get('mode', '') or args and 'w' in args[0]:
            raise PermissionError("Permission denied")
        # For read operations, use the original open
        return original_open(*args, **kwargs)
    
    monkeypatch.setattr("builtins.open", mock_write_open)
    
    result = translate_c_to_rust(temp_c_file)
    assert result["rust_code"] is not None, "Translation should still succeed"
    assert result["output_path"] is None, "Output path should be None when file can't be written"

if __name__ == '__main__':
    logging.info("Running tests directly")
    # Add the -v flag for verbose output
    pytest.main([__file__, '-v'])
