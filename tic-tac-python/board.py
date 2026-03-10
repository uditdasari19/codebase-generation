class Board:
    """Represents the tic-tac-toe game board."""
    
    def __init__(self):
        """Initialize an empty 3x3 board."""
        self.board = [[' ' for _ in range(3)] for _ in range(3)]
    
    def display(self):
        """Display the current board state."""
        print("\n   0   1   2")
        for i in range(3):
            print(f"{i}  {self.board[i][0]} | {self.board[i][1]} | {self.board[i][2]}")
            if i < 2:
                print("  -----------")
        print()
    
    def is_valid_move(self, row, col):
        """Check if a move is valid (within bounds and cell is empty)."""
        return (0 <= row < 3 and 
                0 <= col < 3 and 
                self.board[row][col] == ' ')
    
    def make_move(self, row, col, player):
        """Make a move on the board."""
        if self.is_valid_move(row, col):
            self.board[row][col] = player
            return True
        return False
    
    def is_full(self):
        """Check if the board is full."""
        for row in self.board:
            if ' ' in row:
                return False
        return True
    
    def reset(self):
        """Reset the board to empty state."""
        self.board = [[' ' for _ in range(3)] for _ in range(3)]
    
    def get_cell(self, row, col):
        """Get the value of a specific cell."""
        return self.board[row][col] 