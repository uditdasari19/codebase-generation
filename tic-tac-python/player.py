class Player:
    """Represents a player in the tic-tac-toe game."""
    
    def __init__(self, name, symbol):
        """Initialize a player with name and symbol (X or O)."""
        self.name = name
        self.symbol = symbol
        self.wins = 0
    
    def get_move(self):
        """Get move input from the player."""
        while True:
            try:
                move_input = input(f"{self.name} ({self.symbol}), enter your move (row,col): ")
                row, col = map(int, move_input.split(','))
                return row, col
            except ValueError:
                print("Invalid input! Please enter row,col (e.g., 1,2)")
            except KeyboardInterrupt:
                print("\nGame interrupted!")
                return None, None
    
    def add_win(self):
        """Increment the player's win count."""
        self.wins += 1
    
    def __str__(self):
        """String representation of the player."""
        return f"{self.name} ({self.symbol}) - Wins: {self.wins}"
