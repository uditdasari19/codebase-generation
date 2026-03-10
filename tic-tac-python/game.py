from board import Board
from player import Player
from game_logic import GameLogic


class Game:
    """Main game class that orchestrates the tic-tac-toe game."""
    
    def __init__(self):
        """Initialize the game with board and players."""
        self.board = Board()
        self.player1 = None
        self.player2 = None
        self.current_player = None
    
    def setup_players(self):
        """Set up the two players."""
        print("=== Tic-Tac-Toe Game Setup ===")
        name1 = input("Enter name for Player 1 (X): ").strip() or "Player 1"
        name2 = input("Enter name for Player 2 (O): ").strip() or "Player 2"
        
        self.player1 = Player(name1, 'X')
        self.player2 = Player(name2, 'O')
        self.current_player = self.player1
        
        print(f"\n{self.player1.name} will play as X")
        print(f"{self.player2.name} will play as O")
        print(f"{self.player1.name} goes first!\n")
    
    def switch_player(self):
        """Switch to the other player."""
        self.current_player = self.player2 if self.current_player == self.player1 else self.player1
    
    def play_turn(self):
        """Play a single turn."""
        self.board.display()
        
        while True:
            row, col = self.current_player.get_move()
            
            # Handle game interruption
            if row is None and col is None:
                return False
            
            if self.board.make_move(row, col, self.current_player.symbol):
                break
            else:
                print("Invalid move! Try again.")
        
        return True
    
    def play_game(self):
        """Play a complete game."""
        while not GameLogic.is_game_over(self.board):
            if not self.play_turn():
                return None  # Game was interrupted
            
            winner = GameLogic.check_winner(self.board)
            if winner:
                self.board.display()
                winner_player = self.player1 if winner == self.player1.symbol else self.player2
                winner_player.add_win()
                print(f"🎉 {winner_player.name} wins!")
                return winner_player
            
            self.switch_player()
        
        # If we get here, it's a draw
        self.board.display()
        print("🤝 It's a draw!")
        return None
    
    def show_stats(self):
        """Display game statistics."""
        print("\n=== Game Statistics ===")
        print(self.player1)
        print(self.player2)
        print()
    
    def play_again(self):
        """Ask if players want to play again."""
        while True:
            choice = input("Do you want to play again? (y/n): ").lower().strip()
            if choice in ['y', 'yes']:
                return True
            elif choice in ['n', 'no']:
                return False
            else:
                print("Please enter 'y' for yes or 'n' for no.")
    
    def run(self):
        """Run the complete game session."""
        print("🎮 Welcome to Tic-Tac-Toe! 🎮")
        self.setup_players()
        
        while True:
            self.board.reset()
            self.current_player = self.player1  # Player 1 always starts
            
            winner = self.play_game()
            self.show_stats()
            
            if not self.play_again():
                break
        
        print("Thanks for playing! 👋") 