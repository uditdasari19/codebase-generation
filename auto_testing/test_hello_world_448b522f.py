import pytest
import sys
import os
from unittest.mock import patch, MagicMock
from pathlib import Path
import importlib.util

# Handle import of target module
target_module = None
import_error = None

try:
    # Strategy 1: Direct import if in Python path
    import hello_world as target_module
except ImportError:
    try:
        # Strategy 2: Import using importlib with file path
        possible_paths = [
            "ast_hopping_impl/testing/test_data/hello_world.py",
            Path(__file__).parent / "ast_hopping_impl" / "testing" / "test_data" / "hello_world.py",
            "hello_world.py",
            Path.cwd() / "ast_hopping_impl" / "testing" / "test_data" / "hello_world.py",
            Path(__file__).parent.parent / "ast_hopping_impl" / "testing" / "test_data" / "hello_world.py",
        ]
        
        for path in possible_paths:
            try:
                path = Path(path)
                if path.exists():
                    spec = importlib.util.spec_from_file_location("hello_world", path)
                    if spec and spec.loader:
                        target_module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(target_module)
                        break
            except Exception:
                continue
        
        if target_module is None:
            raise ImportError("Could not find hello_world.py in any expected location")
            
    except Exception as e:
        import_error = e

if target_module is None:
    pytest.skip(f"Cannot import target module hello_world.py due to missing file or dependencies. "
                f"Error: {import_error}. "
                f"Expected locations: ast_hopping_impl/testing/test_data/hello_world.py, hello_world.py. "
                f"This test verifies Animal class hierarchy functionality including Animal, Squirrel, Dog, Cat, Bird, Fish, and Horse classes "
                f"with inheritance, method overrides, and random number generation in methods gather_nuts(), bark_volume(), fly_height(), swim_depth(), and running_speed(). "
                f"Fix: Ensure hello_world.py exists in one of the expected locations and all dependencies are installed.")

@pytest.fixture
def mock_print():
    """Mock print function to capture output"""
    with patch('builtins.print') as mock:
        yield mock

@pytest.fixture
def mock_random():
    """Mock random.randint for predictable testing"""
    with patch('random.randint') as mock:
        mock.return_value = 42  # Fixed return value for testing
        yield mock

class TestAnimal:
    def test_animal_init(self):
        """Test Animal class constructor"""
        animal = target_module.Animal("Test Animal", 5)
        assert animal.name == "Test Animal"
        assert animal.age == 5
        assert hasattr(animal, 'name')
        assert hasattr(animal, 'age')
    
    def test_animal_init_with_different_types(self):
        """Test Animal constructor with different parameter types"""
        animal1 = target_module.Animal("String Name", 10)
        animal2 = target_module.Animal("", 0)
        assert animal1.name == "String Name"
        assert animal1.age == 10
        assert animal2.name == ""
        assert animal2.age == 0
    
    def test_animal_make_sound(self, mock_print):
        """Test Animal make_sound method"""
        animal = target_module.Animal("Test Animal", 5)
        animal.make_sound()
        mock_print.assert_called_once_with("Test Animal makes a sound")
    
    def test_animal_move(self, mock_print):
        """Test Animal move method"""
        animal = target_module.Animal("Test Animal", 5)
        animal.move()
        mock_print.assert_called_once_with("Test Animal moves")
    
    def test_animal_eat(self):
        """Test Animal eat method (pass implementation)"""
        animal = target_module.Animal("Test Animal", 5)
        result = animal.eat()
        assert result is None

class TestSquirrel:
    def test_squirrel_init(self):
        """Test Squirrel class constructor (inherits from Animal)"""
        squirrel = target_module.Squirrel("Nutkin", 2)
        assert squirrel.name == "Nutkin"
        assert squirrel.age == 2
        assert isinstance(squirrel, target_module.Animal)
        assert isinstance(squirrel, target_module.Squirrel)
    
    def test_squirrel_make_sound(self, mock_print):
        """Test Squirrel make_sound method override"""
        squirrel = target_module.Squirrel("Nutkin", 2)
        squirrel.make_sound()
        mock_print.assert_called_once_with("Nutkin chitters")
    
    def test_squirrel_move(self, mock_print):
        """Test Squirrel move method override"""
        squirrel = target_module.Squirrel("Nutkin", 2)
        squirrel.move()
        mock_print.assert_called_once_with("Nutkin scurries")
    
    def test_squirrel_gather_nuts(self, mock_random):
        """Test Squirrel gather_nuts method"""
        squirrel = target_module.Squirrel("Nutkin", 2)
        result = squirrel.gather_nuts()
        assert result == 42
        assert isinstance(result, int)
        mock_random.assert_called_once_with(1, 20)
    
    def test_squirrel_eat_inherited(self):
        """Test Squirrel inherits eat method from Animal"""
        squirrel = target_module.Squirrel("Nutkin", 2)
        result = squirrel.eat()
        assert result is None

