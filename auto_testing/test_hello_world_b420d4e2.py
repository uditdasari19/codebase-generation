import pytest
import sys
import importlib.util
from unittest.mock import patch, MagicMock, call
from io import StringIO

# Handle import path for target module
try:
    # Try direct import first
    import hello_world
except ImportError:
    try:
        # Try importing from the test_data directory
        sys.path.append('ast_hopping_impl/testing/test_data')
        import hello_world
    except ImportError:
        try:
            # Try relative import
            from ast_hopping_impl.testing.test_data import hello_world
        except ImportError:
            pytest.skip("Cannot import hello_world module. Please ensure the module is in the correct path or check PYTHONPATH. This test suite verifies animal class functionality including Animal, Dog, Cat, Bird, Fish, Horse, and Squirrel classes with their respective methods.")

@pytest.fixture
def captured_output():
    """Capture stdout for testing print statements."""
    with patch('sys.stdout', new_callable=StringIO) as mock_stdout:
        yield mock_stdout

class TestAnimal:
    def test_animal_init(self):
        """Test Animal class initialization."""
        animal = hello_world.Animal("TestAnimal", 5)
        assert animal.name == "TestAnimal"
        assert animal.age == 5

    def test_animal_make_sound(self, captured_output):
        """Test Animal make_sound method."""
        animal = hello_world.Animal("TestAnimal", 5)
        animal.make_sound()
        output = captured_output.getvalue()
        assert "TestAnimal makes a sound" in output

    def test_animal_move(self, captured_output):
        """Test Animal move method."""
        animal = hello_world.Animal("TestAnimal", 5)
        animal.move()
        output = captured_output.getvalue()
        assert "TestAnimal moves" in output

    def test_animal_eat(self):
        """Test Animal eat method (should be a no-op)."""
        animal = hello_world.Animal("TestAnimal", 5)
        result = animal.eat()
        assert result is None

class TestSquirrel:
    def test_squirrel_init(self):
        """Test Squirrel class initialization."""
        squirrel = hello_world.Squirrel("Nutkin", 2)
        assert squirrel.name == "Nutkin"
        assert squirrel.age == 2

    def test_squirrel_make_sound(self, captured_output):
        """Test Squirrel make_sound method."""
        squirrel = hello_world.Squirrel("Nutkin", 2)
        squirrel.make_sound()
        output = captured_output.getvalue()
        assert "Nutkin chitters" in output

    def test_squirrel_move(self, captured_output):
        """Test Squirrel move method."""
        squirrel = hello_world.Squirrel("Nutkin", 2)
        squirrel.move()
        output = captured_output.getvalue()
        assert "Nutkin scurries" in output

    @patch('random.randint')
    def test_squirrel_gather_nuts(self, mock_randint):
        """Test Squirrel gather_nuts method."""
        mock_randint.return_value = 15
        squirrel = hello_world.Squirrel("Nutkin", 2)
        result = squirrel.gather_nuts()
        assert result == 15
        mock_randint.assert_called_once_with(1, 20)

    def test_squirrel_eat(self):
        """Test Squirrel inherits eat method from Animal."""
        squirrel = hello_world.Squirrel("Nutkin", 2)
        result = squirrel.eat()
        assert result is None

class TestDog:
    def test_dog_init(self):
        """Test Dog class initialization."""
        dog = hello_world.Dog("Buddy", 3)
        assert dog.name == "Buddy"
        assert dog.age == 3

    def test_dog_make_sound(self, captured_output):
        """Test Dog make_sound method."""
        dog = hello_world.Dog("Buddy", 3)
        dog.make_sound()
        output = captured_output.getvalue()
        assert "Buddy makes a sound" in output

    def test_dog_move(self, captured_output):
        """Test Dog move method."""
        dog = hello_world.Dog("Buddy", 3)
        dog.move()
        output = captured_output.getvalue()
        assert "Buddy moves" in output

    @patch('random.randint')
    def test_dog_bark_volume(self, mock_randint):
        """Test Dog bark_volume method."""
        mock_randint.return_value = 75
        dog = hello_world.Dog("Buddy", 3)
        result = dog.bark_volume()
        assert result == 75
        mock_randint.assert_called_once_with(0, 100)

    def test_dog_eat(self):
        """Test Dog inherits eat method from Animal."""
        dog = hello_world.Dog("Buddy", 3)
        result = dog.eat()
        assert result is None

