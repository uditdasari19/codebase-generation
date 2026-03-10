import pytest
import sys
import os
from unittest.mock import patch, MagicMock

# Handle import path for target module
try:
    import hello_world
except ImportError:
    # Try to find the module in expected locations
    current_dir = os.path.dirname(os.path.abspath(__file__))
    possible_paths = [
        os.path.join(current_dir, '..', 'ast_hopping_impl', 'testing', 'test_data'),
        os.path.join(current_dir, 'ast_hopping_impl', 'testing', 'test_data'),
        os.path.join(current_dir, '..', '..', 'ast_hopping_impl', 'testing', 'test_data'),
        os.path.join(current_dir, '..', '..', '..', 'ast_hopping_impl', 'testing', 'test_data'),
    ]
    
    imported = False
    for path in possible_paths:
        if os.path.exists(os.path.join(path, 'hello_world.py')):
            sys.path.insert(0, path)
            try:
                import hello_world
                imported = True
                break
            except ImportError:
                continue
    
    if not imported:
        pytest.skip(f"Cannot import hello_world module. Searched paths: {possible_paths}. "
                   f"Expected file: hello_world.py in ast_hopping_impl/testing/test_data/. "
                   f"This test verifies all Animal classes and their methods including: "
                   f"Animal (base class), Squirrel, Dog, Cat, Bird, Fish, Horse classes. "
                   f"Methods tested: __init__, make_sound, move, eat, gather_nuts, bark_volume, "
                   f"fly_height, swim_depth, running_speed. Install missing dependencies if any.")

class TestAnimal:
    def test_animal_init(self):
        """Test Animal class constructor"""
        animal = hello_world.Animal("Test Animal", 5)
        assert animal.name == "Test Animal"
        assert animal.age == 5
    
    @patch('builtins.print')
    def test_animal_make_sound(self, mock_print):
        """Test Animal make_sound method"""
        animal = hello_world.Animal("Test Animal", 5)
        animal.make_sound()
        mock_print.assert_called_once_with("Test Animal makes a sound")
    
    @patch('builtins.print')
    def test_animal_move(self, mock_print):
        """Test Animal move method"""
        animal = hello_world.Animal("Test Animal", 5)
        animal.move()
        mock_print.assert_called_once_with("Test Animal moves")
    
    def test_animal_eat(self):
        """Test Animal eat method (should pass/do nothing)"""
        animal = hello_world.Animal("Test Animal", 5)
        result = animal.eat()
        assert result is None

class TestSquirrel:
    def test_squirrel_init(self):
        """Test Squirrel class constructor (inherits from Animal)"""
        squirrel = hello_world.Squirrel("Nutkin", 2)
        assert squirrel.name == "Nutkin"
        assert squirrel.age == 2
        assert isinstance(squirrel, hello_world.Animal)
    
    @patch('builtins.print')
    def test_squirrel_make_sound(self, mock_print):
        """Test Squirrel make_sound method override"""
        squirrel = hello_world.Squirrel("Nutkin", 2)
        squirrel.make_sound()
        mock_print.assert_called_once_with("Nutkin chitters")
    
    @patch('builtins.print')
    def test_squirrel_move(self, mock_print):
        """Test Squirrel move method override"""
        squirrel = hello_world.Squirrel("Nutkin", 2)
        squirrel.move()
        mock_print.assert_called_once_with("Nutkin scurries")
    
    @patch('random.randint')
    def test_squirrel_gather_nuts(self, mock_randint):
        """Test Squirrel gather_nuts method with random mocked"""
        mock_randint.return_value = 15
        squirrel = hello_world.Squirrel("Nutkin", 2)
        result = squirrel.gather_nuts()
        assert result == 15
        mock_randint.assert_called_once_with(1, 20)

class TestDog:
    def test_dog_init(self):
        """Test Dog class constructor (inherits from Animal)"""
        dog = hello_world.Dog("Buddy", 3)
        assert dog.name == "Buddy"
        assert dog.age == 3
        assert isinstance(dog, hello_world.Animal)
    
    @patch('builtins.print')
    def test_dog_make_sound(self, mock_print):
        """Test Dog make_sound method"""
        dog = hello_world.Dog("Buddy", 3)
        dog.make_sound()
        mock_print.assert_called_once_with("Buddy makes a sound")
    
    @patch('builtins.print')
    def test_dog_move(self, mock_print):
        """Test Dog move method"""
        dog = hello_world.Dog("Buddy", 3)
        dog.move()
        mock_print.assert_called_once_with("Buddy moves")
    
    @patch('random.randint')
    def test_dog_bark_volume(self, mock_randint):
        """Test Dog bark_volume method with random mocked"""
        mock_randint.return_value = 75
        dog = hello_world.Dog("Buddy", 3)
        result = dog.bark_volume()
        assert result == 75
        mock_randint.assert_called_once_with(0, 100)

