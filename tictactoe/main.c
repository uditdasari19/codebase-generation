#include <stdio.h>
#include <stdlib.h>
#include <stdbool.h>
#include "utils/game_utils.h"
#include "utils/board_utils.h"

int main() {
    char board[3][3];
    bool game_over = false;
    char current_player = 'X';

    // Initialize the board
    initialize_board(board);

    printf("Welcome to Tic Tac Toe!\n");
    printf("Player 1: X\nPlayer 2: O\n\n");

    while (!game_over) {
        // Display the current board
        display_board(board);

        // Get player move
        int row, col;
        printf("Player %c's turn\n", current_player);
        printf("Enter row (1-3) and column (1-3): ");
        scanf("%d %d", &row, &col);

        // Adjust for 0-based indexing
        row--;
        col--;

        // Check if move is valid
        if (is_valid_move(board, row, col)) {
            // Make the move
            make_move(board, row, col, current_player);

            // Check for win
            if (check_win(board, current_player)) {
                display_board(board);
                printf("Player %c wins!\n", current_player);
                game_over = true;
            }
            // Check for draw
            else if (is_board_full(board)) {
                display_board(board);
                printf("It's a draw!\n");
                game_over = true;
            }
            // Switch player
            else {
                current_player = (current_player == 'X') ? 'O' : 'X';
            }
        } else {
            printf("Invalid move! Try again.\n");
        }
    }

    return 0;
} 