class TestCat:
    def test_cat_init(self):
        """Test Cat class initialization."""
        cat = hello_world.Cat("Whiskers", 4)
        assert cat.name == "Whiskers"
        assert cat.age == 4

    def test_cat_make_sound(self, captured_output):
        """Test Cat make_sound method."""
        cat = hello_world.Cat("Whiskers", 4)
        cat.make_sound()
        output = captured_output.getvalue()
        assert "Cat says meow" in output

    def test_cat_move(self, captured_output):
        """Test Cat move method."""
        cat = hello_world.Cat("Whiskers", 4)
        cat.move()
        output = captured_output.getvalue()
        assert "Cat is moving" in output

    def test_cat_eat(self, captured_output):
        """Test Cat eat method."""
        cat = hello_world.Cat("Whiskers", 4)
        cat.eat()
        output = captured_output.getvalue()
        assert "Cat is eating" in output

class TestBird:
    def test_bird_init(self):
        """Test Bird class initialization."""
        bird = hello_world.Bird("Tweety", 1)
        assert bird.name == "Tweety"
        assert bird.age == 1

    def test_bird_make_sound(self, captured_output):
        """Test Bird make_sound method."""
        bird = hello_world.Bird("Tweety", 1)
        bird.make_sound()
        output = captured_output.getvalue()
        assert "Tweety chirps" in output

    def test_bird_move(self, captured_output):
        """Test Bird move method."""
        bird = hello_world.Bird("Tweety", 1)
        bird.move()
        output = captured_output.getvalue()
        assert "Tweety flies" in output

    @patch('random.randint')
    def test_bird_fly_height(self, mock_randint):
        """Test Bird fly_height method."""
        mock_randint.return_value = 500
        bird = hello_world.Bird("Tweety", 1)
        result = bird.fly_height()
        assert result == 500
        mock_randint.assert_called_once_with(10, 1000)

    def test_bird_eat(self):
        """Test Bird inherits eat method from Animal."""
        bird = hello_world.Bird("Tweety", 1)
        result = bird.eat()
        assert result is None

class TestFish:
    def test_fish_init(self):
        """Test Fish class initialization."""
        fish = hello_world.Fish("Nemo", 2)
        assert fish.name == "Nemo"
        assert fish.age == 2

    def test_fish_make_sound(self, captured_output):
        """Test Fish make_sound method."""
        fish = hello_world.Fish("Nemo", 2)
        fish.make_sound()
        output = captured_output.getvalue()
        assert "Nemo blubs" in output

    def test_fish_move(self, captured_output):
        """Test Fish move method."""
        fish = hello_world.Fish("Nemo", 2)
        fish.move()
        output = captured_output.getvalue()
        assert "Nemo swims" in output

    @patch('random.randint')
    def test_fish_swim_depth(self, mock_randint):
        """Test Fish swim_depth method."""
        mock_randint.return_value = 30
        fish = hello_world.Fish("Nemo", 2)
        result = fish.swim_depth()
        assert result == 30
        mock_randint.assert_called_once_with(0, 100)

    def test_fish_eat(self):
        """Test Fish inherits eat method from Animal."""
        fish = hello_world.Fish("Nemo", 2)
        result = fish.eat()
        assert result is None

class TestHorse:
    def test_horse_init(self):
        """Test Horse class initialization."""
        horse = hello_world.Horse("Thunder", 8)
        assert horse.name == "Thunder"
        assert horse.age == 8

    def test_horse_make_sound(self, captured_output):
        """Test Horse make_sound method."""
        horse = hello_world.Horse("Thunder", 8)
        horse.make_sound()
        output = captured_output.getvalue()
        assert "Thunder neighs" in output

    def test_horse_move(self, captured_output):
        """Test Horse move method."""
        horse = hello_world.Horse("Thunder", 8)
        horse.move()
        output = captured_output.getvalue()
        assert "Thunder gallops" in output

    @patch('random.randint')
    def test_horse_running_speed(self, mock_randint):
        """Test Horse running_speed method."""
        mock_randint.return_value = 135
        horse = hello_world.Horse("Thunder", 8)
        result = horse.running_speed()
        assert result == 135
        mock_randint.assert_called_once_with(120, 150)

    def test_horse_eat(self):
        """Test Horse inherits eat method from Animal."""
        horse = hello_world.Horse("Thunder", 8)
        result = horse.eat()
        assert result is None

