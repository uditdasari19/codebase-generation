import pytest
import sys
import importlib.util
from unittest.mock import patch, MagicMock
from pathlib import Path

# Try multiple strategies to import the target module
target_module = None
import_error = None

# Strategy 1: Try direct import (if in same directory or PYTHONPATH)
try:
    import hello_world
    target_module = hello_world
except ImportError as e:
    import_error = e

# Strategy 2: Try relative path imports
if target_module is None:
    possible_paths = [
        Path(__file__).parent / "hello_world.py",
        Path(__file__).parent / "ast_hopping_impl" / "testing" / "test_data" / "hello_world.py",
        Path(__file__).parent.parent / "ast_hopping_impl" / "testing" / "test_data" / "hello_world.py",
        Path(__file__).parent.parent.parent / "ast_hopping_impl" / "testing" / "test_data" / "hello_world.py"
    ]
    
    for path in possible_paths:
        if path.exists():
            try:
                spec = importlib.util.spec_from_file_location("hello_world", path)
                target_module = importlib.util.module_from_spec(spec)
                sys.modules["hello_world"] = target_module
                spec.loader.exec_module(target_module)
                break
            except Exception as e:
                import_error = e
                continue

if target_module is None:
    pytest.skip(f"Cannot import target module 'hello_world'. Last error: {import_error}. Ensure the hello_world.py file exists at ast_hopping_impl/testing/test_data/hello_world.py or in PYTHONPATH. This test verifies animal class functionality including inheritance, method overrides, and random number generation in methods like gather_nuts(), bark_volume(), fly_height(), swim_depth(), and running_speed().")

# Use the imported module
hello_world = target_module

@pytest.fixture
def mock_random():
    """Mock random module for methods that import it locally."""
    with patch('random.randint') as mock_randint:
        mock_randint.return_value = 42  # Fixed value for testing
        yield mock_randint

@pytest.fixture
def mock_print():
    """Mock print function to avoid cluttering test output."""
    with patch('builtins.print') as mock_print_func:
        yield mock_print_func

class TestAnimal:
    """Test the base Animal class."""
    
    def test_animal_init(self):
        """Test Animal constructor with valid parameters."""
        animal = hello_world.Animal("Test Animal", 5)
        assert animal.name == "Test Animal"
        assert animal.age == 5
    
    def test_animal_init_different_types(self):
        """Test Animal constructor with different parameter types."""
        animal1 = hello_world.Animal("Dog", 0)
        assert animal1.name == "Dog"
        assert animal1.age == 0
        
        animal2 = hello_world.Animal("", 100)
        assert animal2.name == ""
        assert animal2.age == 100
    
    def test_animal_make_sound(self, mock_print):
        """Test Animal make_sound method prints correct message."""
        animal = hello_world.Animal("Test Animal", 5)
        animal.make_sound()
        mock_print.assert_called_once_with("Test Animal makes a sound")
    
    def test_animal_move(self, mock_print):
        """Test Animal move method prints correct message."""
        animal = hello_world.Animal("Test Animal", 5)
        animal.move()
        mock_print.assert_called_once_with("Test Animal moves")
    
    def test_animal_eat(self):
        """Test Animal eat method returns None (pass implementation)."""
        animal = hello_world.Animal("Test Animal", 5)
        result = animal.eat()
        assert result is None

class TestSquirrel:
    """Test the Squirrel class."""
    
    def test_squirrel_init(self):
        """Test Squirrel constructor inherits from Animal."""
        squirrel = hello_world.Squirrel("Nutkin", 3)
        assert squirrel.name == "Nutkin"
        assert squirrel.age == 3
    
    def test_squirrel_make_sound(self, mock_print):
        """Test Squirrel overrides make_sound method correctly."""
        squirrel = hello_world.Squirrel("Nutkin", 3)
        squirrel.make_sound()
        mock_print.assert_called_once_with("Nutkin chitters")
    
    def test_squirrel_move(self, mock_print):
        """Test Squirrel overrides move method correctly."""
        squirrel = hello_world.Squirrel("Nutkin", 3)
        squirrel.move()
        mock_print.assert_called_once_with("Nutkin scurries")
    
    def test_squirrel_gather_nuts(self, mock_random):
        """Test Squirrel gather_nuts method uses random.randint correctly."""
        squirrel = hello_world.Squirrel("Nutkin", 3)
        result = squirrel.gather_nuts()
        assert result == 42
        mock_random.assert_called_once_with(1, 20)
    
    def test_squirrel_gather_nuts_returns_int(self, mock_random):
        """Test Squirrel gather_nuts returns integer type."""
        mock_random.return_value = 15
        squirrel = hello_world.Squirrel("Nutkin", 3)
        result = squirrel.gather_nuts()
        assert isinstance(result, int)
        assert result == 15

