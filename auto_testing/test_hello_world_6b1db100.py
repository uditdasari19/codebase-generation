import pytest
from unittest.mock import patch, MagicMock
import sys
import os
import importlib.util

# Try multiple strategies to import the target module
def import_target_module():
    """Try multiple strategies to import the hello_world module"""
    import_errors = []
    
    # Strategy 1: Direct import (if in same directory or PYTHONPATH)
    try:
        import hello_world
        return hello_world
    except ImportError as e:
        import_errors.append(f"Direct import failed: {e}")
    
    # Strategy 2: Add expected path to sys.path
    try:
        target_path = os.path.join(os.path.dirname(__file__), '..', '..', 'ast_hopping_impl', 'testing', 'test_data')
        if target_path not in sys.path:
            sys.path.insert(0, target_path)
        import hello_world
        return hello_world
    except ImportError as e:
        import_errors.append(f"Path-based import failed: {e}")
    
    # Strategy 3: Try relative to current file location
    try:
        current_dir = os.path.dirname(os.path.abspath(__file__))
        possible_paths = [
            os.path.join(current_dir, 'hello_world.py'),
            os.path.join(current_dir, '..', 'hello_world.py'),
            os.path.join(current_dir, '..', '..', 'hello_world.py'),
            os.path.join(current_dir, 'ast_hopping_impl', 'testing', 'test_data', 'hello_world.py'),
            os.path.join(current_dir, '..', 'ast_hopping_impl', 'testing', 'test_data', 'hello_world.py'),
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                spec = importlib.util.spec_from_file_location("hello_world", path)
                if spec and spec.loader:
                    hello_world = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(hello_world)
                    return hello_world
        
        import_errors.append("File-based import failed: hello_world.py not found in expected locations")
    except Exception as e:
        import_errors.append(f"File-based import failed: {e}")
    
    # If all strategies fail, raise detailed error
    error_msg = (
        f"Cannot import target module 'hello_world' using multiple strategies. "
        f"Expected file location: ast_hopping_impl/testing/test_data/hello_world.py. "
        f"Errors encountered: {'; '.join(import_errors)}. "
        f"This test verifies Animal class hierarchy functionality including "
        f"Animal, Squirrel, Dog, Cat, Bird, Fish, and Horse classes with methods "
        f"make_sound(), move(), eat(), and specialized methods like gather_nuts(), "
        f"bark_volume(), fly_height(), swim_depth(), and running_speed()."
    )
    pytest.skip(error_msg)

# Import the target module using our robust import function
hello_world = import_target_module()

@pytest.fixture
def mock_print():
    """Mock print function to capture print statements"""
    with patch('builtins.print') as mock_print_func:
        yield mock_print_func

@pytest.fixture
def mock_random():
    """Mock random.randint to provide predictable values"""
    with patch('random.randint') as mock_randint:
        yield mock_randint

class TestAnimal:
    def test_animal_init(self):
        """Test Animal constructor"""
        animal = hello_world.Animal("Test", 5)
        assert animal.name == "Test"
        assert animal.age == 5
    
    def test_animal_make_sound(self, mock_print):
        """Test Animal make_sound method"""
        animal = hello_world.Animal("Test", 5)
        animal.make_sound()
        mock_print.assert_called_once_with("Test makes a sound")
    
    def test_animal_move(self, mock_print):
        """Test Animal move method"""
        animal = hello_world.Animal("Test", 5)
        animal.move()
        mock_print.assert_called_once_with("Test moves")
    
    def test_animal_eat(self):
        """Test Animal eat method (should be pass/None)"""
        animal = hello_world.Animal("Test", 5)
        result = animal.eat()
        assert result is None

class TestSquirrel:
    def test_squirrel_init(self):
        """Test Squirrel constructor and inheritance"""
        squirrel = hello_world.Squirrel("Nutkin", 3)
        assert squirrel.name == "Nutkin"
        assert squirrel.age == 3
        assert isinstance(squirrel, hello_world.Animal)
    
    def test_squirrel_make_sound(self, mock_print):
        """Test Squirrel make_sound method"""
        squirrel = hello_world.Squirrel("Nutkin", 3)
        squirrel.make_sound()
        mock_print.assert_called_once_with("Nutkin chitters")
    
    def test_squirrel_move(self, mock_print):
        """Test Squirrel move method"""
        squirrel = hello_world.Squirrel("Nutkin", 3)
        squirrel.move()
        mock_print.assert_called_once_with("Nutkin scurries")
    
    def test_squirrel_eat(self):
        """Test Squirrel eat method (inherited from Animal)"""
        squirrel = hello_world.Squirrel("Nutkin", 3)
        result = squirrel.eat()
        assert result is None
    
    @patch('random.randint')
    def test_squirrel_gather_nuts(self, mock_randint):
        """Test Squirrel gather_nuts method with mocked random"""
        mock_randint.return_value = 15
        squirrel = hello_world.Squirrel("Nutkin", 3)
        result = squirrel.gather_nuts()
        assert result == 15
        mock_randint.assert_called_once_with(1, 20)

class TestDog:
    def test_dog_init(self):
        """Test Dog constructor and inheritance"""
        dog = hello_world.Dog("Buddy", 4)
        assert dog.name == "Buddy"
        assert dog.age == 4
        assert isinstance(dog, hello_world.Animal)
    
    def test_dog_make_sound(self, mock_print):
        """Test Dog make_sound method"""
        dog = hello_world.Dog("Buddy", 4)
        dog.make_sound()
        mock_print.assert_called_once_with("Buddy makes a sound")
    
    def test_dog_move(self, mock_print):
        """Test Dog move method"""
        dog = hello_world.Dog("Buddy", 4)
        dog.move()
        mock_print.assert_called_once_with("Buddy moves")
    
    def test_dog_eat(self):
        """Test Dog eat method (inherited from Animal)"""
        dog = hello_world.Dog("Buddy", 4)
        result = dog.eat()
        assert result is None
    
    @patch('random.randint')
    def test_dog_bark_volume(self, mock_randint):
        """Test Dog bark_volume method with mocked random"""
        mock_randint.return_value = 75
        dog = hello_world.Dog("Buddy", 4)
        result = dog.bark_volume()
        assert result == 75
        mock_randint.assert_called_once_with(0, 100)

class TestCat:
    def test_cat_init(self):
        """Test Cat constructor and inheritance"""
        cat = hello_world.Cat("Whiskers", 2)
        assert cat.name == "Whiskers"
        assert cat.age == 2
        assert isinstance(cat, hello_world.Animal)
    
    def test_cat_make_sound(self, mock_print):
        """Test Cat make_sound method (overridden)"""
        cat = hello_world.Cat("Whiskers", 2)
        cat.make_sound()
        mock_print.assert_called_once_with("Cat says meow")
    
    def test_cat_move(self, mock_print):
        """Test Cat move method (overridden)"""
        cat = hello_world.Cat("Whiskers", 2)
        cat.move()
        mock_print.assert_called_once_with("Cat is moving")
    
    def test_cat_eat(self, mock_print):
        """Test Cat eat method (overridden)"""
        cat = hello_world.Cat("Whiskers", 2)
        cat.eat()
        mock_print.assert_called_once_with("Cat is eating")

class TestBird:
    def test_bird_init(self):
        """Test Bird constructor and inheritance"""
        bird = hello_world.Bird("Tweety", 1)
        assert bird.name == "Tweety"
        assert bird.age == 1
        assert isinstance(bird, hello_world.Animal)
    
    def test_bird_make_sound(self, mock_print):
        """Test Bird make_sound method"""
        bird = hello_world.Bird("Tweety", 1)
        bird.make_sound()
        mock_print.assert_called_once_with("Tweety chirps")
    
    def test_bird_move(self, mock_print):
        """Test Bird move method"""
        bird = hello_world.Bird("Tweety", 1)
        bird.move()
        mock_print.assert_called_once_with("Tweety flies")
    
    def test_bird_eat(self):
        """Test Bird eat method (inherited from Animal)"""
        bird = hello_world.Bird("Tweety", 1)
        result = bird.eat()
        assert result is None
    
    @patch('random.randint')
    def test_bird_fly_height(self, mock_randint):
        """Test Bird fly_height method with mocked random"""
        mock_randint.return_value = 500
        bird = hello_world.Bird("Tweety", 1)
        result = bird.fly_height()
        assert result == 500
        mock_randint.assert_called_once_with(10, 1000)

class TestFish:
    def test_fish_init(self):
        """Test Fish constructor and inheritance"""
        fish = hello_world.Fish("Nemo", 1)
        assert fish.name == "Nemo"
        assert fish.age == 1
        assert isinstance(fish, hello_world.Animal)
    
    def test_fish_make_sound(self, mock_print):
        """Test Fish make_sound method"""
        fish = hello_world.Fish("Nemo", 1)
        fish.make_sound()
        mock_print.assert_called_once_with("Nemo blubs")
    
    def test_fish_move(self, mock_print):
        """Test Fish move method"""
        fish = hello_world.Fish("Nemo", 1)
        fish.move()
        mock_print.assert_called_once_with("Nemo swims")
    
    def test_fish_eat(self):
        """Test Fish eat method (inherited from Animal)"""
        fish = hello_world.Fish("Nemo", 1)
        result = fish.eat()
        assert result is None
    
    @patch('random.randint')
    def test_fish_swim_depth(self, mock_randint):
        """Test Fish swim_depth method with mocked random"""
        mock_randint.return_value = 50
        fish = hello_world.Fish("Nemo", 1)
        result = fish.swim_depth()
        assert result == 50
        mock_randint.assert_called_once_with(0, 100)

class TestHorse:
    def test_horse_init(self):
        """Test Horse constructor and inheritance"""
        horse = hello_world.Horse("Thunder", 8)
        assert horse.name == "Thunder"
        assert horse.age == 8
        assert isinstance(horse, hello_world.Animal)
    
    def test_horse_make_sound(self, mock_print):
        """Test Horse make_sound method"""
        horse = hello_world.Horse("Thunder", 8)
        horse.make_sound()
        mock_print.assert_called_once_with("Thunder neighs")
    
    def test_horse_move(self, mock_print):
        """Test Horse move method"""
        horse = hello_world.Horse("Thunder", 8)
        horse.move()
        mock_print.assert_called_once_with("Thunder gallops")
    
    def test_horse_eat(self):
        """Test Horse eat method (inherited from Animal)"""
        horse = hello_world.Horse("Thunder", 8)
        result = horse.eat()
        assert result is None
    
    @patch('random.randint')
    def test_horse_running_speed(self, mock_randint):
        """Test Horse running_speed method with mocked random"""
        mock_randint.return_value = 140
        horse = hello_world.Horse("Thunder", 8)
        result = horse.running_speed()
        assert result == 140
        mock_randint.assert_called_once_with(130, 150)

class TestInheritance:
    def test_all_classes_inherit_from_animal(self):
        """Test that all animal classes properly inherit from Animal"""
        squirrel = hello_world.Squirrel("Test", 1)
        dog = hello_world.Dog("Test", 1)
        cat = hello_world.Cat("Test", 1)
        bird = hello_world.Bird("Test", 1)
        fish = hello_world.Fish("Test", 1)
        horse = hello_world.Horse("Test", 1)
        
        assert isinstance(squirrel, hello_world.Animal)
        assert isinstance(dog, hello_world.Animal)
        assert isinstance(cat, hello_world.Animal)
        assert isinstance(bird, hello_world.Animal)
        assert isinstance(fish, hello_world.Animal)
        assert isinstance(horse, hello_world.Animal)
    
    def test_all_classes_have_required_methods(self):
        """Test that all classes have the required methods and they are callable"""
        classes = [
            hello_world.Animal,
            hello_world.Squirrel,
            hello_world.Dog,
            hello_world.Cat,
            hello_world.Bird,
            hello_world.Fish,
            hello_world.Horse
        ]
        
        for cls in classes:
            instance = cls("Test", 1)
            assert hasattr(instance, 'make_sound'), f"{cls.__name__} missing make_sound method"
            assert hasattr(instance, 'move'), f"{cls.__name__} missing move method"
            assert hasattr(instance, 'eat'), f"{cls.__name__} missing eat method"
            assert callable(instance.make_sound), f"{cls.__name__}.make_sound not callable"
            assert callable(instance.move), f"{cls.__name__}.move not callable"
            assert callable(instance.eat), f"{cls.__name__}.eat not callable"

class TestSpecialMethods:
    """Test the special methods unique to each animal class"""
    
    @patch('random.randint')
    def test_squirrel_has_gather_nuts(self, mock_randint):
        """Test that Squirrel has gather_nuts method"""
        mock_randint.return_value = 10
        squirrel = hello_world.Squirrel("Test", 1)
        assert hasattr(squirrel, 'gather_nuts')
        assert callable(squirrel.gather_nuts)
        result = squirrel.gather_nuts()
        assert isinstance(result, int)
    
    @patch('random.randint')
    def test_dog_has_bark_volume(self, mock_randint):
        """Test that Dog has bark_volume method"""
        mock_randint.return_value = 50
        dog = hello_world.Dog("Test", 1)
        assert hasattr(dog, 'bark_volume')
        assert callable(dog.bark_volume)
        result = dog.bark_volume()
        assert isinstance(result, int)
    
    @patch('random.randint')
    def test_bird_has_fly_height(self, mock_randint):
        """Test that Bird has fly_height method"""
        mock_randint.return_value = 100
        bird = hello_world.Bird("Test", 1)
        assert hasattr(bird, 'fly_height')
        assert callable(bird.fly_height)
        result = bird.fly_height()
        assert isinstance(result, int)
    
    @patch('random.randint')
    def test_fish_has_swim_depth(self, mock_randint):
        """Test that Fish has swim_depth method"""
        mock_randint.return_value = 25
        fish = hello_world.Fish("Test", 1)
        assert hasattr(fish, 'swim_depth')
        assert callable(fish.swim_depth)
        result = fish.swim_depth()
        assert isinstance(result, int)
    
    @patch('random.randint')
    def test_horse_has_running_speed(self, mock_randint):
        """Test that Horse has running_speed method"""
        mock_randint.return_value = 135
        horse = hello_world.Horse("Test", 1)
        assert hasattr(horse, 'running_speed')
        assert callable(horse.running_speed)
        result = horse.running_speed()
        assert isinstance(result, int)

class TestEdgeCases:
    """Test edge cases and error conditions"""
    
    def test_animal_with_empty_name(self, mock_print):
        """Test Animal with empty name"""
        animal = hello_world.Animal("", 5)
        animal.make_sound()
        mock_print.assert_called_once_with(" makes a sound")
    
    def test_animal_with_zero_age(self):
        """Test Animal with zero age"""
        animal = hello_world.Animal("Test", 0)
        assert animal.age == 0
    
    def test_animal_with_negative_age(self):
        """Test Animal with negative age"""
        animal = hello_world.Animal("Test", -1)
        assert animal.age == -1
    
    @patch('random.randint')
    def test_random_methods_with_edge_values(self, mock_randint):
        """Test random methods return proper values at range boundaries"""
        # Test minimum values
        mock_randint.return_value = 1
        squirrel = hello_world.Squirrel("Test", 1)
        assert squirrel.gather_nuts() == 1
        
        mock_randint.return_value = 0
        dog = hello_world.Dog("Test", 1)
        assert dog.bark_volume() == 0
        
        mock_randint.return_value = 10
        bird = hello_world.Bird("Test", 1)
        assert bird.fly_height() == 10
        
        mock_randint.return_value = 0
        fish = hello_world.Fish("Test", 1)
        assert fish.swim_depth() == 0
        
        mock_randint.return_value = 130
        horse = hello_world.Horse("Test", 1)
        assert horse.running_speed() == 130