class TestInheritance:
    """Test inheritance relationships."""
    
    def test_squirrel_is_animal(self):
        """Test that Squirrel is an instance of Animal."""
        squirrel = hello_world.Squirrel("Test", 1)
        assert isinstance(squirrel, hello_world.Animal)

    def test_dog_is_animal(self):
        """Test that Dog is an instance of Animal."""
        dog = hello_world.Dog("Test", 1)
        assert isinstance(dog, hello_world.Animal)

    def test_cat_is_animal(self):
        """Test that Cat is an instance of Animal."""
        cat = hello_world.Cat("Test", 1)
        assert isinstance(cat, hello_world.Animal)

    def test_bird_is_animal(self):
        """Test that Bird is an instance of Animal."""
        bird = hello_world.Bird("Test", 1)
        assert isinstance(bird, hello_world.Animal)

    def test_fish_is_animal(self):
        """Test that Fish is an instance of Animal."""
        fish = hello_world.Fish("Test", 1)
        assert isinstance(fish, hello_world.Animal)

    def test_horse_is_animal(self):
        """Test that Horse is an instance of Animal."""
        horse = hello_world.Horse("Test", 1)
        assert isinstance(horse, hello_world.Animal)

class TestMethodResolution:
    """Test method resolution order and overriding."""
    
    def test_squirrel_overrides_make_sound(self, captured_output):
        """Test that Squirrel properly overrides make_sound."""
        squirrel = hello_world.Squirrel("Test", 1)
        squirrel.make_sound()
        output = captured_output.getvalue()
        assert "chitters" in output
        assert "makes a sound" not in output

    def test_dog_uses_parent_make_sound(self, captured_output):
        """Test that Dog uses parent make_sound implementation."""
        dog = hello_world.Dog("Test", 1)
        dog.make_sound()
        output = captured_output.getvalue()
        assert "makes a sound" in output

    def test_cat_overrides_all_methods(self, captured_output):
        """Test that Cat overrides all inherited methods."""
        cat = hello_world.Cat("Test", 1)
        cat.make_sound()
        cat.move()
        cat.eat()
        output = captured_output.getvalue()
        assert "Cat says meow" in output
        assert "Cat is moving" in output
        assert "Cat is eating" in output

class TestEdgeCases:
    """Test edge cases and potential error conditions."""
    
    def test_animal_with_empty_name(self, captured_output):
        """Test Animal with empty name."""
        animal = hello_world.Animal("", 0)
        assert animal.name == ""
        assert animal.age == 0
        animal.make_sound()
        output = captured_output.getvalue()
        assert " makes a sound" in output

    def test_animal_with_numeric_name(self, captured_output):
        """Test Animal with numeric name."""
        animal = hello_world.Animal("123", 5)
        animal.make_sound()
        output = captured_output.getvalue()
        assert "123 makes a sound" in output

    def test_all_animals_with_same_name(self):
        """Test creating multiple animals with the same name."""
        name = "SameName"
        animals = [
            hello_world.Animal(name, 1),
            hello_world.Squirrel(name, 2),
            hello_world.Dog(name, 3),
            hello_world.Cat(name, 4),
            hello_world.Bird(name, 5),
            hello_world.Fish(name, 6),
            hello_world.Horse(name, 7)
        ]
        
        for animal in animals:
            assert animal.name == name
            # Test that all can call their methods without error
            animal.make_sound()
            animal.move()
            animal.eat()

    @patch('random.randint')
    def test_random_methods_boundary_values(self, mock_randint):
        """Test random methods with boundary values."""
        # Test minimum values
        mock_randint.side_effect = [1, 0, 10, 0, 120]
        
        squirrel = hello_world.Squirrel("Test", 1)
        assert squirrel.gather_nuts() == 1
        
        dog = hello_world.Dog("Test", 1)
        assert dog.bark_volume() == 0
        
        bird = hello_world.Bird("Test", 1)
        assert bird.fly_height() == 10
        
        fish = hello_world.Fish("Test", 1)
        assert fish.swim_depth() == 0
        
        horse = hello_world.Horse("Test", 1)
        assert horse.running_speed() == 120

    @patch('random.randint')
    def test_random_methods_maximum_values(self, mock_randint):
        """Test random methods with maximum values."""
        # Test maximum values
        mock_randint.side_effect = [20, 100, 1000, 100, 150]
        
        squirrel = hello_world.Squirrel("Test", 1)
        assert squirrel.gather_nuts() == 20
        
        dog = hello_world.Dog("Test", 1)
        assert dog.bark_volume() == 100
        
        bird = hello_world.Bird("Test", 1)
        assert bird.fly_height() == 1000
        
        fish = hello_world.Fish("Test", 1)
        assert fish.swim_depth() == 100
        
        horse = hello_world.Horse("Test", 1)
        assert horse.running_speed() == 150

