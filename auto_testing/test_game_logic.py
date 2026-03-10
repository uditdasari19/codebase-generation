import pytest
import sys
import os
from unittest.mock import MagicMock

# Add parent directory to path for importing target module
current_dir = os.path.dirname(__file__)
parent_dir = os.path.dirname(current_dir)
target_dir = os.path.join(parent_dir, 'tic-tac-python')
if target_dir not in sys.path:
    sys.path.insert(0, target_dir)
if parent_dir not in sys.path:
    sys.path.insert(0, parent_dir)

try:
    from game_logic import GameLogic
except ImportError as e:
    pytest.skip(
        f"Cannot import target module 'game_logic'. Error: {e}. "
        f"Expected module path: {target_dir}/game_logic.py. "
        f"This test verifies tic-tac-toe game logic functionality including "
        f"check_winner(), is_game_over(), and is_draw() static methods."
    )

@pytest.fixture
def mock_board_empty():
    """Create a mock board that represents an empty tic-tac-toe board."""
    board = MagicMock()
    board.get_cell.side_effect = lambda row, col: ' '
    board.is_full.return_value = False
    return board

@pytest.fixture
def mock_board_winner_row():
    """Create a mock board with a winner in the first row."""
    board = MagicMock()
    def get_cell_side_effect(row, col):
        if row == 0:
            return 'X'
        return ' '
    board.get_cell.side_effect = get_cell_side_effect
    board.is_full.return_value = False
    return board

@pytest.fixture
def mock_board_winner_col():
    """Create a mock board with a winner in the first column."""
    board = MagicMock()
    def get_cell_side_effect(row, col):
        if col == 0:
            return 'O'
        return ' '
    board.get_cell.side_effect = get_cell_side_effect
    board.is_full.return_value = False
    return board

@pytest.fixture
def mock_board_winner_diagonal():
    """Create a mock board with a winner on the main diagonal."""
    board = MagicMock()
    def get_cell_side_effect(row, col):
        if row == col:
            return 'X'
        return ' '
    board.get_cell.side_effect = get_cell_side_effect
    board.is_full.return_value = False
    return board

@pytest.fixture
def mock_board_winner_anti_diagonal():
    """Create a mock board with a winner on the anti-diagonal."""
    board = MagicMock()
    def get_cell_side_effect(row, col):
        if (row == 0 and col == 2) or (row == 1 and col == 1) or (row == 2 and col == 0):
            return 'O'
        return ' '
    board.get_cell.side_effect = get_cell_side_effect
    board.is_full.return_value = False
    return board

@pytest.fixture
def mock_board_full_no_winner():
    """Create a mock board that is full but has no winner (draw)."""
    board = MagicMock()
    def get_cell_side_effect(row, col):
        pattern = [
            ['X', 'O', 'X'],
            ['O', 'O', 'X'],
            ['O', 'X', 'O']
        ]
        return pattern[row][col]
    board.get_cell.side_effect = get_cell_side_effect
    board.is_full.return_value = True
    return board

@pytest.fixture
def mock_board_full_with_winner():
    """Create a mock board that is full and has a winner."""
    board = MagicMock()
    def get_cell_side_effect(row, col):
        pattern = [
            ['X', 'X', 'X'],
            ['O', 'O', 'X'],
            ['O', 'X', 'O']
        ]
        return pattern[row][col]
    board.get_cell.side_effect = get_cell_side_effect
    board.is_full.return_value = True
    return board

@pytest.fixture
def mock_board_partial():
    """Create a mock board with some moves but no winner."""
    board = MagicMock()
    def get_cell_side_effect(row, col):
        if row == 0 and col == 0:
            return 'X'
        elif row == 1 and col == 1:
            return 'O'
        return ' '
    board.get_cell.side_effect = get_cell_side_effect
    board.is_full.return_value = False
    return board

