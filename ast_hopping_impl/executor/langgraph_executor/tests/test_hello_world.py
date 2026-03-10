"""Tests for hello_world module."""

import sys
from pathlib import Path

# Make sure the project root is on sys.path so that `import hello_world` works
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if PROJECT_ROOT.as_posix() not in sys.path:
    sys.path.insert(0, PROJECT_ROOT.as_posix())

import hello_world  # pylint: disable=import-error


def test_default_output(capsys):
    """hello_world() should print the default greeting."""
    hello_world.hello_world()
    captured = capsys.readouterr()
    assert captured.out.strip() == "Hello, World!"


def test_custom_output(capsys):
    """hello_world() should print the custom greeting when provided."""
    message = "Hi there!"
    hello_world.hello_world(message)
    captured = capsys.readouterr()
    assert captured.out.strip() == message
