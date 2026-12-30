---
date: 2026-12-30
---

# Verifying Unsafe Rust with RAPx
## 1. Why Another Rust Verification Tool?
[RAPx](https://github.com/safer-rust/RAPx) is a Rust-native verification tool specifically designed for unsafe Rust.
It focuses on checking whether `unsafe` operations satisfy their safety contracts without attempting to prove the full functional correctness of the program.
Rust’s explicit separation of safe and `unsafe` code naturally establishes a boundary for safety verification.
RAPx therefore derives [safety obligations](https://arxiv.org/abs/2510.10410v3) from Rust’s mechanisms for propagating and encapsulating unsafety, using safety contracts that align with Rust’s existing safety documentation.
This approach makes verification a natural extension of Rust's safety design, rather than a separate process requiring developers to redefine safety specifications.

![A crab carries a RAPx lantern past Rust safety documentation toward a sound standard library.](./images/2026-12-rapx-verify/1.png)

## 2. What Does RAPx Verify?
RAPx focuses on three fundamental types of safety obligations:

- **Preconditions**: Whenever an `unsafe` API is called, its safety preconditions must be satisfied.
- **Invariants**: A data structure may rely on certain safety invariants to ensure its soundness. These invariants must be established during construction and preserved across method calls.
- **Postconditions**: An `unsafe trait` may impose safety guarantees on its implementations. Each implementation must satisfy the specified safety postconditions of its trait methods, allowing callers to rely on these guarantees without knowing the concrete implementation.

Together, these three types of safety obligations enable separation of concerns and compositional verification, allowing individual components to be verified independently against their safety contracts.

![A Rust crate with invariants for structs, preconditions for unsafe APIs, and postconditions for `unsafe trait` implementations.](./images/2026-12-rapx-verify/2.png)

## 3. Getting Started with RAPx
A doubly linked list is a classic example of a data structure that can be difficult to implement efficiently in safe Rust alone. Suppose our task is to verify a sample doubly linked list (see the [full example](https://github.com/safer-rust/RAPx/blob/main/rapx/tests/verify_cases/linked_list_rawptr/src/lib.rs)). In this implementation, each node stores raw pointers to its neighbors, and dereferencing those pointers requires `unsafe` Rust.

### Step 1: Annotate the Type Invariants

The [safety-tags](https://github.com/safer-rust/safety-tags) project defines a set of reusable safety properties for writing Rust safety contracts. RAPx uses these properties, called *safety tags*, to express preconditions, type invariants, and postconditions.

For example, we annotate `Node<T>` with `#[rapx::invariant::any(...)]` for each of its two pointers, `prev` and `next`. Each pointer must either be null or satisfy all four tags in the second group (`Align`, `ValidPtr`, `Typed`, and `Owning`).

```rust
#[rapx::invariant::any(Null(prev), (Align(prev), ValidPtr(prev), Typed(prev), Owning(prev)))]
#[rapx::invariant::any(Null(next), (Align(next), ValidPtr(next), Typed(next), Owning(next)))]
struct Node<T> {
    value: T,
    prev: *mut Node<T>,
    next: *mut Node<T>,
}
```

Similarly, we annotate `LinkedList<T>` with the same tags predefined by `safety-tags` for `head` and `tail`. We also use two custom tags, `Acyclic<T>` and `InverseLinks<T>`, to describe the structure of the list.

```rust
#[rapx::invariant::any(Null(head), (Align(head), ValidPtr(head), Typed(head), Owning(head)))]
#[rapx::invariant::any(Null(tail), (Align(tail), ValidPtr(tail), Typed(tail), Owning(tail)))]
#[rapx::invariant(Acyclic(head))]
#[rapx::invariant(InverseLinks(head, tail))]
struct LinkedList<T> {
    head: *mut Node<T>,
    tail: *mut Node<T>,
    _marker: PhantomData<Box<Node<T>>>,
}
```

These two tags are defined as follows. `Acyclic(head)` requires the chain of `next` pointers starting at `head` to be free of cycles. `InverseLinks(head, tail)` requires each `next` link to have a matching `prev` link in the opposite direction. In other words, following `prev` from `tail` visits the same nodes in reverse order without encountering a cycle.

```rust
safety_tags::tag!(Acyclic<T>(head: *mut Node<T>) -> bool {
    let mut seen = std::collections::HashSet::new();
    let mut current = head;
    while !current.is_null() {
        if !seen.insert(current) {
            return false;
        }
        current = unsafe { (*current).next };
    }
    true
});

safety_tags::tag!(InverseLinks<T>(head: *mut Node<T>, tail: *mut Node<T>) -> bool {
    let mut previous = std::ptr::null_mut();
    let mut current = head;
    while !current.is_null() {
        if unsafe { (*current).prev } != previous {
            return false;
        }
        previous = current;
        current = unsafe { (*current).next };
    }
    previous == tail
});
```

### Step 2: Specify the Safety Contracts of Unsafe Functions

When defining an `unsafe` function, use `#[rapx::requires(...)]` to specify what callers must guarantee. RAPx checks these preconditions at each call site. Without a contract, RAPx may report `UNKNOWN` because it cannot determine the caller's obligations.

The following sketch shows where to place the annotation on a user-defined function. In a real contract, supply the required safety tags inside `#[rapx::requires(...)]`.

```rust
#[rapx::requires(...)]
unsafe fn foo() {
    ...
}
```

To facilitate real-world adoption, the safety-tags project provides predefined safety contracts for many `unsafe` APIs in the Rust standard library. Users who call only these APIs and introduce no new `unsafe` APIs of their own do not need to write additional safety contracts.

### Step 3: Label the Verification Targets

We use `#[rapx::verify]` to designate `new` and `push_back` as verification targets. For `new`, RAPx needs to verify that the newly constructed list satisfies all declared type invariants. For `push_back`, RAPx assumes that these invariants hold upon entry and needs to verify that they are preserved after inserting a new node. Furthermore, `push_back` contains an `unsafe` block in which RAPx needs to verify that the raw pointer write `(*self.tail).next = node` is safe. RAPx checks this write against a built-in safety contract based on `safety-tags`.

```rust
impl<T> LinkedList<T> {
    #[rapx::verify]
    pub fn new() -> Self {
        LinkedList {
            head: std::ptr::null_mut(),
            tail: std::ptr::null_mut(),
            _marker: PhantomData,
        }
    }

    #[rapx::verify]
    pub fn push_back(&mut self, value: T) {
        let node = Box::into_raw(Box::new(Node {
            value,
            prev: self.tail,
            next: std::ptr::null_mut(),
        }));
        unsafe {
            if self.tail.is_null() {
                self.head = node;
                self.tail = node;
            } else {
                (*self.tail).next = node;
                self.tail = node;
            }
        }
    }
}
```

### Step 4: Run RAPx

```sh
cargo rapx verify --mode targeted
```

Targeted mode selects only the annotated methods. Here are all the checkpoints and paths RAPx reported for `new` and `push_back`, with the log prefixes removed.

```text
============================================================
[rapx::verify] function: LinkedList::<T>::new
============================================================
  --- invariants ---
      checkpoint bb2:
        path [0, 1, 2] | SOUND:
          ├── Acyclic | Proved
          ├── InverseLinks | Proved
          ├── any(Null(head), (Align(head), ValidPtr(head), Typed(head), Owning(head))) | Proved
          └── any(Null(tail), (Align(tail), ValidPtr(tail), Typed(tail), Owning(tail))) | Proved
  result: SOUND

============================================================
[rapx::verify] function: LinkedList::<T>::push_back
============================================================
  --- unsafe checkpoints ---
      unsafe checkpoint: bb6 -> raw-ptr-deref (#0)
        path [0, 1, 2, 3, 4, 6] | SOUND:
          ├── Allocated | Proved
          ├── InBound | Proved
          ├── Align | Proved
          └── [hazard] Writable | Proved
  --- invariants ---
      checkpoint bb9 [unwind]:
        path [0, 8*, 9*] | SOUND:
        path [0, 1, 9*] | SOUND:
        path [0, 1, 2, 9*] | SOUND:
        path [0, 1, 2, 3, 9*] | SOUND:
          ├── Acyclic | Proved
          ├── InverseLinks | Proved
          ├── any(Null(head), (Align(head), ValidPtr(head), Typed(head), Owning(head))) | Proved
          └── any(Null(tail), (Align(tail), ValidPtr(tail), Typed(tail), Owning(tail))) | Proved
      checkpoint bb7:
        path [0, 1, 2, 3, 4, 5, 7] | SOUND:
        path [0, 1, 2, 3, 4, 6, 7] | SOUND:
          ├── Acyclic | Proved
          ├── InverseLinks | Proved
          ├── any(Null(head), (Align(head), ValidPtr(head), Typed(head), Owning(head))) | Proved
          └── any(Null(tail), (Align(tail), ValidPtr(tail), Typed(tail), Owning(tail))) | Proved
  result: SOUND

[rapx::verify] Summary for linked_list_rawptr
  Targets: 2, SOUND: 2, LIKELY SOUND: 0, UNSOUND: 0, UNKNOWN: 0
  Assumed or unproved loop contracts: none
```

RAPx reports `SOUND` for both methods. It proved that `new` establishes the list invariants and that `push_back` preserves them while safely updating the previous tail’s `next` pointer when the list is nonempty.

## 4. Advanced Verification

If a verification target involves `unsafe` traits, loops, or recursive functions, additional annotations may be needed to achieve complete verification.

### 4.1 Unsafe Traits
If a verification target involves generic parameters bounded by an `unsafe trait`, the trait methods may need to specify their safety postconditions.
Without these guarantees, potentially unsound implementations could jeopardize the soundness of the caller.

For example, `Allocator` is an `unsafe trait` in the Rust standard library.
If its `allocate` method succeeds, the returned memory block must start at an address aligned to `layout.align()` and contain at least `layout.size()` bytes.

```rust
pub unsafe trait Allocator {
    #[rapx::ensures(Align(return.unwrap_if_ok(), layout.align()))]
    #[rapx::ensures(return.unwrap_if_ok().len() >= layout.size())]
    fn allocate(&self, layout: Layout) -> Result<NonNull<[u8]>, AllocError>;
}
```
By specifying safety postconditions at the trait level, RAPx can reason about generic method calls by assuming these postconditions always hold without knowing their concrete implementations. 
Each implementation can then be verified independently against the trait's safety contract, avoiding unnecessary monomorphization.

### 4.2 Loops
If a verification target contains loops, users may need to specify loop invariants to enable sound verification beyond a fixed number of iterations. 
A loop invariant describes the properties that must hold at the beginning of every iteration.

For example, consider the `Drop` implementation of our doubly linked list:
```rust
impl<T> Drop for LinkedList<T> {
    #[rapx::verify]
    fn drop(&mut self) {
        let mut current = self.head;
        unsafe {
            #[rapx::loops::invariant(Acyclic(current))]
            #[rapx::loops::invariant::any(
                Null(current),
                (Align(current), ValidPtr(current), Typed(current), Owning(current))
            )]
            while !current.is_null() {
                let next = (*current).next;
                drop(Box::from_raw(current));
                current = next;
            }
        }
    }
}
```

RAPx reports the following results for `drop`:

```text
============================================================
[rapx::verify] function: <LinkedList<T> as std::ops::Drop>::drop
============================================================
  --- unsafe checkpoints ---
      unsafe checkpoint: bb4 -> alloc::boxed::from_raw (#0)
        path [0, (1, 2, 4)] (loop induction at bb1) | SOUND:
          ├── Align | Proved
          ├── Allocated | Proved
          ├── Typed | Proved
          ├── Owning | Proved
          └── [hazard] Alias | Proved
      unsafe checkpoint: bb4 -> raw-ptr-deref (#1)
        path [0, (1, 2, 4)] (loop induction at bb1) | SOUND:
          ├── Allocated | Proved
          ├── InBound | Proved
          ├── Align | Proved
          └── Typed | Proved
  --- loop contracts ---
      loop header bb1:
        first entry, backedge | SOUND:
          ├── Acyclic | Proved
          └── any(Null(current), ...) | Proved
  loop contract proof: SOUND
  result: SOUND
```

In `[0, (1, 2, 4)]`, the parentheses mark the loop segment. RAPx uses induction at the loop header `bb1` to check the dereference and `Box::from_raw` across iterations. The `first entry` check establishes the invariant when the loop begins. The `backedge` check proves that it still holds when control returns to the header.

### 4.3 Recursive Functions
If a verification target involves recursive function calls, users may need to provide additional postconditions using `#[rapx::ensures(...)]`. 
RAPx verifies these postconditions by induction before using them as function summaries.
Consider a recursive implementation of the greatest common divisor, as used in slice alignment calculations in the Rust standard library:
```rust
#[rapx::ensures(return > 0 if a != 0)]
#[rapx::ensures(return > 0 if b != 0)]
#[rapx::ensures(a % return == 0 if a != 0)]
#[rapx::ensures(b % return == 0 if b != 0)]
const fn gcd(a: usize, b: usize) -> usize {
    if b != 0 {
        gcd(b, a % b)
    } else {
        a
    }
}
```

To improve usability, annotations can be omitted for certain simple loops and recursive functions. 
RAPx automatically infers loop invariants and recursive function postconditions by enumerating candidate properties and performing Houdini-style fixed-point iteration.
Nevertheless, explicit annotations are encouraged to make the intended properties clear.

## 5. How Does RAPx Verify?
At a high level, RAPx is built on a symbolic virtual machine (VM) that simulates the execution of Rust MIR.
Once a verification target is extracted, the corresponding proof obligations are identified. 

![RAPx verification pipeline from Rust MIR and safety contracts through symbolic execution and property checking to the verification report.](./images/2026-12-rapx-verify/rapx-framework.svg)

Before executing the target function, RAPx initializes the VM state by assuming that the arguments satisfy their type invariants and, if the function is `unsafe`, that its preconditions hold.

The symbolic execution is path-sensitive and context-sensitive by default. 
Before execution, RAPx extracts the execution paths of the target function and inlines function calls, except where loops, recursion or unsafe trait methods require special handling.
For loops and recursive functions, RAPx attempts to automatically infer and prove invariants or postconditions. 
If RAPx cannot prove these properties, it falls back to heuristic path enumeration, leading to incomplete verification.

When execution reaches a verification checkpoint, RAPx checks whether the required safety properties are guaranteed to hold. 
It employs two verification mechanisms:

- **Rule-based verification**: efficiently proves properties by directly examining the symbolic VM state.
- **Solver-based verification**: encodes the symbolic state, path constraints, and proof obligations into SMT formulas and uses Z3 to discharge the obligations.

RAPx reports one of four results for each verification target:

- **`SOUND`**: RAPx proved all required safety obligations for the target.
- **`LIKELY SOUND`**: All required safety checks passed on every explored path, but limits on verification coverage (e.g., path enumeration, loop unrolling, or monomorphization) prevented a complete proof.
- **`UNKNOWN`**: The check is inconclusive, typically due to unsupported MIR operations or a Z3 timeout.
- **`UNSOUND`**: At least one required safety check failed.

## 6. Limitations
The applicability of RAPx is still limited. 
For example, RAPx currently lacks support for verifying concurrent programs and certain specialized components. 
We expect its verification capabilities to expand as we apply RAPx to more real-world crates. 
The [verify-rust-std](https://model-checking.github.io/verify-rust-std/intro.html) challenges provide a good starting point, and we are actively working on them.

Finally, RAPx is still a young verification tool. Its performance may vary across different verification targets, and both false positives and false negatives may occur.
We welcome bug reports, feedback, and contributions from the community.

## References

Hui Xu. [A Trace-based Approach for Code Safety Analysis](https://arxiv.org/abs/2510.10410v3). *arXiv:2510.10410v3*, February 2026.
