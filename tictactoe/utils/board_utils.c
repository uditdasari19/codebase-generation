#include <stdio.h>
#include <stdbool.h>
#include "board_utils.h"

void initialize_board(char board[3][3]) {
    for (int i = 0; i < 3; i++) {
        for (int j = 0; j < 3; j++) {
            board[i][j] = ' ';
        }
    }
}

void display_board(char board[3][3]) {
    printf("\n");
    for (int i = 0; i < 3; i++) {
        printf(" %c | %c | %c \n", board[i][0], board[i][1], board[i][2]);
        if (i < 2) {
            printf("-----------\n");
        }
    }
    printf("\n");
}

bool is_valid_move(char board[3][3], int row, int col) {
    // Check if position is within bounds
    if (row < 0 || row > 2 || col < 0 || col > 2) {
        return false;
    }
    // Check if position is empty
    return board[row][col] == ' ';
}

void make_move(char board[3][3], int row, int col, char player) {
    board[row][col] = player;
}

bool is_board_full(char board[3][3]) {
    for (int i = 0; i < 3; i++) {
        for (int j = 0; j < 3; j++) {
            if (board[i][j] == ' ') {
                return false;
            }
        }
    }
    return true;
} 