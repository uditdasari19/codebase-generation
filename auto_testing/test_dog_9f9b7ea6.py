import pytest
import sys
import os
from unittest.mock import MagicMock

# Mock the animal module before importing dog
class MockMammal:
    def __init__(self, name=None, *args, **kwargs):
        self.name = name or "TestDog"

# Mock the entire animal module
mock_animal_module = MagicMock()
mock_animal_module.Mammal = MockMammal
sys.modules['animal'] = mock_animal_module

# Try to import the target module with proper path handling
try:
    # First try direct import
    import dog
except ImportError:
    try:
        # Try adding the target directory to path
        target_dir = '/mnt/c/codebase-generation/ast_hopping_impl/testing/test_codebase'
        if target_dir not in sys.path:
            sys.path.insert(0, target_dir)
        import dog
    except ImportError as e:
        pytest.skip(f"Cannot import target module 'dog' due to missing dependencies or file not found. Error: {e}. "
                    f"Target file path: /mnt/c/codebase-generation/ast_hopping_impl/testing/test_codebase/dog.py. "
                    f"This test was attempting to verify Dog class functionality including make_sound() and fetch() methods. "
                    f"Common causes: 1) Target file does not exist, 2) Missing 'animal' module dependency, "
                    f"3) Path configuration issue. Install missing dependencies or check file path.")
    except Exception as e:
        # Let other exceptions (syntax errors, name errors, etc.) propagate as test failures
        pytest.fail(f"Target module 'dog' has code errors that prevent import. Error: {type(e).__name__}: {e}. "
                   f"This indicates a bug in the target code that needs to be fixed. "
                   f"Common issues: syntax errors, undefined variables, type errors.")

class TestDog:
    @pytest.fixture
    def dog_instance(self):
        """Create a Dog instance for testing."""
        return dog.Dog(name="Buddy")
    
    def test_dog_class_exists(self):
        """Test that Dog class is defined."""
        assert hasattr(dog, 'Dog')
        assert callable(dog.Dog)
    
    def test_dog_inheritance(self):
        """Test that Dog inherits from Mammal."""
        dog_instance = dog.Dog()
        assert isinstance(dog_instance, MockMammal)
    
    def test_dog_instantiation(self):
        """Test Dog class can be instantiated."""
        dog_instance = dog.Dog()
        assert dog_instance is not None
        assert hasattr(dog_instance, 'name')
        
    def test_dog_instantiation_with_name(self):
        """Test Dog class can be instantiated with name."""
        dog_instance = dog.Dog(name="Rex")
        assert dog_instance.name == "Rex"
    
    def test_make_sound_method_exists(self, dog_instance):
        """Test that make_sound method exists and is callable."""
        assert hasattr(dog_instance, 'make_sound')
        assert callable(dog_instance.make_sound)
    
    def test_make_sound_returns_bark(self, dog_instance):
        """Test that make_sound returns 'Bark'."""
        result = dog_instance.make_sound()
        assert result == "Bark"
    
    def test_make_sound_no_parameters(self):
        """Test make_sound method takes no parameters."""
        dog_instance = dog.Dog()
        result = dog_instance.make_sound()
        assert result == "Bark"
    
    def test_fetch_method_exists(self, dog_instance):
        """Test that fetch method exists and is callable."""
        assert hasattr(dog_instance, 'fetch')
        assert callable(dog_instance.fetch)
    
    def test_fetch_with_item(self, dog_instance):
        """Test fetch method with an item."""
        result = dog_instance.fetch("ball")
        expected = f"{dog_instance.name} fetched the ball."
        assert result == expected
    
    def test_fetch_with_different_items(self, dog_instance):
        """Test fetch method with different items."""
        test_cases = ["stick", "bone", "frisbee", "toy"]
        for item in test_cases:
            result = dog_instance.fetch(item)
            expected = f"{dog_instance.name} fetched the {item}."
            assert result == expected
    
    def test_fetch_with_string_item(self):
        """Test fetch method with string items using default name."""
        dog_instance = dog.Dog()
        result = dog_instance.fetch("ball")
        expected = f"{dog_instance.name} fetched the ball."
        assert result == expected
    
    def test_fetch_with_empty_string(self, dog_instance):
        """Test fetch method with empty string."""
        result = dog_instance.fetch("")
        expected = f"{dog_instance.name} fetched the ."
        assert result == expected
    
    def test_fetch_with_none(self, dog_instance):
        """Test fetch method with None."""
        result = dog_instance.fetch(None)
        expected = f"{dog_instance.name} fetched the None."
        assert result == expected
    
    def test_fetch_with_numeric_item(self, dog_instance):
        """Test fetch method with numeric item."""
        result = dog_instance.fetch(123)
        expected = f"{dog_instance.name} fetched the 123."
        assert result == expected
    
    def test_dog_methods_work_without_explicit_name(self):
        """Test Dog methods work when no name is provided."""
        dog_instance = dog.Dog()
        
        # make_sound should work
        sound = dog_instance.make_sound()
        assert sound == "Bark"
        
        # fetch should work with default name
        result = dog_instance.fetch("ball")
        assert "fetched the ball." in result
        assert dog_instance.name in result
    
    def test_dog_name_attribute_accessibility(self):
        """Test that Dog instances have accessible name attribute."""
        dog_instance = dog.Dog(name="Fluffy")
        assert dog_instance.name == "Fluffy"
        
        # Test that name can be changed
        dog_instance.name = "Spot"
        assert dog_instance.name == "Spot"
        
        # Test fetch still works after name change
        result = dog_instance.fetch("stick")
        assert "Spot fetched the stick." == result
    
    def test_fetch_parameter_required(self):
        """Test that fetch method requires an item parameter."""
        dog_instance = dog.Dog()
        # This should raise TypeError if item parameter is missing
        with pytest.raises(TypeError):
            dog_instance.fetch()