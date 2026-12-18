---
title: Welcome to the safer-rust blog
summary: Read about our work on RAPx, the Rust Project Goals we follow, and what we learn from reviewing the Rust ecosystem.
topic: site
---

## RAPx

We’ll document how we use RAPx to verify the Rust standard library. Starting with a specific API and its safety contract, we’ll describe what we checked, what the analysis assumes, and which code paths the results cover. Progress updates will also explain where the analysis falls short and what we’re working on next.

[RAPx repository](https://github.com/safer-rust/RAPx) · [Standard library verification repository](https://github.com/safer-rust/rapx-verify-rust-std)

## Rust Project Goals

We’ll follow the upstream goals that intersect with safer-rust’s work. We’ll explain the problems they address, how our work relates to them, and what has changed in discussion or implementation.

[Rust Project Goals](https://goals.rust-lang.org/)

## Rust Ecosystem

We’ll share observations from reviewing Rust crates. When we write about a publicly disclosed bug, we’ll explain which assumptions the code relied on, how those assumptions broke down, and how the fix restores them. We’ll link to public issues, patches, and regression tests where available.
