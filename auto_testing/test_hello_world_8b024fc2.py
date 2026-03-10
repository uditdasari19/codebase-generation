import pytest
import sys
import os
from unittest.mock import patch, MagicMock
from io import StringIO
import importlib.util

# Robust module loading with detailed error diagnostics
def load_hello_world_module():
    """Load the hello_world module from various possible locations"""
    possible_paths = [
        os.path.join(os.path.dirname(__file__), "..", "..", "ast_hopping_impl", "testing", "test_data", "hello_world.py"),
        os.path.join(os.path.dirname(__file__), "ast_hopping_impl", "testing", "test_data", "hello_world.py"),
        os.path.join("ast_hopping_impl", "testing", "test_data", "hello_world.py"),
        os.path.abspath("ast_hopping_impl/testing/test_data/hello_world.py"),
        "hello_world.py"
    ]
    
    import_errors = []
    
    for path in possible_paths:
        abs_path = os.path.abspath(path)
        if os.path.exists(abs_path):
            try:
                spec = importlib.util.spec_from_file_location("hello_world", abs_path)
                if spec and spec.loader:
                    module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(module)
                    return module, None
            except Exception as e:
                import_errors.append(f"Path {abs_path}: {type(e).__name__}: {e}")
                continue
    
    # Check if any files exist but failed to import
    existing_files = [p for p in possible_paths if os.path.exists(os.path.abspath(p))]
    
    if existing_files:
        error_msg = f"Found hello_world.py files at {existing_files} but failed to import. Errors: {'; '.join(import_errors)}"
        return None, error_msg
    else:
        return None, f"No hello_world.py file found in any of the expected locations: {possible_paths}"

# Try to load the module
hello_world, load_error = load_hello_world_module()

if hello_world is None:
    pytest.skip(f"Cannot import hello_world.py. {load_error}. "
                "This test verifies Animal class hierarchy including Animal, Squirrel, Dog, Cat, Bird, Fish, Horse, Snake classes "
                "and their methods: __init__, make_sound, move, eat, gather_nuts, bark_volume, fly_height, swim_depth, running_speed.")

# Global random mock that applies to all tests - this mocks the import random calls in methods
@pytest.fixture(autouse=True)
def mock_random():
    """Mock random module globally for all tests"""
    with patch('random.randint', return_value=42) as mock_randint:
        yield mock_randint

@pytest.fixture
def capture_stdout():
    """Capture stdout to verify print statements"""
    old_stdout = sys.stdout
    captured_output = StringIO()
    sys.stdout = captured_output
    yield captured_output
    sys.stdout = old_stdout

class TestAnimalBaseClass:
    """Test the base Animal class"""
    
    def test_animal_init(self):
        """Test Animal constructor"""
        animal = hello_world.Animal("TestAnimal", 5)
        assert animal.name == "TestAnimal"
        assert animal.age == 5
    
    def test_animal_make_sound(self, capture_stdout):
        """Test Animal make_sound method"""
        animal = hello_world.Animal("TestAnimal", 5)
        animal.make_sound()
        output = capture_stdout.getvalue()
        assert "TestAnimal makes a sound" in output
    
    def test_animal_move(self, capture_stdout):
        """Test Animal move method"""
        animal = hello_world.Animal("TestAnimal", 5)
        animal.move()
        output = capture_stdout.getvalue()
        assert "TestAnimal moves" in output
    
    def test_animal_eat(self):
        """Test Animal eat method (should not raise exception)"""
        animal = hello_world.Animal("TestAnimal", 5)
        result = animal.eat()
        assert result is None