class TestStrictBehavior:
    """Strict tests that should catch bugs in the target code."""
    
    def test_name_must_be_string_like_for_concatenation(self):
        """Test that make_sound methods require string-like names."""
        # This test will FAIL if the target code has bugs with None names
        # It should fail on string concatenation if name is None
        animal = hello_world.Animal(None, 5)
        with pytest.raises(TypeError, match="unsupported operand type.*'NoneType'"):
            animal.make_sound()

    def test_move_methods_require_string_like_names(self):
        """Test that move methods require string-like names."""
        animal = hello_world.Animal(None, 5)
        with pytest.raises(TypeError):
            animal.move()

    def test_all_classes_exist_and_callable(self):
        """Strict test that all expected classes exist and are callable."""
        expected_classes = ['Animal', 'Squirrel', 'Dog', 'Cat', 'Bird', 'Fish', 'Horse']
        
        for class_name in expected_classes:
            assert hasattr(hello_world, class_name), f"Class {class_name} not found in module"
            cls = getattr(hello_world, class_name)
            assert callable(cls), f"Class {class_name} is not callable"
            
            # Test that class can be instantiated
            instance = cls("TestName", 1)
            assert hasattr(instance, 'name'), f"Instance of {class_name} missing 'name' attribute"
            assert hasattr(instance, 'age'), f"Instance of {class_name} missing 'age' attribute"

    def test_all_expected_methods_exist(self):
        """Strict test that all expected methods exist."""
        # Test Animal methods
        animal = hello_world.Animal("Test", 1)
        expected_animal_methods = ['make_sound', 'move', 'eat']
        for method_name in expected_animal_methods:
            assert hasattr(animal, method_name), f"Animal missing method {method_name}"
            assert callable(getattr(animal, method_name)), f"Animal.{method_name} is not callable"

        # Test Squirrel specific methods
        squirrel = hello_world.Squirrel("Test", 1)
        assert hasattr(squirrel, 'gather_nuts'), "Squirrel missing gather_nuts method"
        assert callable(squirrel.gather_nuts), "Squirrel.gather_nuts is not callable"

        # Test Dog specific methods
        dog = hello_world.Dog("Test", 1)
        assert hasattr(dog, 'bark_volume'), "Dog missing bark_volume method"
        assert callable(dog.bark_volume), "Dog.bark_volume is not callable"

        # Test Bird specific methods
        bird = hello_world.Bird("Test", 1)
        assert hasattr(bird, 'fly_height'), "Bird missing fly_height method"
        assert callable(bird.fly_height), "Bird.fly_height is not callable"

        # Test Fish specific methods
        fish = hello_world.Fish("Test", 1)
        assert hasattr(fish, 'swim_depth'), "Fish missing swim_depth method"
        assert callable(fish.swim_depth), "Fish.swim_depth is not callable"

        # Test Horse specific methods
        horse = hello_world.Horse("Test", 1)
        assert hasattr(horse, 'running_speed'), "Horse missing running_speed method"
        assert callable(horse.running_speed), "Horse.running_speed is not callable"