class TestCat:
    def test_cat_init(self):
        """Test Cat class constructor (inherits from Animal)"""
        cat = hello_world.Cat("Whiskers", 4)
        assert cat.name == "Whiskers"
        assert cat.age == 4
        assert isinstance(cat, hello_world.Animal)
    
    @patch('builtins.print')
    def test_cat_make_sound(self, mock_print):
        """Test Cat make_sound method override"""
        cat = hello_world.Cat("Whiskers", 4)
        cat.make_sound()
        mock_print.assert_called_once_with("Cat says meow")
    
    @patch('builtins.print')
    def test_cat_move(self, mock_print):
        """Test Cat move method override"""
        cat = hello_world.Cat("Whiskers", 4)
        cat.move()
        mock_print.assert_called_once_with("Cat is moving")
    
    @patch('builtins.print')
    def test_cat_eat(self, mock_print):
        """Test Cat eat method override"""
        cat = hello_world.Cat("Whiskers", 4)
        cat.eat()
        mock_print.assert_called_once_with("Cat is eating")

class TestBird:
    def test_bird_init(self):
        """Test Bird class constructor (inherits from Animal)"""
        bird = hello_world.Bird("Tweety", 1)
        assert bird.name == "Tweety"
        assert bird.age == 1
        assert isinstance(bird, hello_world.Animal)
    
    @patch('builtins.print')
    def test_bird_make_sound(self, mock_print):
        """Test Bird make_sound method override"""
        bird = hello_world.Bird("Tweety", 1)
        bird.make_sound()
        mock_print.assert_called_once_with("Tweety chirps")
    
    @patch('builtins.print')  
    def test_bird_move(self, mock_print):
        """Test Bird move method override"""
        bird = hello_world.Bird("Tweety", 1)
        bird.move()
        mock_print.assert_called_once_with("Tweety flies")
    
    @patch('random.randint')
    def test_bird_fly_height(self, mock_randint):
        """Test Bird fly_height method with random mocked"""
        mock_randint.return_value = 500
        bird = hello_world.Bird("Tweety", 1)
        result = bird.fly_height()
        assert result == 500
        mock_randint.assert_called_once_with(10, 1000)

class TestFish:
    def test_fish_init(self):
        """Test Fish class constructor (inherits from Animal)"""
        fish = hello_world.Fish("Nemo", 1)
        assert fish.name == "Nemo"
        assert fish.age == 1
        assert isinstance(fish, hello_world.Animal)
    
    @patch('builtins.print')
    def test_fish_make_sound(self, mock_print):
        """Test Fish make_sound method override"""
        fish = hello_world.Fish("Nemo", 1)
        fish.make_sound()
        mock_print.assert_called_once_with("Nemo blubs")
    
    @patch('builtins.print')
    def test_fish_move(self, mock_print):
        """Test Fish move method override"""
        fish = hello_world.Fish("Nemo", 1)
        fish.move()
        mock_print.assert_called_once_with("Nemo swims")
    
    @patch('random.randint')
    def test_fish_swim_depth(self, mock_randint):
        """Test Fish swim_depth method with random mocked"""
        mock_randint.return_value = 50
        fish = hello_world.Fish("Nemo", 1)
        result = fish.swim_depth()
        assert result == 50
        mock_randint.assert_called_once_with(0, 100)

class TestHorse:
    def test_horse_init(self):
        """Test Horse class constructor (inherits from Animal)"""
        horse = hello_world.Horse("Thunder", 6)
        assert horse.name == "Thunder"
        assert horse.age == 6
        assert isinstance(horse, hello_world.Animal)
    
    @patch('builtins.print')
    def test_horse_make_sound(self, mock_print):
        """Test Horse make_sound method override"""
        horse = hello_world.Horse("Thunder", 6)
        horse.make_sound()
        mock_print.assert_called_once_with("Thunder neighs")
    
    @patch('builtins.print')
    def test_horse_move(self, mock_print):
        """Test Horse move method override"""
        horse = hello_world.Horse("Thunder", 6)
        horse.move()
        mock_print.assert_called_once_with("Thunder gallops")
    
    @patch('random.randint')
    def test_horse_running_speed(self, mock_randint):
        """Test Horse running_speed method with random mocked"""
        mock_randint.return_value = 125
        horse = hello_world.Horse("Thunder", 6)
        result = horse.running_speed()
        assert result == 125
        mock_randint.assert_called_once_with(100, 150)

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
    
    def test_inherited_eat_method(self):
        """Test that classes without eat override use Animal's eat method"""
        squirrel = hello_world.Squirrel("Test", 1)
        dog = hello_world.Dog("Test", 1)
        bird = hello_world.Bird("Test", 1)
        fish = hello_world.Fish("Test", 1)
        horse = hello_world.Horse("Test", 1)
        
        # These should all return None (Animal's eat method behavior)
        assert squirrel.eat() is None
        assert dog.eat() is None
        assert bird.eat() is None
        assert fish.eat() is None
        assert horse.eat() is None