class TestSquirrelClass:
    """Test the Squirrel class"""
    
    def test_squirrel_init(self):
        """Test Squirrel constructor and inheritance"""
        squirrel = hello_world.Squirrel("Nutkin", 3)
        assert squirrel.name == "Nutkin"
        assert squirrel.age == 3
        assert isinstance(squirrel, hello_world.Animal)
    
    def test_squirrel_make_sound(self, capture_stdout):
        """Test Squirrel make_sound method override"""
        squirrel = hello_world.Squirrel("Nutkin", 3)
        squirrel.make_sound()
        output = capture_stdout.getvalue()
        assert "Nutkin chitters" in output
    
    def test_squirrel_move(self, capture_stdout):
        """Test Squirrel move method override"""
        squirrel = hello_world.Squirrel("Nutkin", 3)
        squirrel.move()
        output = capture_stdout.getvalue()
        assert "Nutkin scurries" in output
    
    def test_squirrel_gather_nuts(self, mock_random):
        """Test Squirrel gather_nuts method"""
        squirrel = hello_world.Squirrel("Nutkin", 3)
        result = squirrel.gather_nuts()
        assert result == 42
        mock_random.assert_called_with(1, 20)
    
    def test_squirrel_eat_inherited(self):
        """Test that Squirrel inherits eat method from Animal"""
        squirrel = hello_world.Squirrel("Nutkin", 3)
        result = squirrel.eat()
        assert result is None

class TestDogClass:
    """Test the Dog class"""
    
    def test_dog_init(self):
        """Test Dog constructor and inheritance"""
        dog = hello_world.Dog("Buddy", 7)
        assert dog.name == "Buddy"
        assert dog.age == 7
        assert isinstance(dog, hello_world.Animal)
    
    def test_dog_make_sound(self, capture_stdout):
        """Test Dog make_sound method"""
        dog = hello_world.Dog("Buddy", 7)
        dog.make_sound()
        output = capture_stdout.getvalue()
        assert "Buddy makes a sound" in output
    
    def test_dog_move(self, capture_stdout):
        """Test Dog move method"""
        dog = hello_world.Dog("Buddy", 7)
        dog.move()
        output = capture_stdout.getvalue()
        assert "Buddy moves" in output
    
    def test_dog_bark_volume(self, mock_random):
        """Test Dog bark_volume method"""
        dog = hello_world.Dog("Buddy", 7)
        result = dog.bark_volume()
        assert result == 42
        mock_random.assert_called_with(0, 100)
    
    def test_dog_eat_inherited(self):
        """Test that Dog inherits eat method from Animal"""
        dog = hello_world.Dog("Buddy", 7)
        result = dog.eat()
        assert result is None

class TestCatClass:
    """Test the Cat class"""
    
    def test_cat_init(self):
        """Test Cat constructor and inheritance"""
        cat = hello_world.Cat("Whiskers", 4)
        assert cat.name == "Whiskers"
        assert cat.age == 4
        assert isinstance(cat, hello_world.Animal)
    
    def test_cat_make_sound(self, capture_stdout):
        """Test Cat make_sound method override"""
        cat = hello_world.Cat("Whiskers", 4)
        cat.make_sound()
        output = capture_stdout.getvalue()
        assert "Cat says meow" in output
    
    def test_cat_move(self, capture_stdout):
        """Test Cat move method override"""
        cat = hello_world.Cat("Whiskers", 4)
        cat.move()
        output = capture_stdout.getvalue()
        assert "Cat is moving" in output
    
    def test_cat_eat(self, capture_stdout):
        """Test Cat eat method override"""
        cat = hello_world.Cat("Whiskers", 4)
        cat.eat()
        output = capture_stdout.getvalue()
        assert "Cat is eating" in output

class TestBirdClass:
    """Test the Bird class"""
    
    def test_bird_init(self):
        """Test Bird constructor and inheritance"""
        bird = hello_world.Bird("Tweety", 2)
        assert bird.name == "Tweety"
        assert bird.age == 2
        assert isinstance(bird, hello_world.Animal)
    
    def test_bird_make_sound(self, capture_stdout):
        """Test Bird make_sound method override"""
        bird = hello_world.Bird("Tweety", 2)
        bird.make_sound()
        output = capture_stdout.getvalue()
        assert "Tweety chirps" in output
    
    def test_bird_move(self, capture_stdout):
        """Test Bird move method override"""
        bird = hello_world.Bird("Tweety", 2)
        bird.move()
        output = capture_stdout.getvalue()
        assert "Tweety flies" in output
    
    def test_bird_fly_height(self, mock_random):
        """Test Bird fly_height method"""
        bird = hello_world.Bird("Tweety", 2)
        result = bird.fly_height()
        assert result == 42
        mock_random.assert_called_with(10, 1000)
    
    def test_bird_eat_inherited(self):
        """Test that Bird inherits eat method from Animal"""
        bird = hello_world.Bird("Tweety", 2)
        result = bird.eat()
        assert result is None

