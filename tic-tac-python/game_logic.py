class GameLogic:
    """Handles game logic for tic-tac-toe."""
    
    @staticmethod
    def check_winner(board):
        """Check if there's a winner on the board."""
        # Check rows
        for row in range(3):
            if (board.get_cell(row, 0) == board.get_cell(row, 1) == board.get_cell(row, 2) != ' '):
                return board.get_cell(row, 0)
        
        # Check columns
        for col in range(3):
            if (board.get_cell(0, col) == board.get_cell(1, col) == board.get_cell(2, col) != ' '):
                return board.get_cell(0, col)
        
        # Check diagonals
        if (board.get_cell(0, 0) == board.get_cell(1, 1) == board.get_cell(2, 2) != ' '):
            return board.get_cell(0, 0)
        
        if (board.get_cell(0, 2) == board.get_cell(1, 1) == board.get_cell(2, 0) != ' '):
            return board.get_cell(0, 2)
        
        return None
    
    @staticmethod
    def is_game_over(board):
        """Check if the game is over (winner or draw)."""
        return GameLogic.check_winner(board) is not None or board.is_full()
    
    @staticmethod
    def is_draw(board):
        """Check if the game is a draw."""
        return board.is_full() and GameLogic.check_winner(board) is None 