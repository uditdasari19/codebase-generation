// src/main.rs

//! A simple Rust program that demonstrates basic features,
//! translated from a C program.

/// The `demo` module contains functions for displaying values and
/// performing a simple calculation.
mod demo {
    //! Demonstration of basic Rust features.
    //!
    //! This module includes functions to display variables and compute
    //! the sum of numbers from 1 to 10.

    /// Displays the provided variables.
    ///
    /// # Arguments
    ///
    /// * `number` - An integer value.
    /// * `pi` - A floating-point value.
    /// * `letter` - A character.
    pub fn display_variables(number: i32, pi: f32, letter: char) {
        println!("Integer: {}", number);
        println!("Float: {:.2}", pi);
        println!("Character: {}", letter);
    }

    /// Computes the sum of numbers from 1 to 10.
    ///
    /// # Returns
    ///
    /// The sum as an `i32`.
    pub fn compute_sum() -> i32 {
        (1..=10).sum()
    }

    /// Runs the demonstration:
    /// - Prints a welcome message
    /// - Displays variable values
    /// - Performs a simple calculation (sum of numbers 1 to 10)
    pub fn run() {
        println!("Hello, World!");

        // Declare and initialize variables
        let number = 42;
        let pi = 3.14159;
        let letter = 'A';

        // Display variable values
        display_variables(number, pi, letter);

        // Calculate and display the sum of numbers 1 to 10
        let sum = compute_sum();
        println!("Sum of numbers 1 to 10: {}", sum);
    }
}

/// The main entry point of the program.
fn main() {
    demo::run();
}