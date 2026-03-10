// src/main.rs

//! A Tic Tac Toe game in Rust.
//!
//! This is the main entry point which utilizes the game logic and board utilities
//! provided in the modules:
//!   - modules::game_utils for checking win conditions
//!   - modules::board_utils for board initialization, display, move validation, etc.

use std::io::{self, Write};

use modules::board_utils::Board;
use modules::game_utils::check_win;

/// Bring in the modules from the "modules" directory.
mod modules {
    pub mod board_utils;
    pub mod game_utils;
}

fn main() {
    // Create a new Tic Tac Toe board and initialize it.
    let mut board = Board::new();
    board.initialize(); // Sets all positions to ' ' (empty)

    let mut current_player = 'X';

    println!("Welcome to Tic Tac Toe!");
    println!("Player 1: X");
    println!("Player 2: O");
    println!();

    // Allocate the input buffer once outside the loop.
    let mut input = String::new();

    loop {
        board.display();

        println!("Player {current_player}'s turn");
        print!("Enter row (1-3) and column (1-3): ");
        io::stdout().flush().expect("Failed to flush stdout");

        // Clear the input buffer at the beginning of each loop iteration.
        input.clear();
        if let Err(err) = io::stdin().read_line(&mut input) {
            eprintln!("Error reading input: {err}");
            continue;
        }

        let tokens: Vec<&str> = input.split_whitespace().collect();
        if tokens.len() < 2 {
            println!("Please enter both row and column numbers.");
            continue;
        }

        let row: usize = match tokens[0].parse() {
            Ok(num) => num,
            Err(_) => {
                println!("Invalid input. Please enter valid numbers.");
                continue;
            }
        };

        let col: usize = match tokens[1].parse() {
            Ok(num) => num,
            Err(_) => {
                println!("Invalid input. Please enter valid numbers.");
                continue;
            }
        };

        // Validate that the entered row and column are within the expected range.
        if !(1..=3).contains(&row) || !(1..=3).contains(&col) {
            println!("Row and column must be between 1 and 3.");
            continue;
        }
        // Adjust for 0-based indexing.
        let row_index = row - 1;
        let col_index = col - 1;

        // Check if the move is valid.
        if !board.is_valid_move(row_index, col_index) {
            println!("Invalid move! Try again.");
            continue;
        }

        // Make the move. If an error occurs, show the error and continue.
        if let Err(e) = board.make_move(row_index, col_index, current_player) {
            println!("Error making move: {e:?}");
            continue;
        }

        // Check for a win.
        // (Assumes that the Board struct exposes its internal grid for inspection.)
        if check_win(&board.grid, current_player) {
            board.display();
            println!("Player {current_player} wins!");
            break;
        }
        // Check for a draw.
        else if board.is_full() {
            board.display();
            println!("It's a draw!");
            break;
        }

        // Switch player for the next turn.
        current_player = if current_player == 'X' { 'O' } else { 'X' };
    }
}