class TestDog:
    """Test the Dog class."""
    
    def test_dog_init(self):
        """Test Dog constructor inherits from Animal."""
        dog = hello_world.Dog("Buddy", 4)
        assert dog.name == "Buddy"
        assert dog.age == 4
    
    def test_dog_make_sound(self, mock_print):
        """Test Dog make_sound method."""
        dog = hello_world.Dog("Buddy", 4)
        dog.make_sound()
        mock_print.assert_called_once_with("Buddy makes a sound")
    
    def test_dog_move(self, mock_print):
        """Test Dog move method."""
        dog = hello_world.Dog("Buddy", 4)
        dog.move()
        mock_print.assert_called_once_with("Buddy moves")
    
    def test_dog_bark_volume(self, mock_random):
        """Test Dog bark_volume method uses random.randint correctly."""
        dog = hello_world.Dog("Buddy", 4)
        result = dog.bark_volume()
        assert result == 42
        mock_random.assert_called_once_with(0, 100)
    
    def test_dog_bark_volume_returns_int(self, mock_random):
        """Test Dog bark_volume returns integer type."""
        mock_random.return_value = 75
        dog = hello_world.Dog("Buddy", 4)
        result = dog.bark_volume()
        assert isinstance(result, int)
        assert result == 75

class TestCat:
    """Test the Cat class."""
    
    def test_cat_init(self):
        """Test Cat constructor inherits from Animal."""
        cat = hello_world.Cat("Whiskers", 2)
        assert cat.name == "Whiskers"
        assert cat.age == 2
    
    def test_cat_make_sound(self, mock_print):
        """Test Cat overrides make_sound with hardcoded message."""
        cat = hello_world.Cat("Whiskers", 2)
        cat.make_sound()
        mock_print.assert_called_once_with("Cat says meow")
    
    def test_cat_move(self, mock_print):
        """Test Cat overrides move with hardcoded message."""
        cat = hello_world.Cat("Whiskers", 2)
        cat.move()
        mock_print.assert_called_once_with("Cat is moving")
    
    def test_cat_eat(self, mock_print):
        """Test Cat overrides eat method."""
        cat = hello_world.Cat("Whiskers", 2)
        cat.eat()
        mock_print.assert_called_once_with("Cat is eating")

class TestBird:
    """Test the Bird class."""
    
    def test_bird_init(self):
        """Test Bird constructor inherits from Animal."""
        bird = hello_world.Bird("Tweety", 1)
        assert bird.name == "Tweety"
        assert bird.age == 1
    
    def test_bird_make_sound(self, mock_print):
        """Test Bird overrides make_sound method."""
        bird = hello_world.Bird("Tweety", 1)
        bird.make_sound()
        mock_print.assert_called_once_with("Tweety chirps")
    
    def test_bird_move(self, mock_print):
        """Test Bird overrides move method."""
        bird = hello_world.Bird("Tweety", 1)
        bird.move()
        mock_print.assert_called_once_with("Tweety flies")
    
    def test_bird_fly_height(self, mock_random):
        """Test Bird fly_height method uses random.randint correctly."""
        bird = hello_world.Bird("Tweety", 1)
        result = bird.fly_height()
        assert result == 42
        mock_random.assert_called_once_with(10, 1000)
    
    def test_bird_fly_height_returns_int(self, mock_random):
        """Test Bird fly_height returns integer type."""
        mock_random.return_value = 500
        bird = hello_world.Bird("Tweety", 1)
        result = bird.fly_height()
        assert isinstance(result, int)
        assert result == 500

class TestFish:
    """Test the Fish class."""
    
    def test_fish_init(self):
        """Test Fish constructor inherits from Animal."""
        fish = hello_world.Fish("Nemo", 1)
        assert fish.name == "Nemo"
        assert fish.age == 1
    
    def test_fish_make_sound(self, mock_print):
        """Test Fish overrides make_sound method."""
        fish = hello_world.Fish("Nemo", 1)
        fish.make_sound()
        mock_print.assert_called_once_with("Nemo blubs")
    
    def test_fish_move(self, mock_print):
        """Test Fish overrides move method."""
        fish = hello_world.Fish("Nemo", 1)
        fish.move()
        mock_print.assert_called_once_with("Nemo swims")
    
    def test_fish_swim_depth(self, mock_random):
        """Test Fish swim_depth method uses random.randint correctly."""
        fish = hello_world.Fish("Nemo", 1)
        result = fish.swim_depth()
        assert result == 42
        mock_random.assert_called_once_with(0, 100)
    
    def test_fish_swim_depth_returns_int(self, mock_random):
        """Test Fish swim_depth returns integer type."""
        mock_random.return_value = 50
        fish = hello_world.Fish("Nemo", 1)
        result = fish.swim_depth()
        assert isinstance(result, int)
        assert result == 50