class TestGameLogic:
    """Test cases for GameLogic class."""
    
    def test_check_winner_no_winner_empty_board(self, mock_board_empty):
        """Test check_winner returns None for empty board."""
        result = GameLogic.check_winner(mock_board_empty)
        assert result is None
    
    def test_check_winner_row_winner_first_row(self, mock_board_winner_row):
        """Test check_winner returns winner for first row win."""
        result = GameLogic.check_winner(mock_board_winner_row)
        assert result == 'X'
    
    def test_check_winner_row_winner_all_rows(self):
        """Test check_winner for winners in all rows."""
        for row_num in range(3):
            board = MagicMock()
            def get_cell_side_effect(row, col):
                if row == row_num:
                    return 'X'
                return ' '
            board.get_cell.side_effect = get_cell_side_effect
            board.is_full.return_value = False
            
            result = GameLogic.check_winner(board)
            assert result == 'X', f"Failed to detect winner in row {row_num}"
    
    def test_check_winner_column_winner_first_col(self, mock_board_winner_col):
        """Test check_winner returns winner for first column win."""
        result = GameLogic.check_winner(mock_board_winner_col)
        assert result == 'O'
    
    def test_check_winner_column_winner_all_cols(self):
        """Test check_winner for winners in all columns."""
        for col_num in range(3):
            board = MagicMock()
            def get_cell_side_effect(row, col):
                if col == col_num:
                    return 'O'
                return ' '
            board.get_cell.side_effect = get_cell_side_effect
            board.is_full.return_value = False
            
            result = GameLogic.check_winner(board)
            assert result == 'O', f"Failed to detect winner in column {col_num}"
    
    def test_check_winner_diagonal_winner(self, mock_board_winner_diagonal):
        """Test check_winner returns winner for main diagonal win."""
        result = GameLogic.check_winner(mock_board_winner_diagonal)
        assert result == 'X'
    
    def test_check_winner_anti_diagonal_winner(self, mock_board_winner_anti_diagonal):
        """Test check_winner returns winner for anti-diagonal win."""
        result = GameLogic.check_winner(mock_board_winner_anti_diagonal)
        assert result == 'O'
    
    def test_check_winner_no_winner_full_board(self, mock_board_full_no_winner):
        """Test check_winner returns None for full board with no winner."""
        result = GameLogic.check_winner(mock_board_full_no_winner)
        assert result is None
    
    def test_check_winner_partial_board(self, mock_board_partial):
        """Test check_winner returns None for partial board with no winner."""
        result = GameLogic.check_winner(mock_board_partial)
        assert result is None
    
    def test_is_game_over_empty_board(self, mock_board_empty):
        """Test is_game_over returns False for empty board."""
        result = GameLogic.is_game_over(mock_board_empty)
        assert result is False
    
    def test_is_game_over_with_winner(self, mock_board_winner_row):
        """Test is_game_over returns True when there's a winner."""
        result = GameLogic.is_game_over(mock_board_winner_row)
        assert result is True
    
    def test_is_game_over_full_board_no_winner(self, mock_board_full_no_winner):
        """Test is_game_over returns True for full board (draw)."""
        result = GameLogic.is_game_over(mock_board_full_no_winner)
        assert result is True
    
    def test_is_game_over_full_board_with_winner(self, mock_board_full_with_winner):
        """Test is_game_over returns True for full board with winner."""
        result = GameLogic.is_game_over(mock_board_full_with_winner)
        assert result is True
    
    def test_is_game_over_partial_board(self, mock_board_partial):
        """Test is_game_over returns False for partial board with no winner."""
        result = GameLogic.is_game_over(mock_board_partial)
        assert result is False
    
    def test_is_draw_empty_board(self, mock_board_empty):
        """Test is_draw returns False for empty board."""
        result = GameLogic.is_draw(mock_board_empty)
        assert result is False
    
    def test_is_draw_with_winner(self, mock_board_winner_row):
        """Test is_draw returns False when there's a winner."""
        result = GameLogic.is_draw(mock_board_winner_row)
        assert result is False
    
    def test_is_draw_full_board_no_winner(self, mock_board_full_no_winner):
        """Test is_draw returns True for full board with no winner."""
        result = GameLogic.is_draw(mock_board_full_no_winner)
        assert result is True
    
    def test_is_draw_full_board_with_winner(self, mock_board_full_with_winner):
        """Test is_draw returns False for full board with winner."""
        result = GameLogic.is_draw(mock_board_full_with_winner)
        assert result is False
    
    def test_is_draw_partial_board(self, mock_board_partial):
        """Test is_draw returns False for partial board."""
        result = GameLogic.is_draw(mock_board_partial)
        assert result is False

