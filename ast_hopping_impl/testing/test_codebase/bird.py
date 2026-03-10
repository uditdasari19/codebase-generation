"""Bird module providing the Bird class, a concrete implementation of Animal.

The :class:`Bird` class overrides the :py:meth:`module.animal.Animal.speak`
method to return the characteristic sound made by birds – ``"Chirp"``.  In
addition, it exposes a convenience :pymeth:`fly` method.
"""

from __future__ import annotations

from module.animal import Animal

__all__: list[str] = ["Bird"]


class Bird(Animal):
    """A representation of a generic bird (`Aves`)."""

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def speak(self) -> str:  # type: ignore[override]
        """Return the typical sound made by a bird ("Chirp")."""
        return "Chirp"

    def fly(self) -> str:
        """Simulate the bird flying."""
        return "Flap flap!"