class TestHorse:
    """Test the Horse class."""
    
    def test_horse_init(self):
        """Test Horse constructor inherits from Animal."""
        horse = hello_world.Horse("Thunder", 8)
        assert horse.name == "Thunder"
        assert horse.age == 8
    
    def test_horse_make_sound(self, mock_print):
        """Test Horse overrides make_sound method."""
        horse = hello_world.Horse("Thunder", 8)
        horse.make_sound()
        mock_print.assert_called_once_with("Thunder neighs")
    
    def test_horse_move(self, mock_print):
        """Test Horse overrides move method."""
        horse = hello_world.Horse("Thunder", 8)
        horse.move()
        mock_print.assert_called_once_with("Thunder gallops")
    
    def test_horse_running_speed(self, mock_random):
        """Test Horse running_speed method uses random.randint correctly."""
        horse = hello_world.Horse("Thunder", 8)
        result = horse.running_speed()
        assert result == 42
        mock_random.assert_called_once_with(20, 40)
    
    def test_horse_running_speed_returns_int(self, mock_random):
        """Test Horse running_speed returns integer type."""
        mock_random.return_value = 35
        horse = hello_world.Horse("Thunder", 8)
        result = horse.running_speed()
        assert isinstance(result, int)
        assert result == 35

class TestInheritance:
    """Test inheritance relationships are correct."""
    
    def test_squirrel_is_animal(self):
        """Test that Squirrel inherits from Animal."""
        squirrel = hello_world.Squirrel("Test", 1)
        assert isinstance(squirrel, hello_world.Animal)
    
    def test_dog_is_animal(self):
        """Test that Dog inherits from Animal."""
        dog = hello_world.Dog("Test", 1)
        assert isinstance(dog, hello_world.Animal)
    
    def test_cat_is_animal(self):
        """Test that Cat inherits from Animal."""
        cat = hello_world.Cat("Test", 1)
        assert isinstance(cat, hello_world.Animal)
    
    def test_bird_is_animal(self):
        """Test that Bird inherits from Animal."""
        bird = hello_world.Bird("Test", 1)
        assert isinstance(bird, hello_world.Animal)
    
    def test_fish_is_animal(self):
        """Test that Fish inherits from Animal."""
        fish = hello_world.Fish("Test", 1)
        assert isinstance(fish, hello_world.Animal)
    
    def test_horse_is_animal(self):
        """Test that Horse inherits from Animal."""
        horse = hello_world.Horse("Test", 1)
        assert isinstance(horse, hello_world.Animal)

class TestMethodAvailability:
    """Test that all classes have their expected methods and they are callable."""
    
    def test_animal_methods_exist_and_callable(self):
        """Test Animal has all expected methods and they are callable."""
        animal = hello_world.Animal("Test", 1)
        assert hasattr(animal, 'make_sound')
        assert hasattr(animal, 'move')
        assert hasattr(animal, 'eat')
        assert callable(animal.make_sound)
        assert callable(animal.move)
        assert callable(animal.eat)
    
    def test_squirrel_methods_exist_and_callable(self):
        """Test Squirrel has all expected methods and they are callable."""
        squirrel = hello_world.Squirrel("Test", 1)
        assert hasattr(squirrel, 'make_sound')
        assert hasattr(squirrel, 'move')
        assert hasattr(squirrel, 'gather_nuts')
        assert callable(squirrel.make_sound)
        assert callable(squirrel.move)
        assert callable(squirrel.gather_nuts)
    
    def test_dog_methods_exist_and_callable(self):
        """Test Dog has all expected methods and they are callable."""
        dog = hello_world.Dog("Test", 1)
        assert hasattr(dog, 'make_sound')
        assert hasattr(dog, 'move')
        assert hasattr(dog, 'bark_volume')
        assert callable(dog.make_sound)
        assert callable(dog.move)
        assert callable(dog.bark_volume)
    
    def test_cat_methods_exist_and_callable(self):
        """Test Cat has all expected methods and they are callable."""
        cat = hello_world.Cat("Test", 1)
        assert hasattr(cat, 'make_sound')
        assert hasattr(cat, 'move')
        assert hasattr(cat, 'eat')
        assert callable(cat.make_sound)
        assert callable(cat.move)
        assert callable(cat.eat)
    
    def test_bird_methods_exist_and_callable(self):
        """Test Bird has all expected methods and they are callable."""
        bird = hello_world.Bird("Test", 1)
        assert hasattr(bird, 'make_sound')
        assert hasattr(bird, 'move')
        assert hasattr(bird, 'fly_height')
        assert callable(bird.make_sound)
        assert callable(bird.move)
        assert callable(bird.fly_height)
    
    def test_fish_methods_exist_and_callable(self):
        """Test Fish has all expected methods and they are callable."""
        fish = hello_world.Fish("Test", 1)
        assert hasattr(fish, 'make_sound')
        assert hasattr(fish, 'move')
        assert hasattr(fish, 'swim_depth')
        assert callable(fish.make_sound)
        assert callable(fish.move)
        assert callable(fish.swim_depth)
    
    def test_horse_methods_exist_and_callable(self):
        """Test Horse has all expected methods and they are callable."""
        horse = hello_world.Horse("Test", 1)
        assert hasattr(horse, 'make_sound')
        assert hasattr(horse, 'move')
        assert hasattr(horse, 'running_speed')
        assert callable(horse.make_sound)
        assert callable(horse.move)
        assert callable(horse.running_speed)

