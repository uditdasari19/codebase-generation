"""
Example Python file to demonstrate the Auto Tester Agent.
This file contains various functions and classes to test the agent's capabilities.
"""

import os
import sys
from typing import List, Dict, Optional
from dotenv import load_dotenv

load_dotenv()

# Global variables
DEFAULT_MESSAGE = "Hello, World!"
MAX_RETRIES = 3

def simple_function(name: str) -> str:
    """A simple function that returns a greeting."""
    return f"Hello, {name}!"

def function_with_defaults(message: str = "Default", count: int = 1) -> str:
    """Function with default parameters."""
    return message * count

def function_with_complex_params(data: List[Dict], optional_param: Optional[str] = None) -> int:
    """Function with complex parameter types."""
    if optional_param:
        print(f"Processing with option: {optional_param}")
    return len(data)

async def async_function(delay: float = 1.0) -> str:
    """An async function for testing async support."""
    import asyncio
    await asyncio.sleep(delay)
    return "Async operation completed"

def function_with_exception(should_fail: bool = False) -> str:
    """Function that might raise an exception."""
    if should_fail:
        raise ValueError("This is an expected error")
    return "Success"

class SimpleClass:
    """A simple class for testing."""
    
    def __init__(self, name: str):
        self.name = name
    
    def get_name(self) -> str:
        """Get the name."""
        return self.name
    
    def set_name(self, name: str) -> None:
        """Set the name."""
        self.name = name
    
    @staticmethod
    def static_method(value: int) -> int:
        """A static method."""
        return value * 2
    
    @classmethod
    def class_method(cls, name: str) -> 'SimpleClass':
        """A class method."""
        return cls(name)

class ComplexClass:
    """A more complex class with various method types."""
    
    def __init__(self, data: Dict[str, any]):
        self.data = data
        self._private_var = "private"
    
    def public_method(self, key: str) -> any:
        """Public method to get data."""
        return self.data.get(key)
    
    def _private_method(self) -> str:
        """Private method (should still be tested)."""
        return self._private_var
    
    async def async_method(self, timeout: float = 5.0) -> bool:
        """Async method in a class."""
        import asyncio
        try:
            await asyncio.wait_for(asyncio.sleep(0.1), timeout=timeout)
            return True
        except asyncio.TimeoutError:
            return False
    
    def method_with_args_kwargs(self, *args, **kwargs) -> Dict:
        """Method with *args and **kwargs."""
        return {
            'args': args,
            'kwargs': kwargs,
            'count': len(args) + len(kwargs)
        }

def function_using_global() -> str:
    """Function that uses global variables."""
    return f"{DEFAULT_MESSAGE} (retries: {MAX_RETRIES})"

def function_with_file_operations(filename: str = "test.txt") -> bool:
    """Function that performs file operations."""
    try:
        with open(filename, 'w') as f:
            f.write("Test content")
        os.remove(filename)
        return True
    except Exception:
        return False

if __name__ == "__main__":
    # Example usage
    print(simple_function("World"))
    
    obj = SimpleClass("Test")
    print(obj.get_name())
    
    complex_obj = ComplexClass({"key": "value"})
    print(complex_obj.public_method("key")) 