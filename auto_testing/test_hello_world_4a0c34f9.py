import pytest
import sys
from unittest.mock import patch, MagicMock

# Try to import the target module
try:
    import ast_hopping_impl.testing.test_data.hello_world as hello_world
except ImportError as e:
    pytest.skip(f"Cannot import target module due to missing ast_hopping_impl package or file not found. Error: {e}. Install the package or ensure the file exists at ast_hopping_impl/testing/test_data/hello_world.py. This test verifies animal class hierarchy functionality including Animal, Dog, Cat, Bird, Fish, Horse, Snake, Squirrel, and Elephant classes.")
except Exception as e:
    # Let other exceptions (like NameError, syntax errors, etc.) fail the test to catch bugs
    raise

# Mock fixtures for external dependencies
@pytest.fixture(autouse=True)
def mock_random_module():
    """Mock the random module used in various animal methods."""
    mock_random = MagicMock()
    mock_random.randint = MagicMock(return_value=42)
    
    with patch.dict('sys.modules', {'random': mock_random}):
        yield mock_random

@pytest.fixture
def mock_print():
    """Mock print statements to capture output without printing."""
    with patch('builtins.print') as mock:
        yield mock

class TestAnimal:
    """Test the base Animal class."""
    
    def test_animal_init(self):
        """Test Animal constructor."""
        animal = hello_world.Animal("Buddy", 5)
        assert animal.name == "Buddy"
        assert animal.age == 5
    
    def test_animal_make_sound(self, mock_print):
        """Test Animal make_sound method."""
        animal = hello_world.Animal("Buddy", 5)
        animal.make_sound()
        mock_print.assert_called_once_with("Buddy makes a sound")
    
    def test_animal_move(self, mock_print):
        """Test Animal move method."""
        animal = hello_world.Animal("Buddy", 5)
        animal.move()
        mock_print.assert_called_once_with("Buddy moves")
    
    def test_animal_eat(self):
        """Test Animal eat method (empty implementation)."""
        animal = hello_world.Animal("Buddy", 5)
        result = animal.eat()  # Should return None
        assert result is None

class TestSquirrel:
    """Test the Squirrel class."""
    
    def test_squirrel_init(self):
        """Test Squirrel constructor (inherits from Animal)."""
        squirrel = hello_world.Squirrel("Nutkin", 2)
        assert squirrel.name == "Nutkin"
        assert squirrel.age == 2
    
    def test_squirrel_make_sound(self, mock_print):
        """Test Squirrel make_sound method."""
        squirrel = hello_world.Squirrel("Nutkin", 2)
        squirrel.make_sound()
        mock_print.assert_called_once_with("Nutkin chitters")
    
    def test_squirrel_move(self, mock_print):
        """Test Squirrel move method."""
        squirrel = hello_world.Squirrel("Nutkin", 2)
        squirrel.move()
        mock_print.assert_called_once_with("Nutkin scurries")
    
    def test_squirrel_gather_nuts(self, mock_random_module):
        """Test Squirrel gather_nuts method."""
        squirrel = hello_world.Squirrel("Nutkin", 2)
        result = squirrel.gather_nuts()
        assert result == 42  # Mocked return value
        mock_random_module.randint.assert_called_once_with(1, 20)

class TestDog:
    """Test the Dog class."""
    
    def test_dog_init(self):
        """Test Dog constructor (inherits from Animal)."""
        dog = hello_world.Dog("Rex", 3)
        assert dog.name == "Rex"
        assert dog.age == 3
    
    def test_dog_make_sound(self, mock_print):
        """Test Dog make_sound method."""
        dog = hello_world.Dog("Rex", 3)
        dog.make_sound()
        mock_print.assert_called_once_with("Rex makes a sound")
    
    def test_dog_move(self, mock_print):
        """Test Dog move method."""
        dog = hello_world.Dog("Rex", 3)
        dog.move()
        mock_print.assert_called_once_with("Rex moves")
    
    def test_dog_bark_volume(self, mock_random_module):
        """Test Dog bark_volume method."""
        dog = hello_world.Dog("Rex", 3)
        result = dog.bark_volume()
        assert result == 42  # Mocked return value
        mock_random_module.randint.assert_called_once_with(0, 100)

class TestCat:
    """Test the Cat class."""
    
    def test_cat_init(self):
        """Test Cat constructor (inherits from Animal)."""
        cat = hello_world.Cat("Whiskers", 4)
        assert cat.name == "Whiskers"
        assert cat.age == 4
    
    def test_cat_make_sound(self, mock_print):
        """Test Cat make_sound method."""
        cat = hello_world.Cat("Whiskers", 4)
        cat.make_sound()
        mock_print.assert_called_once_with("Cat says meow")
    
    def test_cat_move(self, mock_print):
        """Test Cat move method."""
        cat = hello_world.Cat("Whiskers", 4)
        cat.move()
        mock_print.assert_called_once_with("Cat is moving")
    
    def test_cat_eat(self, mock_print):
        """Test Cat eat method."""
        cat = hello_world.Cat("Whiskers", 4)
        cat.eat()
        mock_print.assert_called_once_with("Cat is eating")

