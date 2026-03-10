#![feature(test)]
extern crate test;
use test::Bencher;

#[bench]
fn bench_add_numbers(b: &mut Bencher) {
    b.iter(|| {
        let mut sum = 0;
        for i in 0..1000 {
            sum += i;
        }
        sum
    });
}
