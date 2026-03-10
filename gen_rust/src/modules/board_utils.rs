/*!
Module for board utilities for a Tic Tac Toe game.
This module provides a Board struct along with methods to initialize,
display, validate moves, make moves, and check if the board is full.
*/

/// Represents errors that can occur when operating on the board.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BoardError {
    /// The specified position is out of bounds.
    OutOfBounds,
    /// The specified cell is already occupied.
    CellOccupied,
}

/// A Tic Tac Toe board.
#[derive(Clone, Debug)]
pub struct Board {
    // Made the grid field public so that it can be accessed from main.rs.
    pub grid: [[char; 3]; 3],
}

impl Board {
    /// Creates a new board with all cells initialized to a space character.
    ///
    /// # Examples
    ///
    ///     let board = Board::new();
    ///
    pub fn new() -> Self {
        Self {
            grid: [[' '; 3]; 3],
        }
    }

    /// Resets the board by setting every cell to a space character.
    ///
    /// This is analogous to the C function `initialize_board`.
    ///
    /// # Examples
    ///
    ///     let mut board = Board::new();
    ///     board.initialize();
    ///
    pub fn initialize(&mut self) {
        // Direct assignment to reset all cells in the board.
        self.grid = [[' '; 3]; 3];
    }

    /// Displays the board on the standard output.
    ///
    /// This function prints the current state of the board formatted like:
    ///
    ///      X |   | O
    ///     -----------
    ///        | X |  
    ///     -----------
    ///        |   | O
    ///
    /// This mirrors the behavior of the C function `display_board`.
    pub fn display(&self) {
        println!();
        for (i, row) in self.grid.iter().enumerate() {
            println!(" {} | {} | {} ", row[0], row[1], row[2]);
            if i < 2 {
                println!("-----------");
            }
        }
        println!();
    }

    /// Checks if the move at the given row and column is valid.
    ///
    /// A move is valid if:
    /// - The row and column indices are within the bounds of the board.
    /// - The target cell is empty (i.e. contains a space character).
    ///
    /// This is equivalent to the C function `is_valid_move`.
    ///
    /// # Examples
    ///
    ///     let board = Board::new();
    ///     assert!(board.is_valid_move(0, 0));
    ///
    pub fn is_valid_move(&self, row: usize, col: usize) -> bool {
        if row >= self.grid.len() || col >= self.grid[0].len() {
            return false;
        }
        self.grid[row][col] == ' '
    }

    /// Places the player's mark at the specified position on the board.
    ///
    /// If the move is invalid because it is out-of-bounds or the cell is already occupied,
    /// an appropriate `BoardError` is returned.
    ///
    /// This method corresponds to the C function `make_move`.
    ///
    /// # Errors
    ///
    /// * `BoardError::OutOfBounds` - if the given row or column is outside the board boundaries.
    /// * `BoardError::CellOccupied` - if the specified cell is not empty.
    ///
    /// # Examples
    ///
    ///     let mut board = Board::new();
    ///     board.make_move(0, 0, 'X').expect("Move should be valid");
    ///
    pub fn make_move(&mut self, row: usize, col: usize, player: char) -> Result<(), BoardError> {
        if row >= self.grid.len() || col >= self.grid[0].len() {
            return Err(BoardError::OutOfBounds);
        }
        if self.grid[row][col] != ' ' {
            return Err(BoardError::CellOccupied);
        }
        self.grid[row][col] = player;
        Ok(())
    }

    /// Checks if the board is full (i.e., all cells are occupied).
    ///
    /// This is analogous to the C function `is_board_full`.
    ///
    /// # Examples
    ///
    ///     let board = Board::new();
    ///     assert!(!board.is_full());
    ///
    pub fn is_full(&self) -> bool {
        self.grid.iter().all(|row| row.iter().all(|&cell| cell != ' '))
    }
}