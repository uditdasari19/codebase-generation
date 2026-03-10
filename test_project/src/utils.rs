pub fn util_error() {
    let arr = [1, 2, 3];
    let x = arr[10]; // Out of bounds warning (may not be caught statically)
    let y: bool = "not a bool"; // Type mismatch error
} 