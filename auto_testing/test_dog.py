import sys
import pytest
from unittest.mock import MagicMock
import inspect

# Mock the animal module and Mammal class before importing target
class MockMammal:
    """Mock Mammal class that can be properly inherited from."""
    def __init__(self, name="TestDog"):
        self.name = name

mock_animal_module = MagicMock()
mock_animal_module.Mammal = MockMammal
sys.modules['animal'] = mock_animal_module

# Add target directory to path if needed
target_dir = "/mnt/c/codebase-generation/ast_hopping_impl/testing/test_codebase"
if target_dir not in sys.path:
    sys.path.insert(0, target_dir)

# Import the target module - let real code bugs cause test failures
try:
    import dog
except ModuleNotFoundError as e:
    if 'dog' in str(e):
        pytest.skip(f"Target module 'dog' not found at {target_dir}/dog.py. Error: {e}. This test verifies Dog class methods: make_sound() and fetch(). Ensure dog.py exists in the expected location.")
    else:
        pytest.skip(f"Import dependency missing: {e}. This test requires the target dog.py module and mocks the animal.Mammal dependency. Install missing dependencies. This test verifies Dog class functionality including inheritance from Mammal and methods make_sound(), fetch().")
except ImportError as e:
    if 'animal' in str(e):
        pytest.skip(f"Animal module import failed despite mocking: {e}. This may indicate a complex import issue. This test verifies Dog class inheritance from animal.Mammal and methods make_sound(), fetch().")
    else:
        # Let other import errors fail the test to catch real bugs
        raise