class TestDog:
    def test_dog_init(self):
        """Test Dog class constructor (inherits from Animal)"""
        dog = target_module.Dog("Buddy", 3)
        assert dog.name == "Buddy"
        assert dog.age == 3
        assert isinstance(dog, target_module.Animal)
        assert isinstance(dog, target_module.Dog)
    
    def test_dog_make_sound(self, mock_print):
        """Test Dog make_sound method override"""
        dog = target_module.Dog("Buddy", 3)
        dog.make_sound()
        mock_print.assert_called_once_with("Buddy makes a sound")
    
    def test_dog_move(self, mock_print):
        """Test Dog move method override"""
        dog = target_module.Dog("Buddy", 3)
        dog.move()
        mock_print.assert_called_once_with("Buddy moves")
    
    def test_dog_bark_volume(self, mock_random):
        """Test Dog bark_volume method"""
        dog = target_module.Dog("Buddy", 3)
        result = dog.bark_volume()
        assert result == 42
        assert isinstance(result, int)
        mock_random.assert_called_once_with(0, 100)
    
    def test_dog_eat_inherited(self):
        """Test Dog inherits eat method from Animal"""
        dog = target_module.Dog("Buddy", 3)
        result = dog.eat()
        assert result is None

class TestCat:
    def test_cat_init(self):
        """Test Cat class constructor (inherits from Animal)"""
        cat = target_module.Cat("Whiskers", 4)
        assert cat.name == "Whiskers"
        assert cat.age == 4
        assert isinstance(cat, target_module.Animal)
        assert isinstance(cat, target_module.Cat)
    
    def test_cat_make_sound(self, mock_print):
        """Test Cat make_sound method override"""
        cat = target_module.Cat("Whiskers", 4)
        cat.make_sound()
        mock_print.assert_called_once_with("Cat says meow")
    
    def test_cat_move(self, mock_print):
        """Test Cat move method override"""
        cat = target_module.Cat("Whiskers", 4)
        cat.move()
        mock_print.assert_called_once_with("Cat is moving")
    
    def test_cat_eat(self, mock_print):
        """Test Cat eat method override"""
        cat = target_module.Cat("Whiskers", 4)
        cat.eat()
        mock_print.assert_called_once_with("Cat is eating")

class TestBird:
    def test_bird_init(self):
        """Test Bird class constructor (inherits from Animal)"""
        bird = target_module.Bird("Tweety", 1)
        assert bird.name == "Tweety"
        assert bird.age == 1
        assert isinstance(bird, target_module.Animal)
        assert isinstance(bird, target_module.Bird)
    
    def test_bird_make_sound(self, mock_print):
        """Test Bird make_sound method override"""
        bird = target_module.Bird("Tweety", 1)
        bird.make_sound()
        mock_print.assert_called_once_with("Tweety chirps")
    
    def test_bird_move(self, mock_print):
        """Test Bird move method override"""
        bird = target_module.Bird("Tweety", 1)
        bird.move()
        mock_print.assert_called_once_with("Tweety flies")
    
    def test_bird_fly_height(self, mock_random):
        """Test Bird fly_height method"""
        bird = target_module.Bird("Tweety", 1)
        result = bird.fly_height()
        assert result == 42
        assert isinstance(result, int)
        mock_random.assert_called_once_with(10, 1000)
    
    def test_bird_eat_inherited(self):
        """Test Bird inherits eat method from Animal"""
        bird = target_module.Bird("Tweety", 1)
        result = bird.eat()
        assert result is None