class TestBird:
    """Test the Bird class."""
    
    def test_bird_init(self):
        """Test Bird constructor (inherits from Animal)."""
        bird = hello_world.Bird("Tweety", 1)
        assert bird.name == "Tweety"
        assert bird.age == 1
    
    def test_bird_make_sound(self, mock_print):
        """Test Bird make_sound method."""
        bird = hello_world.Bird("Tweety", 1)
        bird.make_sound()
        mock_print.assert_called_once_with("Tweety chirps")
    
    def test_bird_move(self, mock_print):
        """Test Bird move method."""
        bird = hello_world.Bird("Tweety", 1)
        bird.move()
        mock_print.assert_called_once_with("Tweety flies")
    
    def test_bird_fly_height(self, mock_random_module):
        """Test Bird fly_height method."""
        bird = hello_world.Bird("Tweety", 1)
        result = bird.fly_height()
        assert result == 42  # Mocked return value
        mock_random_module.randint.assert_called_once_with(10, 1000)

class TestFish:
    """Test the Fish class."""
    
    def test_fish_init(self):
        """Test Fish constructor (inherits from Animal)."""
        fish = hello_world.Fish("Nemo", 2)
        assert fish.name == "Nemo"
        assert fish.age == 2
    
    def test_fish_make_sound(self, mock_print):
        """Test Fish make_sound method."""
        fish = hello_world.Fish("Nemo", 2)
        fish.make_sound()
        mock_print.assert_called_once_with("Nemo blubs")
    
    def test_fish_move(self, mock_print):
        """Test Fish move method."""
        fish = hello_world.Fish("Nemo", 2)
        fish.move()
        mock_print.assert_called_once_with("Nemo swims")
    
    def test_fish_swim_depth(self, mock_random_module):
        """Test Fish swim_depth method."""
        fish = hello_world.Fish("Nemo", 2)
        result = fish.swim_depth()
        assert result == 42  # Mocked return value
        mock_random_module.randint.assert_called_once_with(0, 100)

class TestHorse:
    """Test the Horse class."""
    
    def test_horse_init(self):
        """Test Horse constructor (inherits from Animal)."""
        horse = hello_world.Horse("Thunder", 6)
        assert horse.name == "Thunder"
        assert horse.age == 6
    
    def test_horse_make_sound(self, mock_print):
        """Test Horse make_sound method."""
        horse = hello_world.Horse("Thunder", 6)
        horse.make_sound()
        mock_print.assert_called_once_with("Thunder neighs")
    
    def test_horse_move(self, mock_print):
        """Test Horse move method."""
        horse = hello_world.Horse("Thunder", 6)
        horse.move()
        mock_print.assert_called_once_with("Thunder gallops")
    
    def test_horse_running_speed(self, mock_random_module):
        """Test Horse running_speed method."""
        horse = hello_world.Horse("Thunder", 6)
        result = horse.running_speed()
        assert result == 42  # Mocked return value
        mock_random_module.randint.assert_called_once_with(20, 40)

class TestSnake:
    """Test the Snake class."""
    
    def test_snake_init(self):
        """Test Snake constructor (inherits from Animal)."""
        snake = hello_world.Snake("Slinky", 3)
        assert snake.name == "Slinky"
        assert snake.age == 3
    
    def test_snake_make_sound(self, mock_print):
        """Test Snake make_sound method."""
        snake = hello_world.Snake("Slinky", 3)
        snake.make_sound()
        mock_print.assert_called_once_with("Slinky hisses")
    
    def test_snake_move(self, mock_print):
        """Test Snake move method."""
        snake = hello_world.Snake("Slinky", 3)
        snake.move()
        mock_print.assert_called_once_with("Slinky slithers")

class TestElephant:
    """Test the Elephant class - these tests will FAIL due to bugs in target code."""
    
    def test_elephant_init(self):
        """Test Elephant constructor.
        
        This test will FAIL because Elephant.__init__ calls super().__init__(name) 
        but Animal.__init__ expects (name, age). This is a bug in the target code
        that should be caught by this strict test.
        """
        # This will raise TypeError: Animal.__init__() missing 1 required positional argument: 'age'
        elephant = hello_world.Elephant("Dumbo", strength=15)
        assert elephant.name == "Dumbo"
        assert elephant.strength == 15
    
    def test_elephant_init_default_strength(self):
        """Test Elephant constructor with default strength parameter.
        
        This will also fail due to the same constructor bug.
        """
        elephant = hello_world.Elephant("Jumbo")
        assert elephant.name == "Jumbo"
        assert elephant.strength == 10
    
    def test_elephant_make_sound(self, mock_print):
        """Test Elephant make_sound method.
        
        This will fail during elephant creation due to constructor bug.
        """
        elephant = hello_world.Elephant("Dumbo")
        elephant.make_sound()
        mock_print.assert_called_once_with("Dumbo trumpets")
    
    def test_elephant_move(self, mock_print):
        """Test Elephant move method.
        
        This will fail during elephant creation due to constructor bug.
        """
        elephant = hello_world.Elephant("Dumbo")
        elephant.move()
        mock_print.assert_called_once_with("Dumbo stomps")
    
    def test_elephant_trunk_length(self):
        """Test Elephant trunk_length method.
        
        This test will FAIL because:
        1. First, the constructor bug will cause failure during elephant creation
        2. If that were fixed, trunk_length() uses random.randint() without importing random,
           which would cause NameError: name 'random' is not defined
        
        Both are bugs in the target code that should be caught by strict testing.
        """
        elephant = hello_world.Elephant("Dumbo")
        result = elephant.trunk_length()
        assert isinstance(result, int)
        assert 1 <= result <= 3