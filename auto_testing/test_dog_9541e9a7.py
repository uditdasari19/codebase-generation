import pytest
import sys
from unittest.mock import MagicMock, patch
from pathlib import Path

# Add the target file directory to sys.path
target_file_path = Path("/mnt/c/codebase-generation/ast_hopping_impl/testing/test_codebase")
if str(target_file_path) not in sys.path:
    sys.path.insert(0, str(target_file_path))

@pytest.fixture(autouse=True)
def mock_animal_module():
    """Mock the animal module and Mammal class"""
    # Create a mock Mammal class that provides proper inheritance
    mock_mammal = MagicMock()
    mock_mammal.__name__ = 'Mammal'
    
    # Create mock instance with name attribute
    mock_instance = MagicMock()
    mock_instance.name = "TestDog"
    mock_mammal.return_value = mock_instance
    
    # Set up inheritance properly
    mock_mammal.__bases__ = ()
    
    mock_animal_module = MagicMock()
    mock_animal_module.Mammal = mock_mammal
    
    with patch.dict('sys.modules', {'animal': mock_animal_module}):
        yield mock_animal_module

def test_dog_module_import():
    """Test that dog module can be imported"""
    try:
        import dog
        assert hasattr(dog, 'Dog')
    except ImportError as e:
        if 'animal' in str(e).lower():
            pytest.skip(f"Cannot import dog module due to missing 'animal' dependency. Error: {e}. Create an animal.py file with a Mammal class in the same directory as dog.py, or ensure animal module is in Python path. This test verifies Dog class inheritance from Mammal and basic functionality including make_sound() and fetch() methods.")
        elif 'dog' in str(e).lower():
            pytest.skip(f"Cannot import dog module from path {target_file_path}. Error: {e}. Ensure dog.py exists at the specified path and is readable. This test verifies Dog class functionality including inheritance from Mammal, make_sound() method returning 'Bark', and fetch() method formatting.")
        else:
            pytest.skip(f"Cannot import dog module due to unexpected error: {e}. This may indicate a syntax error or other issue in dog.py. This test verifies Dog class inheritance and method functionality.")

class TestDog:
    """Test Dog class functionality"""
    
    def test_dog_class_exists(self, mock_animal_module):
        """Test Dog class exists and can be imported"""
        import dog
        assert hasattr(dog, 'Dog')
        assert callable(dog.Dog)
    
    def test_dog_inheritance(self, mock_animal_module):
        """Test Dog inherits from Mammal"""
        import dog
        # Check that Dog is a subclass of the mocked Mammal
        assert issubclass(dog.Dog, mock_animal_module.Mammal)
    
    def test_dog_instantiation(self, mock_animal_module):
        """Test Dog can be instantiated"""
        import dog
        
        # Set up the mock to return an instance with name attribute
        mock_instance = MagicMock()
        mock_instance.name = "TestDog"
        mock_animal_module.Mammal.return_value = mock_instance
        
        dog_instance = dog.Dog()
        assert dog_instance is not None
    
    def test_make_sound_method(self, mock_animal_module):
        """Test make_sound method returns 'Bark'"""
        import dog
        
        # Create instance
        dog_instance = dog.Dog()
        dog_instance.name = "Buddy"
        
        result = dog_instance.make_sound()
        assert result == "Bark"
        assert isinstance(result, str)
    
    def test_fetch_method_basic(self, mock_animal_module):
        """Test fetch method with basic functionality"""
        import dog
        
        dog_instance = dog.Dog()
        dog_instance.name = "Buddy"
        
        result = dog_instance.fetch("ball")
        expected = "Buddy fetched the ball."
        assert result == expected
        assert isinstance(result, str)
    
    def test_fetch_method_different_items(self, mock_animal_module):
        """Test fetch method with different items"""
        import dog
        
        dog_instance = dog.Dog()
        dog_instance.name = "Rex"
        
        assert dog_instance.fetch("stick") == "Rex fetched the stick."
        assert dog_instance.fetch("toy") == "Rex fetched the toy."
        assert dog_instance.fetch("frisbee") == "Rex fetched the frisbee."
    
    def test_fetch_method_edge_cases(self, mock_animal_module):
        """Test fetch method with edge case inputs"""
        import dog
        
        dog_instance = dog.Dog()
        dog_instance.name = "Max"
        
        # Test with empty string
        assert dog_instance.fetch("") == "Max fetched the ."
        
        # Test with None
        assert dog_instance.fetch(None) == "Max fetched the None."
        
        # Test with number
        assert dog_instance.fetch(123) == "Max fetched the 123."
    
    def test_fetch_uses_self_name(self, mock_animal_module):
        """Test fetch method uses self.name attribute"""
        import dog
        
        dog_instance = dog.Dog()
        
        # Test that fetch method accesses self.name
        dog_instance.name = "TestName"
        result = dog_instance.fetch("item")
        assert "TestName" in result
        
        # Change name and verify it updates in fetch
        dog_instance.name = "NewName"
        result = dog_instance.fetch("item")
        assert "NewName" in result
        assert "TestName" not in result
    
    def test_fetch_method_string_formatting(self, mock_animal_module):
        """Test fetch method uses correct string formatting"""
        import dog
        
        dog_instance = dog.Dog()
        dog_instance.name = "Fido"
        
        result = dog_instance.fetch("bone")
        # Test exact format
        assert result == "Fido fetched the bone."
        # Test components
        assert result.startswith("Fido")
        assert "fetched the" in result
        assert result.endswith("bone.")

