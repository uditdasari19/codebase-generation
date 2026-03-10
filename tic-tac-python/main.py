#!/usr/bin/env python3
"""
Tic-Tac-Toe Game
A simple command-line tic-tac-toe game for two players.

Usage: python main.py
"""

from game import Game


def main():
    """Main function to start the tic-tac-toe game."""
    try:
        game = Game()
        game.run()
    except KeyboardInterrupt:
        print("\n\nGame interrupted. Thanks for playing! 👋")
    except Exception as e:
        print(f"\nAn error occurred: {e}")
        print("Please try running the game again.")


if __name__ == "__main__":
    main() 