class TestComprehensiveFunctionality:
    def test_all_classes_can_be_instantiated(self):
        """Test that all classes can be instantiated without errors"""
        animal = hello_world.Animal("Generic", 1)
        squirrel = hello_world.Squirrel("Nutkin", 2)
        dog = hello_world.Dog("Buddy", 3)
        cat = hello_world.Cat("Whiskers", 4)
        bird = hello_world.Bird("Tweety", 1)
        fish = hello_world.Fish("Nemo", 1)
        horse = hello_world.Horse("Thunder", 6)
        
        # Verify all instances are created successfully
        assert animal.name == "Generic"
        assert squirrel.name == "Nutkin"
        assert dog.name == "Buddy"
        assert cat.name == "Whiskers"
        assert bird.name == "Tweety"
        assert fish.name == "Nemo"
        assert horse.name == "Thunder"
    
    @patch('builtins.print')
    def test_all_make_sound_methods(self, mock_print):
        """Test all make_sound methods can be called"""
        animals = [
            hello_world.Animal("Generic", 1),
            hello_world.Squirrel("Nutkin", 2),
            hello_world.Dog("Buddy", 3),
            hello_world.Cat("Whiskers", 4),
            hello_world.Bird("Tweety", 1),
            hello_world.Fish("Nemo", 1),
            hello_world.Horse("Thunder", 6)
        ]
        
        for animal in animals:
            animal.make_sound()
        
        # Should have been called 7 times (once for each animal)
        assert mock_print.call_count == 7
    
    @patch('builtins.print')
    def test_all_move_methods(self, mock_print):
        """Test all move methods can be called"""
        animals = [
            hello_world.Animal("Generic", 1),
            hello_world.Squirrel("Nutkin", 2),
            hello_world.Dog("Buddy", 3),
            hello_world.Cat("Whiskers", 4),
            hello_world.Bird("Tweety", 1),
            hello_world.Fish("Nemo", 1),
            hello_world.Horse("Thunder", 6)
        ]
        
        for animal in animals:
            animal.move()
        
        # Should have been called 7 times (once for each animal)
        assert mock_print.call_count == 7
    
    @patch('random.randint')
    def test_all_random_methods(self, mock_randint):
        """Test all methods that use random can be called"""
        mock_randint.return_value = 50
        
        squirrel = hello_world.Squirrel("Nutkin", 2)
        dog = hello_world.Dog("Buddy", 3)
        bird = hello_world.Bird("Tweety", 1)
        fish = hello_world.Fish("Nemo", 1)
        horse = hello_world.Horse("Thunder", 6)
        
        # Test all random-using methods
        assert squirrel.gather_nuts() == 50
        assert dog.bark_volume() == 50
        assert bird.fly_height() == 50
        assert fish.swim_depth() == 50
        assert horse.running_speed() == 50
        
        # Should have been called 5 times
        assert mock_randint.call_count == 5

class TestEdgeCases:
    def test_empty_string_names(self):
        """Test classes with empty string names"""
        animal = hello_world.Animal("", 0)
        assert animal.name == ""
        assert animal.age == 0
    
    def test_negative_ages(self):
        """Test classes with negative ages"""
        animal = hello_world.Animal("Test", -1)
        assert animal.age == -1
    
    @patch('builtins.print')
    def test_special_character_names(self, mock_print):
        """Test classes with special characters in names"""
        animal = hello_world.Animal("Test@#$%", 1)
        animal.make_sound()
        mock_print.assert_called_once_with("Test@#$% makes a sound")
    
    def test_numeric_string_names(self):
        """Test classes with numeric string names"""
        animal = hello_world.Animal("123", 1)
        assert animal.name == "123"
    
    @patch('random.randint')
    def test_random_methods_with_different_ranges(self, mock_randint):
        """Test that random methods are called with correct ranges"""
        mock_randint.return_value = 10
        
        squirrel = hello_world.Squirrel("Test", 1)
        dog = hello_world.Dog("Test", 1)
        bird = hello_world.Bird("Test", 1)
        fish = hello_world.Fish("Test", 1)
        horse = hello_world.Horse("Test", 1)
        
        squirrel.gather_nuts()
        dog.bark_volume()
        bird.fly_height()
        fish.swim_depth()
        horse.running_speed()
        
        # Verify each method was called with its specific range
        expected_calls = [
            ((1, 20),),      # gather_nuts
            ((0, 100),),     # bark_volume
            ((10, 1000),),   # fly_height
            ((0, 100),),     # swim_depth
            ((100, 150),)    # running_speed
        ]
        
        actual_calls = [call[0] for call in mock_randint.call_args_list]
        assert actual_calls == expected_calls