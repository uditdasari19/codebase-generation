//! This module provides utility functions for game logic,
//! specifically for determining win conditions in a Tic Tac Toe game.

/// A precomputed static array of winning position tuples.
/// Each sub-array contains three (row, column) indices that form a winning line.
static WINNING_COMBINATIONS: [[(usize, usize); 3]; 8] = [
    // Rows
    [(0, 0), (0, 1), (0, 2)],
    [(1, 0), (1, 1), (1, 2)],
    [(2, 0), (2, 1), (2, 2)],
    // Columns
    [(0, 0), (1, 0), (2, 0)],
    [(0, 1), (1, 1), (2, 1)],
    [(0, 2), (1, 2), (2, 2)],
    // Diagonals
    [(0, 0), (1, 1), (2, 2)],
    [(0, 2), (1, 1), (2, 0)],
];

/// Checks whether the given board contains a winning combination for the specified player.
///
/// # Arguments
///
/// * `board` - A reference to a 3x3 board represented as an array of arrays of characters.
/// * `player` - The character representing the player to check for a win.
///
/// # Returns
///
/// * `true` if the player has a winning configuration, otherwise `false`.
#[inline(always)]
pub fn check_win(board: &[[char; 3]; 3], player: char) -> bool {
    for combo in WINNING_COMBINATIONS.iter() {
        if combo.iter().all(|&(row, col)| board[row][col] == player) {
            return true;
        }
    }
    false
}

#[cfg(test)]
mod tests {
    use super::check_win;

    #[test]
    fn test_win_row() {
        let board = [
            ['X', 'X', 'X'],
            ['O', ' ', 'O'],
            [' ', ' ', ' '],
        ];
        assert!(check_win(&board, 'X'));
        assert!(!check_win(&board, 'O'));
    }

    #[test]
    fn test_win_column() {
        let board = [
            ['O', 'X', ' '],
            ['O', 'X', ' '],
            ['O', ' ', 'X'],
        ];
        assert!(check_win(&board, 'O'));
        assert!(!check_win(&board, 'X'));
    }

    #[test]
    fn test_win_diagonal() {
        let board = [
            ['X', 'O', ' '],
            ['O', 'X', 'O'],
            [' ', ' ', 'X'],
        ];
        assert!(check_win(&board, 'X'));
        assert!(!check_win(&board, 'O'));
    }

    #[test]
    fn test_win_antidiagonal() {
        let board = [
            [' ', 'O', 'X'],
            ['O', 'X', ' '],
            ['X', ' ', 'O'],
        ];
        assert!(check_win(&board, 'X'));
        assert!(!check_win(&board, 'O'));
    }

    #[test]
    fn test_no_win() {
        let board = [
            ['X', 'O', 'X'],
            ['O', 'X', 'O'],
            ['O', 'X', 'O'],
        ];
        // In this arbitrary board, no player wins despite many marks.
        assert!(!check_win(&board, 'X'));
        assert!(!check_win(&board, 'O'));
    }
}