#ifndef BOARD_UTILS_H
#define BOARD_UTILS_H

void initialize_board(char board[3][3]);
void display_board(char board[3][3]);
bool is_valid_move(char board[3][3], int row, int col);
void make_move(char board[3][3], int row, int col, char player);
bool is_board_full(char board[3][3]);

#endif 