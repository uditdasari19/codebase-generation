import sys
import os
import pytest
import asyncio
from typing import List, Dict, Optional
from unittest import mock

# Add the parent directory to sys.path to allow importing the target module
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Import the target module
from example_code.example_target import (
    simple_function, 
    function_with_defaults,
    function_with_complex_params,
    async_function,
    function_with_exception,
    function_using_global,
    function_with_file_operations,
    SimpleClass,
    ComplexClass,
    DEFAULT_MESSAGE,
    MAX_RETRIES
)

# Fixtures
@pytest.fixture
def simple_class_instance():
    return SimpleClass("Test Name")

@pytest.fixture
def complex_class_instance():
    return ComplexClass({"key1": "value1", "key2": "value2"})

# Test functions
def test_simple_function():
    result = simple_function("Test")
    assert result == "Hello, Test!"

def test_function_with_defaults():
    # Test with defaults
    result1 = function_with_defaults()
    assert result1 == "Default"
    
    # Test with custom parameters
    result2 = function_with_defaults("Custom", 3)
    assert result2 == "CustomCustomCustom"

def test_function_with_complex_params():
    # Create mock data
    data = [{"id": 1, "name": "Item 1"}, {"id": 2, "name": "Item 2"}]
    
    # Test without optional parameter
    result1 = function_with_complex_params(data)
    assert result1 == 2
    
    # Test with optional parameter
    with mock.patch('builtins.print') as mock_print:
        result2 = function_with_complex_params(data, "test-option")
        assert result2 == 2
        mock_print.assert_called()

@pytest.mark.asyncio
async def test_async_function():
    result = await async_function(0.1)  # Use a small delay for testing
    assert result == "Async operation completed"

def test_function_with_exception():
    # Test normal case
    result = function_with_exception(False)
    assert result == "Success"
    
    # Test exception case
    with pytest.raises(ValueError):
        function_with_exception(True)

def test_function_using_global():
    result = function_using_global()
    assert DEFAULT_MESSAGE in result
    assert str(MAX_RETRIES) in result

def test_function_with_file_operations():
    # Mock the file operations
    with mock.patch('builtins.open', mock.mock_open()) as mock_file, \
         mock.patch('os.remove') as mock_remove:
        result = function_with_file_operations("dummy.txt")
        assert result is True
        mock_file.assert_called_once_with("dummy.txt", 'w')
        mock_remove.assert_called_once_with("dummy.txt")

# Test SimpleClass
class TestSimpleClass:
    def test_init(self):
        obj = SimpleClass("Test")
        assert obj.name == "Test"
    
    def test_get_name(self, simple_class_instance):
        assert simple_class_instance.get_name() == "Test Name"
    
    def test_set_name(self, simple_class_instance):
        simple_class_instance.set_name("New Name")
        assert simple_class_instance.get_name() == "New Name"
    
    def test_static_method(self):
        result = SimpleClass.static_method(5)
        assert result == 10
    
    def test_class_method(self):
        obj = SimpleClass.class_method("Class Method Test")
        assert isinstance(obj, SimpleClass)
        assert obj.get_name() == "Class Method Test"

# Test ComplexClass
class TestComplexClass:
    def test_init(self):
        data = {"test": "value"}
        obj = ComplexClass(data)
        assert obj.data == data
    
    def test_public_method(self, complex_class_instance):
        result = complex_class_instance.public_method("key1")
        assert result == "value1"
        
        # Test with non-existent key
        result = complex_class_instance.public_method("non-existent")
        assert result is None
    
    def test_private_method(self, complex_class_instance):
        result = complex_class_instance._private_method()
        assert result == "private"
    
    @pytest.mark.asyncio
    async def test_async_method(self, complex_class_instance):
        # Just test that the method is callable
        result1 = await complex_class_instance.async_method()  # Default timeout
        assert isinstance(result1, bool)
        
        result2 = await complex_class_instance.async_method(timeout=1.0)  # Custom timeout
        assert isinstance(result2, bool)
    
    def test_method_with_args_kwargs(self, complex_class_instance):
        # Test with only args
        result1 = complex_class_instance.method_with_args_kwargs(1, 2, 3)
        assert result1['args'] == (1, 2, 3)
        assert len(result1['kwargs']) == 0
        assert result1['count'] == 3
        
        # Test with only kwargs
        result2 = complex_class_instance.method_with_args_kwargs(a=1, b=2)
        assert len(result2['args']) == 0
        assert result2['kwargs'] == {'a': 1, 'b': 2}
        assert result2['count'] == 2
        
        # Test with both args and kwargs
        result3 = complex_class_instance.method_with_args_kwargs(1, 2, c=3, d=4)
        assert result3['args'] == (1, 2)
        assert result3['kwargs'] == {'c': 3, 'd': 4}
        assert result3['count'] == 4