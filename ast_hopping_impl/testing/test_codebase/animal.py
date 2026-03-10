"""animal.py

Core abstractions describing an *animal* used across the project.

The module purposefully keeps the implementation minimal – it only stores the
animal's ``name`` and ``age`` – while delegating all species–specific behaviour
such as :py:meth:`Animal.speak` to concrete sub-classes.  The class is realised
as a :pymod:`dataclasses`‐based data container so that common dunder methods
(``__init__``, ``__eq__`` …) are provided automatically.

Example
-------
>>> from animal import Animal
>>> class Dog(Animal):
...     def speak(self) -> str:
...         return "woof!"
>>> Dog("Fido", age=5).speak()
'woof!'
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import List

__all__: List[str] = ["Animal"]


class Animal(ABC):
    """A minimal abstract base class representing an animal.

    Attributes
    ----------
    name:
        Human-readable name of the animal.
    age:
        Age of the animal in years.
    """

    def __init__(self, name: str, age: int) -> None:
        """Create a new :class:`Animal` instance.

        Parameters
        ----------
        name:
            The name of the animal.
        age:
            The age of the animal in years.
        """
        self.name: str = name
        self.age: int = age

    # ------------------------------------------------------------------#
    # Public API                                                        #
    # ------------------------------------------------------------------#
    @abstractmethod
    def speak(self) -> str:  # pragma: no cover – implemented by sub-classes
        """Return the sound produced by the animal.

        Sub-classes *must* provide a concrete implementation.
        """

    # ------------------------------------------------------------------#
    # Dunder methods                                                    #
    # ------------------------------------------------------------------#
    def __str__(self) -> str:  # noqa: DunderStr
        return f"{self.name} ({self.__class__.__name__}, age={self.age})"

    def __repr__(self) -> str:  # noqa: D401, DunderStr
        return f"{self.__class__.__name__}(name={self.name!r}, age={self.age})"