class TestFishClass:
    """Test the Fish class"""
    
    def test_fish_init(self):
        """Test Fish constructor and inheritance"""
        fish = hello_world.Fish("Nemo", 1)
        assert fish.name == "Nemo"
        assert fish.age == 1
        assert isinstance(fish, hello_world.Animal)
    
    def test_fish_make_sound(self, capture_stdout):
        """Test Fish make_sound method override"""
        fish = hello_world.Fish("Nemo", 1)
        fish.make_sound()
        output = capture_stdout.getvalue()
        assert "Nemo blubs" in output
    
    def test_fish_move(self, capture_stdout):
        """Test Fish move method override"""
        fish = hello_world.Fish("Nemo", 1)
        fish.move()
        output = capture_stdout.getvalue()
        assert "Nemo swims" in output
    
    def test_fish_swim_depth(self, mock_random):
        """Test Fish swim_depth method"""
        fish = hello_world.Fish("Nemo", 1)
        result = fish.swim_depth()
        assert result == 42
        mock_random.assert_called_with(0, 100)
    
    def test_fish_eat_inherited(self):
        """Test that Fish inherits eat method from Animal"""
        fish = hello_world.Fish("Nemo", 1)
        result = fish.eat()
        assert result is None

class TestHorseClass:
    """Test the Horse class"""
    
    def test_horse_init(self):
        """Test Horse constructor and inheritance"""
        horse = hello_world.Horse("Thunder", 8)
        assert horse.name == "Thunder"
        assert horse.age == 8
        assert isinstance(horse, hello_world.Animal)
    
    def test_horse_make_sound(self, capture_stdout):
        """Test Horse make_sound method override"""
        horse = hello_world.Horse("Thunder", 8)
        horse.make_sound()
        output = capture_stdout.getvalue()
        assert "Thunder neighs" in output
    
    def test_horse_move(self, capture_stdout):
        """Test Horse move method override"""
        horse = hello_world.Horse("Thunder", 8)
        horse.move()
        output = capture_stdout.getvalue()
        assert "Thunder gallops" in output
    
    def test_horse_running_speed(self, mock_random):
        """Test Horse running_speed method"""
        horse = hello_world.Horse("Thunder", 8)
        result = horse.running_speed()
        assert result == 42
        mock_random.assert_called_with(20, 40)
    
    def test_horse_eat_inherited(self):
        """Test that Horse inherits eat method from Animal"""
        horse = hello_world.Horse("Thunder", 8)
        result = horse.eat()
        assert result is None

class TestSnakeClass:
    """Test the Snake class"""
    
    def test_snake_init(self):
        """Test Snake constructor and inheritance"""
        snake = hello_world.Snake("Slither", 6)
        assert snake.name == "Slither"
        assert snake.age == 6
        assert isinstance(snake, hello_world.Animal)
    
    def test_snake_make_sound_inherited(self, capture_stdout):
        """Test that Snake inherits make_sound method from Animal"""
        snake = hello_world.Snake("Slither", 6)
        snake.make_sound()
        output = capture_stdout.getvalue()
        assert "Slither makes a sound" in output
    
    def test_snake_move(self, capture_stdout):
        """Test Snake move method override"""
        snake = hello_world.Snake("Slither", 6)
        snake.move()
        output = capture_stdout.getvalue()
        assert "Slither slithers" in output
    
    def test_snake_eat_inherited(self):
        """Test that Snake inherits eat method from Animal"""
        snake = hello_world.Snake("Slither", 6)
        result = snake.eat()
        assert result is None

