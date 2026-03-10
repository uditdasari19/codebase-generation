# Tic-Tac-Toe Python Game

A simple command-line tic-tac-toe game for two players, built with Python using object-oriented programming principles.

## Features

- 🎮 Two-player gameplay
- 📊 Win tracking and statistics
- 🔄 Play multiple rounds
- ✅ Input validation
- 🎨 Clean, readable board display
- 🛡️ Error handling and graceful interruption

## File Structure

```
tic-tac-python/
├── main.py          # Entry point to run the game
├── game.py          # Main game orchestration class
├── board.py         # Board representation and management
├── player.py        # Player class with input handling
├── game_logic.py    # Win condition checking and game logic
└── README.md        # This file
```

## How to Play

1. **Run the game:**
   ```bash
   python main.py
   ```

2. **Setup:**
   - Enter names for Player 1 (X) and Player 2 (O)
   - Player 1 always goes first

3. **Making moves:**
   - Enter your move as `row,col` (e.g., `1,2`)
   - Board positions are numbered 0-2 for both rows and columns
   - The board layout looks like this:
     ```
        0   1   2
     0    |   |  
       -----------
     1    |   |  
       -----------
     2    |   |  
     ```

4. **Winning:**
   - Get three of your symbols in a row (horizontal, vertical, or diagonal)
   - The game tracks wins for each player across multiple rounds

5. **Continue playing:**
   - After each game, choose whether to play again
   - Statistics are displayed after each round

## Example Gameplay

```
🎮 Welcome to Tic-Tac-Toe! 🎮
=== Tic-Tac-Toe Game Setup ===
Enter name for Player 1 (X): Alice
Enter name for Player 2 (O): Bob

Alice will play as X
Bob will play as O
Alice goes first!

   0   1   2
0    |   |  
  -----------
1    |   |  
  -----------
2    |   |  

Alice (X), enter your move (row,col): 1,1

   0   1   2
0    |   |  
  -----------
1    | X |  
  -----------
2    |   |  

Bob (O), enter your move (row,col): 0,0
...
```

## Classes Overview

- **Board**: Manages the 3x3 game board, validates moves, and displays the current state
- **Player**: Represents a player with name, symbol, and win count
- **GameLogic**: Contains static methods for checking win conditions and game state
- **Game**: Orchestrates the entire game flow, handles player turns, and manages game sessions

## Requirements

- Python 3.6 or higher
- No external dependencies required

## Error Handling

The game includes robust error handling for:
- Invalid input formats
- Out-of-bounds moves
- Occupied cell attempts
- Keyboard interruption (Ctrl+C)
- Unexpected errors

## Contributing

Feel free to fork this project and submit pull requests for improvements such as:
- AI opponent
- GUI interface
- Network multiplayer
- Different board sizes
- Game replay functionality

## License

This project is open source and available under the MIT License. 