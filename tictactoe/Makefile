CC = gcc
CFLAGS = -Wall -Wextra -g
SRC_DIR = .
UTILS_DIR = utils
OBJ_DIR = obj

SRCS = $(SRC_DIR)/main.c \
       $(UTILS_DIR)/board_utils.c \
       $(UTILS_DIR)/game_utils.c

OBJS = $(SRCS:$(SRC_DIR)/%.c=$(OBJ_DIR)/%.o)

TARGET = tictactoe

.PHONY: all clean

all: $(TARGET)

$(TARGET): $(OBJS)
	$(CC) $(CFLAGS) -o $@ $^

$(OBJ_DIR)/%.o: $(SRC_DIR)/%.c
	@mkdir -p $(OBJ_DIR)/$(UTILS_DIR)
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -rf $(OBJ_DIR) $(TARGET) 