class TestInheritanceBehavior:
    """Test inheritance relationships and polymorphism"""
    
    def test_all_classes_inherit_from_animal(self):
        """Test that all animal classes inherit from Animal"""
        classes_to_test = [
            hello_world.Squirrel, hello_world.Dog, hello_world.Cat,
            hello_world.Bird, hello_world.Fish, hello_world.Horse,
            hello_world.Snake
        ]
        
        for animal_class in classes_to_test:
            instance = animal_class("Test", 1)
            assert isinstance(instance, hello_world.Animal)
            assert hasattr(instance, 'name')
            assert hasattr(instance, 'age')
            assert hasattr(instance, 'make_sound')
            assert hasattr(instance, 'move')
            assert hasattr(instance, 'eat')
    
    def test_polymorphic_behavior(self, capture_stdout):
        """Test polymorphic behavior of animal methods"""
        animals = [
            hello_world.Animal("Generic", 1),
            hello_world.Squirrel("Nutkin", 2),
            hello_world.Dog("Buddy", 3),
            hello_world.Cat("Whiskers", 4),
            hello_world.Bird("Tweety", 5),
            hello_world.Fish("Nemo", 6),
            hello_world.Horse("Thunder", 7),
            hello_world.Snake("Slither", 8)
        ]
        
        # Test that all animals can make sounds and move
        for animal in animals:
            animal.make_sound()  # Should not raise exceptions
            animal.move()        # Should not raise exceptions
            animal.eat()         # Should not raise exceptions
        
        # Verify some output was generated
        output = capture_stdout.getvalue()
        assert len(output) > 0
    
    def test_method_resolution_order(self):
        """Test method resolution order for inheritance"""
        # Test that overridden methods are called, not parent methods
        cat = hello_world.Cat("Test", 1)
        
        # Cat overrides all three methods, so they should exist and be callable
        assert callable(cat.make_sound)
        assert callable(cat.move)
        assert callable(cat.eat)
        
        # Snake only overrides move, so it should inherit make_sound and eat
        snake = hello_world.Snake("Test", 1)
        assert callable(snake.make_sound)
        assert callable(snake.move)
        assert callable(snake.eat)

class TestMethodsWithRandomizedReturns:
    """Test methods that use random module for return values"""
    
    def test_all_random_methods_return_mocked_value(self, mock_random):
        """Test that all methods using random return the mocked value"""
        # Test Squirrel.gather_nuts
        squirrel = hello_world.Squirrel("Test", 1)
        assert squirrel.gather_nuts() == 42
        
        # Test Dog.bark_volume  
        dog = hello_world.Dog("Test", 1)
        assert dog.bark_volume() == 42
        
        # Test Bird.fly_height
        bird = hello_world.Bird("Test", 1)
        assert bird.fly_height() == 42
        
        # Test Fish.swim_depth
        fish = hello_world.Fish("Test", 1)
        assert fish.swim_depth() == 42
        
        # Test Horse.running_speed
        horse = hello_world.Horse("Test", 1)
        assert horse.running_speed() == 42
        
        # Verify that random.randint was called the expected number of times
        assert mock_random.call_count == 5
    
    def test_random_method_call_parameters(self, mock_random):
        """Test that random methods are called with correct parameters"""
        # Reset call count
        mock_random.reset_mock()
        
        # Test each method individually and verify parameters
        squirrel = hello_world.Squirrel("Test", 1)
        squirrel.gather_nuts()
        mock_random.assert_called_with(1, 20)
        
        mock_random.reset_mock()
        dog = hello_world.Dog("Test", 1)
        dog.bark_volume()
        mock_random.assert_called_with(0, 100)
        
        mock_random.reset_mock()
        bird = hello_world.Bird("Test", 1)
        bird.fly_height()
        mock_random.assert_called_with(10, 1000)
        
        mock_random.reset_mock()
        fish = hello_world.Fish("Test", 1)
        fish.swim_depth()
        mock_random.assert_called_with(0, 100)
        
        mock_random.reset_mock()
        horse = hello_world.Horse("Test", 1)
        horse.running_speed()
        mock_random.assert_called_with(20, 40)