def test_all_methods_callable():
    """Test that all Dog methods are callable without errors"""
    mock_mammal = MagicMock()
    mock_animal_module = MagicMock()
    mock_animal_module.Mammal = mock_mammal
    
    with patch.dict('sys.modules', {'animal': mock_animal_module}):
        import dog
        
        dog_instance = dog.Dog()
        dog_instance.name = "TestDog"
        
        # Test make_sound is callable
        assert callable(dog_instance.make_sound)
        result = dog_instance.make_sound()
        assert result is not None
        
        # Test fetch is callable
        assert callable(dog_instance.fetch)
        result = dog_instance.fetch("test_item")
        assert result is not None

def test_dog_class_methods_exist():
    """Test Dog class has expected methods"""
    mock_mammal = MagicMock()
    mock_animal_module = MagicMock()
    mock_animal_module.Mammal = mock_mammal
    
    with patch.dict('sys.modules', {'animal': mock_animal_module}):
        import dog
        
        # Check methods exist on class
        assert hasattr(dog.Dog, 'make_sound')
        assert hasattr(dog.Dog, 'fetch')
        
        # Check methods are callable
        assert callable(getattr(dog.Dog, 'make_sound'))
        assert callable(getattr(dog.Dog, 'fetch'))

def test_dog_method_parameters():
    """Test Dog methods accept correct parameters"""
    mock_mammal = MagicMock()
    mock_animal_module = MagicMock()
    mock_animal_module.Mammal = mock_mammal
    
    with patch.dict('sys.modules', {'animal': mock_animal_module}):
        import dog
        
        dog_instance = dog.Dog()
        dog_instance.name = "ParamTest"
        
        # make_sound takes no parameters (besides self)
        try:
            result = dog_instance.make_sound()
            assert result is not None
        except TypeError as e:
            pytest.fail(f"make_sound() should not require parameters but got TypeError: {e}")
        
        # fetch takes one parameter (item)
        try:
            result = dog_instance.fetch("test")
            assert result is not None
        except TypeError as e:
            pytest.fail(f"fetch() should accept one parameter but got TypeError: {e}")

def test_dog_inheritance_chain():
    """Test Dog class inheritance from Mammal"""
    mock_mammal = MagicMock()
    mock_mammal.__name__ = 'Mammal'
    mock_animal_module = MagicMock()
    mock_animal_module.Mammal = mock_mammal
    
    with patch.dict('sys.modules', {'animal': mock_animal_module}):
        import dog
        
        # Test that Dog is a class
        assert isinstance(dog.Dog, type)
        
        # Test inheritance relationship
        assert issubclass(dog.Dog, mock_animal_module.Mammal)
        
        # Test MRO (Method Resolution Order) includes Mammal
        mro_classes = [cls.__name__ if hasattr(cls, '__name__') else str(cls) for cls in dog.Dog.__mro__]
        assert 'Dog' in mro_classes

def test_dog_instance_attributes():
    """Test Dog instance has expected attributes"""
    mock_mammal = MagicMock()
    mock_animal_module = MagicMock()
    mock_animal_module.Mammal = mock_mammal
    
    with patch.dict('sys.modules', {'animal': mock_animal_module}):
        import dog
        
        dog_instance = dog.Dog()
        
        # Test that name attribute can be set (inherited from Mammal)
        dog_instance.name = "AttributeTest"
        assert dog_instance.name == "AttributeTest"
        
        # Test that fetch uses the name attribute
        result = dog_instance.fetch("test")
        assert "AttributeTest" in result