class TestDog:
    """Test suite for Dog class functionality."""
    
    @pytest.fixture
    def dog_instance(self):
        """Create a Dog instance for testing."""
        return dog.Dog()
    
    @pytest.fixture
    def named_dog_instance(self):
        """Create a Dog instance with a specific name for testing."""
        return dog.Dog("Buddy")
    
    def test_dog_class_exists(self):
        """Verify Dog class can be accessed."""
        assert hasattr(dog, 'Dog')
        assert isinstance(dog.Dog, type)
    
    def test_dog_instantiation_no_args(self):
        """Test Dog class can be instantiated without arguments."""
        dog_instance = dog.Dog()
        assert dog_instance is not None
        assert isinstance(dog_instance, dog.Dog)
        assert hasattr(dog_instance, 'name')
        assert dog_instance.name == "TestDog"  # Default from MockMammal
    
    def test_dog_instantiation_with_name(self):
        """Test Dog class can be instantiated with name argument."""
        dog_instance = dog.Dog("Rex")
        assert dog_instance is not None
        assert isinstance(dog_instance, dog.Dog)
        assert hasattr(dog_instance, 'name')
        assert dog_instance.name == "Rex"
    
    def test_make_sound_method_exists(self):
        """Verify make_sound method exists and is callable."""
        assert hasattr(dog.Dog, 'make_sound')
        assert callable(getattr(dog.Dog, 'make_sound'))
    
    def test_make_sound_returns_bark(self, dog_instance):
        """Test make_sound method returns 'Bark'."""
        result = dog_instance.make_sound()
        assert result == "Bark"
        assert isinstance(result, str)
    
    def test_make_sound_multiple_calls(self, dog_instance):
        """Test make_sound method consistency across multiple calls."""
        result1 = dog_instance.make_sound()
        result2 = dog_instance.make_sound()
        assert result1 == result2 == "Bark"
    
    def test_make_sound_signature(self, dog_instance):
        """Test make_sound method signature."""
        sig = inspect.signature(dog_instance.make_sound)
        params = list(sig.parameters.keys())
        # Should only have 'self' parameter (which is bound in instance methods)
        assert len(params) == 0  # No additional parameters beyond self
    
    def test_fetch_method_exists(self):
        """Verify fetch method exists and is callable."""
        assert hasattr(dog.Dog, 'fetch')
        assert callable(getattr(dog.Dog, 'fetch'))
    
    def test_fetch_signature(self, dog_instance):
        """Test fetch method signature."""
        sig = inspect.signature(dog_instance.fetch)
        params = list(sig.parameters.keys())
        # Should have exactly one parameter beyond self
        assert len(params) == 1
        assert 'item' in params
    
    def test_fetch_with_ball(self, dog_instance):
        """Test fetch method with ball item."""
        result = dog_instance.fetch("ball")
        expected = f"{dog_instance.name} fetched the ball."
        assert result == expected
        assert isinstance(result, str)
    
    def test_fetch_with_stick(self, dog_instance):
        """Test fetch method with stick item."""
        result = dog_instance.fetch("stick")
        expected = f"{dog_instance.name} fetched the stick."
        assert result == expected
    
    def test_fetch_with_frisbee(self, named_dog_instance):
        """Test fetch method with frisbee item using named dog."""
        result = named_dog_instance.fetch("frisbee")
        expected = f"{named_dog_instance.name} fetched the frisbee."
        assert result == expected
    
    def test_fetch_with_empty_string(self, dog_instance):
        """Test fetch method with empty string item."""
        result = dog_instance.fetch("")
        expected = f"{dog_instance.name} fetched the ."
        assert result == expected
    
    def test_fetch_with_numeric_item(self, dog_instance):
        """Test fetch method with numeric item."""
        result = dog_instance.fetch(123)
        expected = f"{dog_instance.name} fetched the 123."
        assert result == expected
    
    def test_fetch_with_none(self, dog_instance):
        """Test fetch method with None item."""
        result = dog_instance.fetch(None)
        expected = f"{dog_instance.name} fetched the None."
        assert result == expected
    
    def test_fetch_with_boolean(self, dog_instance):
        """Test fetch method with boolean item."""
        result = dog_instance.fetch(True)
        expected = f"{dog_instance.name} fetched the True."
        assert result == expected
    
    def test_dog_inherits_from_mammal(self):
        """Verify Dog class inheritance from Mammal."""
        # Check that MockMammal is in the method resolution order or base classes
        bases = [base.__name__ for base in dog.Dog.__mro__ if hasattr(base, '__name__')]
        mammal_found = any('Mammal' in name for name in bases)
        
        # Also check direct base classes
        direct_bases = [base.__name__ for base in dog.Dog.__bases__ if hasattr(base, '__name__')]
        mammal_in_bases = any('Mammal' in name for name in direct_bases)
        
        assert mammal_found or mammal_in_bases, f"Dog should inherit from Mammal. MRO: {bases}, Bases: {direct_bases}"
    
    def test_dog_is_subclass_of_mammal(self):
        """Test that Dog is a proper subclass of MockMammal."""
        # Since we mocked Mammal, check that Dog is a subclass
        assert issubclass(dog.Dog, MockMammal)
        
        # Also verify the inheritance chain
        mro_classes = dog.Dog.__mro__
        assert MockMammal in mro_classes
    
    def test_dog_has_name_attribute_for_fetch(self, dog_instance):
        """Verify dog instance has name attribute needed for fetch method."""
        assert hasattr(dog_instance, 'name')
        assert dog_instance.name is not None
        
        # Test that fetch actually uses the name
        original_name = dog_instance.name
        result = dog_instance.fetch("toy")
        assert original_name in result
        assert "fetched the toy" in result
    
    def test_dog_name_can_be_changed(self, dog_instance):
        """Test that dog name can be modified and affects fetch output."""
        dog_instance.name = "CustomName"
        result = dog_instance.fetch("bone")
        assert "CustomName" in result
        assert result == "CustomName fetched the bone."
    
    def test_multiple_dog_instances(self):
        """Test creating multiple Dog instances with different names."""
        dog1 = dog.Dog("Buddy")
        dog2 = dog.Dog("Rex")
        
        # Test both have different names
        assert dog1.name == "Buddy"
        assert dog2.name == "Rex"
        
        # Test make_sound works for both
        assert dog1.make_sound() == "Bark"
        assert dog2.make_sound() == "Bark"
        
        # Test fetch works for both with their respective names
        assert dog1.fetch("ball") == "Buddy fetched the ball."
        assert dog2.fetch("stick") == "Rex fetched the stick."
    
    def test_method_return_types(self, dog_instance):
        """Verify methods return correct types."""
        sound = dog_instance.make_sound()
        assert isinstance(sound, str)
        
        fetch_result = dog_instance.fetch("item")
        assert isinstance(fetch_result, str)
    
    def test_fetch_string_formatting(self, dog_instance):
        """Test that fetch method properly formats strings."""
        dog_instance.name = "TestDog"
        result = dog_instance.fetch("ball")
        
        # Verify the exact format
        assert result.startswith(dog_instance.name)
        assert "fetched the" in result
        assert result.endswith("ball.")
        
        # Verify exact string construction
        expected_pattern = f"{dog_instance.name} fetched the ball."
        assert result == expected_pattern
    
    def test_fetch_with_complex_item_names(self, dog_instance):
        """Test fetch method with complex item names."""
        complex_items = [
            "red ball",
            "big stick",
            "flying frisbee",
            "squeaky toy",
            "tennis ball"
        ]
        
        for item in complex_items:
            result = dog_instance.fetch(item)
            assert result == f"{dog_instance.name} fetched the {item}."
    
    def test_dog_class_methods_independent(self):
        """Test that Dog class methods work independently."""
        dog_instance = dog.Dog("TestDog")
        
        # Test make_sound doesn't affect fetch
        sound = dog_instance.make_sound()
        fetch_result = dog_instance.fetch("toy")
        
        assert sound == "Bark"
        assert fetch_result == "TestDog fetched the toy."
        
        # Test calling methods in different order
        fetch_first = dog_instance.fetch("ball")
        sound_after = dog_instance.make_sound()
        
        assert fetch_first == "TestDog fetched the ball."
        assert sound_after == "Bark"
    
    def test_fetch_preserves_item_type_in_string(self, dog_instance):
        """Test that fetch method converts item to string properly."""
        # Test with different types
        items_and_expected = [
            (42, "42"),
            (3.14, "3.14"),
            (True, "True"),
            (False, "False"),
            ([], "[]"),
            ({}, "{}"),
            (None, "None")
        ]
        
        for item, expected_str in items_and_expected:
            result = dog_instance.fetch(item)
            assert expected_str in result
            assert result == f"{dog_instance.name} fetched the {expected_str}."
    
    def test_dog_constructor_behavior(self):
        """Test Dog constructor behavior in detail."""
        # Test with positional argument
        dog1 = dog.Dog("Spot")
        assert dog1.name == "Spot"
        
        # Test default behavior
        dog2 = dog.Dog()
        assert dog2.name == "TestDog"  # From MockMammal default
        
        # Test that each instance is independent
        dog1.name = "ChangedName"
        assert dog1.name == "ChangedName"
        assert dog2.name == "TestDog"  # Should not be affected
    
    def test_method_accessibility(self, dog_instance):
        """Test that all required methods are accessible on instances."""
        # Verify both methods exist on the instance
        assert hasattr(dog_instance, 'make_sound')
        assert hasattr(dog_instance, 'fetch')
        
        # Verify they are callable
        assert callable(dog_instance.make_sound)
        assert callable(dog_instance.fetch)
        
        # Verify they are bound methods
        assert hasattr(dog_instance.make_sound, '__self__')
        assert hasattr(dog_instance.fetch, '__self__')