class TestClassDefinitions:
    """Test that all classes are properly defined and accessible."""
    
    def test_all_classes_exist(self):
        """Test that all expected classes are defined in the module."""
        assert hasattr(hello_world, 'Animal')
        assert hasattr(hello_world, 'Squirrel')
        assert hasattr(hello_world, 'Dog')
        assert hasattr(hello_world, 'Cat')
        assert hasattr(hello_world, 'Bird')
        assert hasattr(hello_world, 'Fish')
        assert hasattr(hello_world, 'Horse')
    
    def test_all_classes_are_classes(self):
        """Test that all defined objects are actually classes."""
        assert isinstance(hello_world.Animal, type)
        assert isinstance(hello_world.Squirrel, type)
        assert isinstance(hello_world.Dog, type)
        assert isinstance(hello_world.Cat, type)
        assert isinstance(hello_world.Bird, type)
        assert isinstance(hello_world.Fish, type)
        assert isinstance(hello_world.Horse, type)

class TestParameterHandling:
    """Test that methods handle parameters correctly."""
    
    def test_animal_init_requires_two_parameters(self):
        """Test Animal constructor requires name and age parameters."""
        # This should work
        animal = hello_world.Animal("Test", 5)
        assert animal.name == "Test"
        assert animal.age == 5
        
        # Test with different types
        animal2 = hello_world.Animal("", 0)
        assert animal2.name == ""
        assert animal2.age == 0
    
    def test_inherited_classes_use_animal_init(self):
        """Test that all subclasses properly use Animal's __init__."""
        classes_to_test = [
            hello_world.Squirrel,
            hello_world.Dog,
            hello_world.Cat,
            hello_world.Bird,
            hello_world.Fish,
            hello_world.Horse
        ]
        
        for cls in classes_to_test:
            instance = cls("TestName", 99)
            assert instance.name == "TestName"
            assert instance.age == 99

class TestMethodExecution:
    """Test that all methods execute without errors."""
    
    def test_all_make_sound_methods_execute(self, mock_print):
        """Test that all make_sound methods can be called without errors."""
        animals = [
            hello_world.Animal("Test", 1),
            hello_world.Squirrel("Test", 1),
            hello_world.Dog("Test", 1),
            hello_world.Cat("Test", 1),
            hello_world.Bird("Test", 1),
            hello_world.Fish("Test", 1),
            hello_world.Horse("Test", 1)
        ]
        
        for animal in animals:
            # Should not raise any exceptions
            animal.make_sound()
        
        # Verify print was called for each animal
        assert mock_print.call_count == len(animals)
    
    def test_all_move_methods_execute(self, mock_print):
        """Test that all move methods can be called without errors."""
        animals = [
            hello_world.Animal("Test", 1),
            hello_world.Squirrel("Test", 1),
            hello_world.Dog("Test", 1),
            hello_world.Cat("Test", 1),
            hello_world.Bird("Test", 1),
            hello_world.Fish("Test", 1),
            hello_world.Horse("Test", 1)
        ]
        
        for animal in animals:
            # Should not raise any exceptions
            animal.move()
        
        # Verify print was called for each animal
        assert mock_print.call_count == len(animals)
    
    def test_all_random_methods_execute(self, mock_random):
        """Test that all methods using random execute without errors."""
        methods_and_instances = [
            (hello_world.Squirrel("Test", 1), 'gather_nuts'),
            (hello_world.Dog("Test", 1), 'bark_volume'),
            (hello_world.Bird("Test", 1), 'fly_height'),
            (hello_world.Fish("Test", 1), 'swim_depth'),
            (hello_world.Horse("Test", 1), 'running_speed')
        ]
        
        for instance, method_name in methods_and_instances:
            method = getattr(instance, method_name)
            result = method()
            assert isinstance(result, int)
            assert result == 42  # Our mocked return value