class TestFish:
    def test_fish_init(self):
        """Test Fish class constructor (inherits from Animal)"""
        fish = target_module.Fish("Nemo", 1)
        assert fish.name == "Nemo"
        assert fish.age == 1
        assert isinstance(fish, target_module.Animal)
        assert isinstance(fish, target_module.Fish)
    
    def test_fish_make_sound(self, mock_print):
        """Test Fish make_sound method override"""
        fish = target_module.Fish("Nemo", 1)
        fish.make_sound()
        mock_print.assert_called_once_with("Nemo blubs")
    
    def test_fish_move(self, mock_print):
        """Test Fish move method override"""
        fish = target_module.Fish("Nemo", 1)
        fish.move()
        mock_print.assert_called_once_with("Nemo swims")
    
    def test_fish_swim_depth(self, mock_random):
        """Test Fish swim_depth method"""
        fish = target_module.Fish("Nemo", 1)
        result = fish.swim_depth()
        assert result == 42
        assert isinstance(result, int)
        mock_random.assert_called_once_with(0, 100)
    
    def test_fish_eat_inherited(self):
        """Test Fish inherits eat method from Animal"""
        fish = target_module.Fish("Nemo", 1)
        result = fish.eat()
        assert result is None

class TestHorse:
    def test_horse_init(self):
        """Test Horse class constructor (inherits from Animal)"""
        horse = target_module.Horse("Spirit", 8)
        assert horse.name == "Spirit"
        assert horse.age == 8
        assert isinstance(horse, target_module.Animal)
        assert isinstance(horse, target_module.Horse)
    
    def test_horse_make_sound(self, mock_print):
        """Test Horse make_sound method override"""
        horse = target_module.Horse("Spirit", 8)
        horse.make_sound()
        mock_print.assert_called_once_with("Spirit neighs")
    
    def test_horse_move(self, mock_print):
        """Test Horse move method override"""
        horse = target_module.Horse("Spirit", 8)
        horse.move()
        mock_print.assert_called_once_with("Spirit gallops")
    
    def test_horse_running_speed(self, mock_random):
        """Test Horse running_speed method"""
        horse = target_module.Horse("Spirit", 8)
        result = horse.running_speed()
        assert result == 42
        assert isinstance(result, int)
        mock_random.assert_called_once_with(100, 150)
    
    def test_horse_eat_inherited(self):
        """Test Horse inherits eat method from Animal"""
        horse = target_module.Horse("Spirit", 8)
        result = horse.eat()
        assert result is None

class TestInheritance:
    def test_all_animals_inherit_from_animal(self):
        """Test that all animal classes inherit from Animal"""
        squirrel = target_module.Squirrel("Test", 1)
        dog = target_module.Dog("Test", 1)
        cat = target_module.Cat("Test", 1)
        bird = target_module.Bird("Test", 1)
        fish = target_module.Fish("Test", 1)
        horse = target_module.Horse("Test", 1)
        
        assert isinstance(squirrel, target_module.Animal)
        assert isinstance(dog, target_module.Animal)
        assert isinstance(cat, target_module.Animal)
        assert isinstance(bird, target_module.Animal)
        assert isinstance(fish, target_module.Animal)
        assert isinstance(horse, target_module.Animal)
    
    def test_method_resolution_order(self):
        """Test method resolution order for inheritance"""
        squirrel = target_module.Squirrel("Test", 1)
        dog = target_module.Dog("Test", 1)
        cat = target_module.Cat("Test", 1)
        
        # Verify each class has the correct MRO
        assert target_module.Squirrel in squirrel.__class__.__mro__
        assert target_module.Animal in squirrel.__class__.__mro__
        assert target_module.Dog in dog.__class__.__mro__
        assert target_module.Animal in dog.__class__.__mro__
        assert target_module.Cat in cat.__class__.__mro__
        assert target_module.Animal in cat.__class__.__mro__
    
    def test_class_hierarchy_structure(self):
        """Test that class hierarchy is properly structured"""
        # Test that Animal is the base class
        assert issubclass(target_module.Squirrel, target_module.Animal)
        assert issubclass(target_module.Dog, target_module.Animal)
        assert issubclass(target_module.Cat, target_module.Animal)
        assert issubclass(target_module.Bird, target_module.Animal)
        assert issubclass(target_module.Fish, target_module.Animal)
        assert issubclass(target_module.Horse, target_module.Animal)

