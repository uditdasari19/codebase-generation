#include <stdio.h>

/**
 * A simple C program that demonstrates basic C features
 */
int main() {
    // Print a welcome message
    printf("Hello, World!\n");
    
    // Declare and initialize variables
    int number = 42;
    float pi = 3.14159;
    char letter = 'A';
    
    // Display variable values
    printf("Integer: %d\n", number);
    printf("Float: %.2f\n", pi);
    printf("Character: %c\n", letter);
    
    // Simple calculation
    int sum = 0;
    for (int i = 1; i <= 10; i++) {
        sum += i;
    }
    printf("Sum of numbers 1 to 10: %d\n", sum);
    
    return 0;
}