def test_gamelogic_class_exists():
    """Test that GameLogic class can be instantiated."""
    game_logic = GameLogic()
    assert game_logic is not None
    assert isinstance(game_logic, GameLogic)

def test_static_methods_callable():
    """Test that all static methods are callable directly from class."""
    mock_board = MagicMock()
    mock_board.get_cell.return_value = ' '
    mock_board.is_full.return_value = False
    
    assert callable(GameLogic.check_winner)
    assert callable(GameLogic.is_game_over)
    assert callable(GameLogic.is_draw)
    
    GameLogic.check_winner(mock_board)
    GameLogic.is_game_over(mock_board)
    GameLogic.is_draw(mock_board)

def test_check_winner_with_none_board():
    """Test check_winner raises appropriate error with None board."""
    with pytest.raises((AttributeError, TypeError)):
        GameLogic.check_winner(None)

def test_is_game_over_with_none_board():
    """Test is_game_over raises appropriate error with None board."""
    with pytest.raises((AttributeError, TypeError)):
        GameLogic.is_game_over(None)

def test_is_draw_with_none_board():
    """Test is_draw raises appropriate error with None board."""
    with pytest.raises((AttributeError, TypeError)):
        GameLogic.is_draw(None)

def test_check_winner_different_symbols():
    """Test check_winner works with different player symbols."""
    symbols = ['X', 'O', '1', '2', 'A', 'B']
    
    for symbol in symbols:
        board = MagicMock()
        def get_cell_side_effect(row, col):
            if row == 0:
                return symbol
            return ' '
        board.get_cell.side_effect = get_cell_side_effect
        board.is_full.return_value = False
        
        result = GameLogic.check_winner(board)
        assert result == symbol, f"Failed to detect winner with symbol '{symbol}'"

def test_methods_called_on_instance():
    """Test that static methods work when called on an instance."""
    game_logic = GameLogic()
    mock_board = MagicMock()
    mock_board.get_cell.return_value = ' '
    mock_board.is_full.return_value = False
    
    result1 = game_logic.check_winner(mock_board)
    result2 = game_logic.is_game_over(mock_board)
    result3 = game_logic.is_draw(mock_board)
    
    assert result1 is None
    assert result2 is False
    assert result3 is False

def test_board_method_calls():
    """Test that correct board methods are called with correct parameters."""
    mock_board = MagicMock()
    mock_board.get_cell.return_value = ' '
    mock_board.is_full.return_value = False
    
    GameLogic.check_winner(mock_board)
    
    # Verify get_cell was called for all positions
    expected_calls = []
    for row in range(3):
        for col in range(3):
            expected_calls.append((row, col))
    
    actual_calls = [call[0] for call in mock_board.get_cell.call_args_list]
    
    # Check that all necessary positions were checked
    for row in range(3):
        for col in range(3):
            assert (row, col) in actual_calls, f"get_cell({row}, {col}) was not called"

def test_is_game_over_calls_check_winner_and_is_full():
    """Test that is_game_over calls the appropriate methods."""
    mock_board = MagicMock()
    mock_board.get_cell.return_value = ' '
    mock_board.is_full.return_value = False
    
    GameLogic.is_game_over(mock_board)
    
    # Verify that get_cell was called (by check_winner)
    assert mock_board.get_cell.called
    # Verify that is_full was called
    assert mock_board.is_full.called

def test_is_draw_calls_check_winner_and_is_full():
    """Test that is_draw calls the appropriate methods."""
    mock_board = MagicMock()
    mock_board.get_cell.return_value = ' '
    mock_board.is_full.return_value = True
    
    GameLogic.is_draw(mock_board)
    
    # Verify that get_cell was called (by check_winner)
    assert mock_board.get_cell.called
    # Verify that is_full was called
    assert mock_board.is_full.called