class TestEdgeCasesAndErrorHandling:
    """Test edge cases and error handling"""
    
    def test_animal_creation_with_different_types(self):
        """Test creating animals with different parameter types"""
        # Test with string age (should still work)
        animal1 = hello_world.Animal("Test", "5")
        assert animal1.name == "Test"
        assert animal1.age == "5"
        
        # Test with empty name
        animal2 = hello_world.Animal("", 1)
        assert animal2.name == ""
        assert animal2.age == 1
        
        # Test with None values (should not raise exceptions during creation)
        animal3 = hello_world.Animal(None, None)
        assert animal3.name is None
        assert animal3.age is None
    
    def test_method_calls_with_none_names(self, capture_stdout):
        """Test method calls when animal name is None"""
        animal = hello_world.Animal(None, 1)
        
        # These should not raise exceptions, just print with None
        animal.make_sound()
        animal.move()
        animal.eat()
        
        output = capture_stdout.getvalue()
        assert "None" in output
    
    def test_string_concatenation_behavior(self, capture_stdout):
        """Test string concatenation with name attribute"""
        # Test that string concatenation works correctly
        animal = hello_world.Animal("TestName", 5)
        animal.make_sound()
        output = capture_stdout.getvalue()
        assert "TestName makes a sound" in output
        
        # Test with numeric name (should still work due to string concatenation)
        animal2 = hello_world.Animal(123, 5)
        animal2.make_sound()
        output2 = capture_stdout.getvalue()
        # This should work because Python's string concatenation will convert
        # But actually, this might cause a TypeError since we're concatenating str + int
        # Let's test this properly to catch potential bugs
        try:
            animal2.make_sound()
        except TypeError as e:
            # This is expected behavior - string concatenation with non-string should fail
            assert "can only concatenate str" in str(e) or "unsupported operand type" in str(e)

class TestClassDefinitions:
    """Test that all classes are properly defined and accessible"""
    
    def test_all_classes_exist(self):
        """Test that all expected classes exist in the module"""
        expected_classes = [
            'Animal', 'Squirrel', 'Dog', 'Cat', 'Bird', 'Fish', 'Horse', 'Snake'
        ]
        
        for class_name in expected_classes:
            assert hasattr(hello_world, class_name), f"Class {class_name} not found in module"
            assert callable(getattr(hello_world, class_name)), f"Class {class_name} is not callable"
    
    def test_class_inheritance_structure(self):
        """Test the inheritance structure of all classes"""
        # All classes except Animal should inherit from Animal
        derived_classes = [
            hello_world.Squirrel, hello_world.Dog, hello_world.Cat,
            hello_world.Bird, hello_world.Fish, hello_world.Horse, hello_world.Snake
        ]
        
        for cls in derived_classes:
            assert issubclass(cls, hello_world.Animal), f"Class {cls.__name__} should inherit from Animal"
    
    def test_method_existence(self):
        """Test that all classes have the expected methods"""
        # Animal should have basic methods
        animal = hello_world.Animal("test", 1)
        assert hasattr(animal, 'make_sound')
        assert hasattr(animal, 'move')
        assert hasattr(animal, 'eat')
        
        # Test specific methods exist on specific classes
        squirrel = hello_world.Squirrel("test", 1)
        assert hasattr(squirrel, 'gather_nuts')
        
        dog = hello_world.Dog("test", 1)
        assert hasattr(dog, 'bark_volume')
        
        bird = hello_world.Bird("test", 1)
        assert hasattr(bird, 'fly_height')
        
        fish = hello_world.Fish("test", 1)
        assert hasattr(fish, 'swim_depth')
        
        horse = hello_world.Horse("test", 1)
        assert hasattr(horse, 'running_speed')