import pytest
import sys
import importlib.util
from unittest.mock import patch, MagicMock
from pathlib import Path

# Handle import of target module
try:
    # Try direct import first
    import hello_world
except ImportError:
    # If direct import fails, try to find the module
    target_path = Path("/mnt/c/codebase-generation/ast_hopping_impl/testing/test_data/hello_world.py")
    if target_path.exists():
        spec = importlib.util.spec_from_file_location("hello_world", target_path)
        hello_world = importlib.util.module_from_spec(spec)
        sys.modules["hello_world"] = hello_world
        spec.loader.exec_module(hello_world)
    else:
        pytest.skip(f"Cannot import target module hello_world. Searched paths: direct import, {target_path}. This test verifies animal class functionality including inheritance, method overriding, and random number generation in animal behavior methods.")

@pytest.fixture
def animal_instance():
    """Create an Animal instance for testing."""
    return hello_world.Animal("Buddy", 5)

@pytest.fixture
def dog_instance():
    """Create a Dog instance for testing."""
    return hello_world.Dog("Rex", 3)

@pytest.fixture
def cat_instance():
    """Create a Cat instance for testing."""
    return hello_world.Cat("Whiskers", 2)

@pytest.fixture
def bird_instance():
    """Create a Bird instance for testing."""
    return hello_world.Bird("Tweety", 1)

@pytest.fixture
def fish_instance():
    """Create a Fish instance for testing."""
    return hello_world.Fish("Nemo", 1)

@pytest.fixture
def horse_instance():
    """Create a Horse instance for testing."""
    return hello_world.Horse("Spirit", 4)

@pytest.fixture
def snake_instance():
    """Create a Snake instance for testing."""
    return hello_world.Snake("Slither", 6)

@pytest.fixture
def elephant_instance():
    """Create an Elephant instance for testing."""
    return hello_world.Elephant("Dumbo", 10)

class TestAnimal:
    """Test the base Animal class."""
    
    def test_animal_init(self):
        """Test Animal class initialization."""
        animal = hello_world.Animal("Test", 5)
        assert animal.name == "Test"
        assert animal.age == 5
    
    def test_animal_make_sound(self, animal_instance, capsys):
        """Test Animal make_sound method."""
        animal_instance.make_sound()
        captured = capsys.readouterr()
        assert "Buddy makes a sound" in captured.out
    
    def test_animal_move(self, animal_instance, capsys):
        """Test Animal move method."""
        animal_instance.move()
        captured = capsys.readouterr()
        assert "Buddy moves" in captured.out
    
    def test_animal_eat(self, animal_instance):
        """Test Animal eat method (should pass silently)."""
        result = animal_instance.eat()
        assert result is None

class TestDog:
    """Test the Dog class."""
    
    def test_dog_init(self):
        """Test Dog class initialization."""
        dog = hello_world.Dog("Rex", 3)
        assert dog.name == "Rex"
        assert dog.age == 3
    
    def test_dog_make_sound(self, dog_instance, capsys):
        """Test Dog make_sound method."""
        dog_instance.make_sound()
        captured = capsys.readouterr()
        assert "Rex makes a sound" in captured.out
    
    def test_dog_move(self, dog_instance, capsys):
        """Test Dog move method."""
        dog_instance.move()
        captured = capsys.readouterr()
        assert "Rex moves" in captured.out
    
    @patch('random.randint')
    def test_dog_bark_volume(self, mock_randint, dog_instance):
        """Test Dog bark_volume method."""
        mock_randint.return_value = 75
        volume = dog_instance.bark_volume()
        assert volume == 75
        mock_randint.assert_called_once_with(0, 100)

class TestCat:
    """Test the Cat class."""
    
    def test_cat_init(self):
        """Test Cat class initialization."""
        cat = hello_world.Cat("Whiskers", 2)
        assert cat.name == "Whiskers"
        assert cat.age == 2
    
    def test_cat_make_sound(self, cat_instance, capsys):
        """Test Cat make_sound method."""
        cat_instance.make_sound()
        captured = capsys.readouterr()
        assert "Cat says meow" in captured.out
    
    def test_cat_move(self, cat_instance, capsys):
        """Test Cat move method."""
        cat_instance.move()
        captured = capsys.readouterr()
        assert "Cat is moving" in captured.out
    
    def test_cat_eat(self, cat_instance, capsys):
        """Test Cat eat method."""
        cat_instance.eat()
        captured = capsys.readouterr()
        assert "Cat is eating" in captured.out

class TestBird:
    """Test the Bird class."""
    
    def test_bird_init(self):
        """Test Bird class initialization."""
        bird = hello_world.Bird("Tweety", 1)
        assert bird.name == "Tweety"
        assert bird.age == 1
    
    def test_bird_make_sound(self, bird_instance, capsys):
        """Test Bird make_sound method."""
        bird_instance.make_sound()
        captured = capsys.readouterr()
        assert "Tweety chirps" in captured.out
    
    def test_bird_move(self, bird_instance, capsys):
        """Test Bird move method."""
        bird_instance.move()
        captured = capsys.readouterr()
        assert "Tweety flies" in captured.out
    
    @patch('random.randint')
    def test_bird_fly_height(self, mock_randint, bird_instance):
        """Test Bird fly_height method."""
        mock_randint.return_value = 500
        height = bird_instance.fly_height()
        assert height == 500
        mock_randint.assert_called_once_with(10, 1000)

