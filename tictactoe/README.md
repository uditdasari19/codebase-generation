# Tic Tac Toe Game

A simple command-line implementation of the classic Tic Tac Toe game in C.

## Directory Structure

```
tictactoe/
├── main.c           # Main game logic
├── Makefile         # Build configuration
├── README.md        # This file
└── utils/           # Utility functions
    ├── board_utils.c
    ├── board_utils.h
    ├── game_utils.c
    └── game_utils.h
```

## How to Compile

To compile the game, simply run:

```bash
make
```

This will create an executable named `tictactoe`.

## How to Play

1. Run the game:
   ```bash
   ./tictactoe
   ```

2. The game is played on a 3x3 grid.
3. Players take turns placing their mark (X or O) on the grid.
4. To make a move, enter the row and column numbers (1-3) when prompted.
5. The first player to get three of their marks in a row (horizontally, vertically, or diagonally) wins.
6. If all spaces are filled and no player has won, the game is a draw.

## Cleaning Up

To remove compiled files, run:

```bash
make clean
``` 