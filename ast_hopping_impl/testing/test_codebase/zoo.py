"""zoo.py
"""

from __future__ import annotations

from typing import List

from animal import Animal

__all__ = ["Zoo"]


class Zoo:
    """A collection that holds :class:`animal.Animal` instances."""

    def __init__(self) -> None:
        # Keep a typed list so that static analysers can help.
        self.animals: List[Animal] = []

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------
    def add_animal(self, animal: Animal) -> None:
        """Add *animal* to the zoo."""
        self.animals.append(animal)

    def remove_animal(self, animal: Animal) -> None:
        """Remove *animal* from the zoo.

        Raises
        ------
        ValueError
            If *animal* is not currently part of the zoo.
        """
        self.animals.remove(animal)

    def list_animals(self) -> List[Animal]:
        """Return a shallow copy of the current animal list."""
        return list(self.animals)

    def make_noise(self) -> List[str]:
        """Return the sounds made by all animals in the zoo."""
        return [animal.make_sound() for animal in self.animals]

    # ------------------------------------------------------------------
    # Dunder helpers
    # ------------------------------------------------------------------
    def __repr__(self) -> str:  # pragma: no cover – convenience only
        return f"{self.__class__.__name__}({self.animals!r})"


if __name__ == "__main__":
    # The following code is only executed when the module is run directly
    # and serves as a tiny self-test / usage example.
    from bird import Bird
    from cat import Cat
    from dog import Dog

    zoo = Zoo()
    zoo.add_animal(Dog())
    zoo.add_animal(Cat())
    zoo.add_animal(Bird())

    print("Animals in zoo:", zoo.list_animals())
    print("Zoo makes noise:", zoo.make_noise())

    # Remove the first animal and show that everything keeps working.
    zoo.remove_animal(zoo.list_animals()[0])
    print("After removal:", zoo.list_animals())
    print("New noises:", zoo.make_noise())