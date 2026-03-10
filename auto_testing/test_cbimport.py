
import pytest
import os
import sys
import json
from unittest import mock
from pathlib import Path

# Add parent directory to the path so we can import the target module
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# Mock the modules that might cause import errors
sys.modules['utils.cbimport.import_content'] = mock.MagicMock()
sys.modules['utils.cbdbg.structuring'] = mock.MagicMock()

# Now it's safe to import the module
try:
    from cbimport import importcb
except ImportError as e:
    pytest.skip(f"Unable to import cbimport module: {str(e)}", allow_module_level=True)

# Create a simple class for mocking FileNode objects
class MockFileNode:
    def __init__(self, filename, filepath, description="A test file", language="Python", deps=None):
        self.filename = filename
        self.filepath = filepath
        self.file_description = description
        self.programming_language = language
        self.dependencies = deps or []

@pytest.fixture
def mock_dependencies():
    """Set up mocks for all external dependencies."""
    with mock.patch('utils.cbimport.import_content.import_repo') as mock_import_repo, \
         mock.patch('utils.cbdbg.structuring.generate_codebase_structure_brief') as mock_generate_brief, \
         mock.patch('os.makedirs') as mock_makedirs, \
         mock.patch('builtins.open', new_callable=mock.mock_open) as mock_open, \
         mock.patch('json.dump') as mock_json_dump:
        
        # Create mock return values
        file_node = MockFileNode('file1.py', '/path/to/file1.py')
        mock_dag = {
            'file1.py': {
                'info': file_node,
                'dependencies': ['file2.py'],
                'analysis': {'programming_language': 'Python'},
                'rawc': 'print("Hello")'
            }
        }
        mock_structure = {
            'name': 'test_repo',
            'type': 'directory',
            'children': [
                {
                    'name': 'file1.py',
                    'type': 'file',
                    'path': '/path/to/file1.py'
                }
            ]
        }
        mock_import_repo.return_value = (mock_dag, mock_structure)
        mock_generate_brief.return_value = "Mock structure brief"
        
        yield {
            'import_repo': mock_import_repo,
            'generate_brief': mock_generate_brief,
            'makedirs': mock_makedirs,
            'open': mock_open,
            'json_dump': mock_json_dump,
            'mock_dag': mock_dag,
            'mock_structure': mock_structure,
            'file_node': file_node
        }

def test_importcb_basic_functionality(mock_dependencies):
    """Test basic functionality of importcb."""
    # Call the function with a mock source
    result = importcb("https://github.com/test/repo.git")
    
    # Assertions
    assert mock_dependencies['import_repo'].called
    assert mock_dependencies['generate_brief'].called
    assert 'dag' in result
    assert 'structure' in result
    assert result['dag'] == mock_dependencies['mock_dag']
    assert result['structure'] == mock_dependencies['mock_structure']

def test_importcb_with_output_path(mock_dependencies):
    """Test importcb with an output path."""
    # Call the function with a mock source and output path
    result = importcb("https://github.com/test/repo.git", output_path="/mock/output/path")
    
    # Assertions
    assert mock_dependencies['makedirs'].called
    assert mock_dependencies['makedirs'].call_args[0][0] == "/mock/output/path"
    assert mock_dependencies['open'].called
    assert mock_dependencies['json_dump'].called
    assert 'dag' in result
    assert 'structure' in result

def test_importcb_with_exception():
    """Test importcb when an exception occurs."""
    with mock.patch('utils.cbimport.import_content.import_repo') as mock_import_repo:
        # Make import_repo raise an exception
        mock_import_repo.side_effect = Exception("Mock error")
        
        # Call the function
        result = importcb("https://github.com/test/repo.git")
        
        # Assertions
        assert 'error' in result
        assert result['error'] == "Mock error"
        assert result['dag'] == {}
        assert result['structure'] == {}

def test_importcb_with_serialization_error():
    """Test importcb with serialization errors."""
    with mock.patch('utils.cbimport.import_content.import_repo') as mock_import_repo, \
         mock.patch('utils.cbdbg.structuring.generate_codebase_structure_brief') as mock_generate_brief, \
         mock.patch('os.makedirs') as mock_makedirs, \
         mock.patch('builtins.open', new_callable=mock.mock_open) as mock_open, \
         mock.patch('json.dump') as mock_json_dump:
        
        # Create a mock info object that will raise an exception during serialization
        class ProblemInfo:
            @property
            def filename(self):
                return "problem_file.py"
                
            @property
            def filepath(self):
                return "/path/to/problem_file.py"
                
            @property
            def file_description(self):
                raise Exception("Mock serialization error")
                
            @property
            def programming_language(self):
                return "Python"
                
            @property
            def dependencies(self):
                return []
        
        # Mock the return values
        mock_dag = {
            'problem_file.py': {
                'info': ProblemInfo(),
                'dependencies': [],
                'analysis': {},
                'rawc': 'problematic code'
            }
        }
        mock_structure = {'name': 'test_repo', 'type': 'directory', 'children': []}
        mock_import_repo.return_value = (mock_dag, mock_structure)
        
        # Call the function with output path to trigger serialization
        result = importcb("https://github.com/test/repo.git", output_path="/mock/output/path")
        
        # The function should handle the serialization error and still return results
        assert 'dag' in result
        assert 'structure' in result
        
        # Verify that json.dump was called (with the error-handled data)
        assert mock_json_dump.called

def test_importcb_decisive_mode():
    """Test importcb with decisive_mode parameter."""
    with mock.patch('utils.cbimport.import_content.import_repo') as mock_import_repo, \
         mock.patch('utils.cbdbg.structuring.generate_codebase_structure_brief'):
        
        # Mock return values
        mock_dag = {}
        mock_structure = {}
        mock_import_repo.return_value = (mock_dag, mock_structure)
        
        # Call the function with decisive_mode=True
        result = importcb("https://github.com/test/repo.git", decisive_mode=True)
        
        # Verify import_repo was called with decisive_mode=True
        mock_import_repo.assert_called_with("https://github.com/test/repo.git", decisive_mode=True)
        assert 'dag' in result
        assert 'structure' in result

def test_importcb_local_path():
    """Test importcb with a local file path."""
    with mock.patch('utils.cbimport.import_content.import_repo') as mock_import_repo, \
         mock.patch('utils.cbdbg.structuring.generate_codebase_structure_brief'):
        
        # Mock return values
        mock_dag = {}
        mock_structure = {}
        mock_import_repo.return_value = (mock_dag, mock_structure)
        
        # Call the function with a local path
        result = importcb("/local/path/to/repo")
        
        # Verify import_repo was called with the local path
        mock_import_repo.assert_called_with("/local/path/to/repo", decisive_mode=False)
        assert 'dag' in result
        assert 'structure' in result