class TestFish:
    """Test the Fish class."""
    
    def test_fish_init(self):
        """Test Fish class initialization."""
        fish = hello_world.Fish("Nemo", 1)
        assert fish.name == "Nemo"
        assert fish.age == 1
    
    def test_fish_make_sound(self, fish_instance, capsys):
        """Test Fish make_sound method."""
        fish_instance.make_sound()
        captured = capsys.readouterr()
        assert "Nemo blubs" in captured.out
    
    def test_fish_move(self, fish_instance, capsys):
        """Test Fish move method."""
        fish_instance.move()
        captured = capsys.readouterr()
        assert "Nemo swims" in captured.out
    
    @patch('random.randint')
    def test_fish_swim_depth(self, mock_randint, fish_instance):
        """Test Fish swim_depth method."""
        mock_randint.return_value = 25
        depth = fish_instance.swim_depth()
        assert depth == 25
        mock_randint.assert_called_once_with(0, 100)

class TestHorse:
    """Test the Horse class."""
    
    def test_horse_init(self):
        """Test Horse class initialization."""
        horse = hello_world.Horse("Spirit", 4)
        assert horse.name == "Spirit"
        assert horse.age == 4
    
    def test_horse_make_sound(self, horse_instance, capsys):
        """Test Horse make_sound method."""
        horse_instance.make_sound()
        captured = capsys.readouterr()
        assert "Spirit neighs" in captured.out
    
    def test_horse_move(self, horse_instance, capsys):
        """Test Horse move method."""
        horse_instance.move()
        captured = capsys.readouterr()
        assert "Spirit gallops" in captured.out
    
    @patch('random.randint')
    def test_horse_running_speed(self, mock_randint, horse_instance):
        """Test Horse running_speed method."""
        mock_randint.return_value = 35
        speed = horse_instance.running_speed()
        assert speed == 35
        mock_randint.assert_called_once_with(20, 40)

class TestSnake:
    """Test the Snake class."""
    
    def test_snake_init_args_kwargs(self):
        """Test Snake class initialization with args and kwargs."""
        snake = hello_world.Snake("Slither", 6)
        assert snake.name == "Slither"
        assert snake.age == 6
    
    def test_snake_init_kwargs_only(self):
        """Test Snake class initialization with kwargs only."""
        snake = hello_world.Snake(name="Python", age=8)
        assert snake.name == "Python"
        assert snake.age == 8
    
    def test_snake_make_sound(self, snake_instance, capsys):
        """Test Snake make_sound method."""
        snake_instance.make_sound()
        captured = capsys.readouterr()
        assert "Slither hisses" in captured.out
    
    def test_snake_move(self, snake_instance, capsys):
        """Test Snake move method."""
        snake_instance.move()
        captured = capsys.readouterr()
        assert "Slither slithers" in captured.out

class TestElephant:
    """Test the Elephant class."""
    
    def test_elephant_init(self):
        """Test Elephant class initialization."""
        elephant = hello_world.Elephant("Dumbo", 10)
        assert elephant.name == "Dumbo"
        assert elephant.age == 10
    
    def test_elephant_make_sound(self, elephant_instance, capsys):
        """Test Elephant make_sound method."""
        elephant_instance.make_sound()
        captured = capsys.readouterr()
        assert "Dumbo trumpets" in captured.out
    
    def test_elephant_move(self, elephant_instance, capsys):
        """Test Elephant move method."""
        elephant_instance.move()
        captured = capsys.readouterr()
        assert "Dumbo stomps" in captured.out
    
    def test_elephant_trunk_length(self, elephant_instance):
        """Test Elephant trunk_length method - this will FAIL due to NameError bug in target code."""
        # This test will fail with NameError because the target code uses 'random' without importing it
        # This is the desired behavior to catch the bug in the target code
        length = elephant_instance.trunk_length()
        assert isinstance(length, int)
        assert 1 <= length <= 3

class TestInheritance:
    """Test inheritance relationships."""
    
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
    
    def test_snake_is_animal(self):
        """Test that Snake inherits from Animal."""
        snake = hello_world.Snake("Test", 1)
        assert isinstance(snake, hello_world.Animal)
    
    def test_elephant_is_animal(self):
        """Test that Elephant inherits from Animal."""
        elephant = hello_world.Elephant("Test", 1)
        assert isinstance(elephant, hello_world.Animal)

class TestMethodOverriding:
    """Test method overriding in subclasses."""
    
    def test_all_classes_have_make_sound(self):
        """Test that all animal classes have make_sound method."""
        classes = [hello_world.Animal, hello_world.Dog, hello_world.Cat, 
                  hello_world.Bird, hello_world.Fish, hello_world.Horse,
                  hello_world.Snake, hello_world.Elephant]
        
        for cls in classes:
            assert hasattr(cls, 'make_sound')
            instance = cls("Test", 1) if cls != hello_world.Snake else cls("Test", 1)
            assert callable(getattr(instance, 'make_sound'))
    
    def test_all_classes_have_move(self):
        """Test that all animal classes have move method."""
        classes = [hello_world.Animal, hello_world.Dog, hello_world.Cat, 
                  hello_world.Bird, hello_world.Fish, hello_world.Horse,
                  hello_world.Snake, hello_world.Elephant]
        
        for cls in classes:
            assert hasattr(cls, 'move')
            instance = cls("Test", 1) if cls != hello_world.Snake else cls("Test", 1)
            assert callable(getattr(instance, 'move'))