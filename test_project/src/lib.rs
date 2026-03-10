pub fn buggy_function() {
    let a = 10;
    let b: &str = 5; // Type mismatch error
    println!("{}", c); // Undefined variable error
    let _unused_var = 123; // Unused variable warning
} 