class TestComprehensiveFunctionality:
    def test_all_classes_can_be_instantiated(self):
        """Test that all classes can be instantiated with valid parameters"""
        animal = target_module.Animal("Generic", 5)
        squirrel = target_module.Squirrel("Nutkin", 2)
        dog = target_module.Dog("Buddy", 3)
        cat = target_module.Cat("Whiskers", 4)
        bird = target_module.Bird("Tweety", 1)
        fish = target_module.Fish("Nemo", 1)
        horse = target_module.Horse("Spirit", 8)
        
        # Verify all instances are created successfully
        assert animal.name == "Generic"
        assert squirrel.name == "Nutkin"
        assert dog.name == "Buddy"
        assert cat.name == "Whiskers"
        assert bird.name == "Tweety"
        assert fish.name == "Nemo"
        assert horse.name == "Spirit"
    
    def test_all_random_methods_callable(self, mock_random):
        """Test that all methods using random are callable"""
        squirrel = target_module.Squirrel("Test", 1)
        dog = target_module.Dog("Test", 1)
        bird = target_module.Bird("Test", 1)
        fish = target_module.Fish("Test", 1)
        horse = target_module.Horse("Test", 1)
        
        # Call all random methods
        squirrel_nuts = squirrel.gather_nuts()
        dog_volume = dog.bark_volume()
        bird_height = bird.fly_height()
        fish_depth = fish.swim_depth()
        horse_speed = horse.running_speed()
        
        # Verify they all return the mocked value
        assert squirrel_nuts == 42
        assert dog_volume == 42
        assert bird_height == 42
        assert fish_depth == 42
        assert horse_speed == 42
        
        # Verify random.randint was called with correct parameters
        expected_calls = [
            ((1, 20),),
            ((0, 100),),
            ((10, 1000),),
            ((0, 100),),
            ((100, 150),)
        ]
        actual_calls = [call.args for call in mock_random.call_args_list]
        assert actual_calls == expected_calls
    
    def test_all_print_methods_callable(self, mock_print):
        """Test that all methods that print are callable"""
        animals = [
            target_module.Animal("Animal", 1),
            target_module.Squirrel("Squirrel", 1),
            target_module.Dog("Dog", 1),
            target_module.Cat("Cat", 1),
            target_module.Bird("Bird", 1),
            target_module.Fish("Fish", 1),
            target_module.Horse("Horse", 1)
        ]
        
        # Test make_sound for all animals
        for animal in animals:
            animal.make_sound()
        
        # Test move for all animals
        for animal in animals:
            animal.move()
        
        # Test cat's eat method specifically
        animals[3].eat()  # Cat
        
        # Verify print was called the expected number of times
        # 7 animals * 2 methods + 1 cat eat = 15 calls
        assert mock_print.call_count == 15
    
    def test_class_attributes_exist(self):
        """Test that all classes have required attributes"""
        animal = target_module.Animal("Test", 1)
        
        # Test that all classes have the expected methods
        for cls in [target_module.Animal, target_module.Squirrel, target_module.Dog, 
                   target_module.Cat, target_module.Bird, target_module.Fish, target_module.Horse]:
            assert hasattr(cls, '__init__')
            assert hasattr(cls, 'make_sound')
            assert hasattr(cls, 'move')
            assert hasattr(cls, 'eat')
        
        # Test that specific classes have their unique methods
        assert hasattr(target_module.Squirrel, 'gather_nuts')
        assert hasattr(target_module.Dog, 'bark_volume')
        assert hasattr(target_module.Bird, 'fly_height')
        assert hasattr(target_module.Fish, 'swim_depth')
        assert hasattr(target_module.Horse, 'running_speed')

class TestEdgeCases:
    def test_empty_string_names(self, mock_print):
        """Test animals with empty string names"""
        animal = target_module.Animal("", 5)
        squirrel = target_module.Squirrel("", 2)
        
        animal.make_sound()
        squirrel.make_sound()
        
        # Verify the methods work with empty strings
        assert mock_print.call_count == 2
    
    def test_zero_age(self):
        """Test animals with zero age"""
        animal = target_module.Animal("Test", 0)
        assert animal.age == 0
        assert animal.name == "Test"
    
    def test_multiple_random_calls(self, mock_random):
        """Test multiple calls to random methods"""
        squirrel = target_module.Squirrel("Test", 1)
        
        # Call the same method multiple times
        result1 = squirrel.gather_nuts()
        result2 = squirrel.gather_nuts()
        
        assert result1 == 42
        assert result2 == 42
        assert mock_random.call_count == 2
    
    def test_method_inheritance_behavior(self):
        """Test that method inheritance works correctly"""
        # Dog and Animal should have identical make_sound and move behavior
        dog = target_module.Dog("TestDog", 1)
        animal = target_module.Animal("TestAnimal", 1)
        
        # Both should have the same method signatures
        assert callable(dog.make_sound)
        assert callable(dog.move)
        assert callable(dog.eat)
        assert callable(animal.make_sound)
        assert callable(animal.move)
        assert callable(animal.eat)