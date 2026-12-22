# stogir-lox

Lox (from *Crafting Interpreters*), compiled as it runs. It is clox, ported to Coil, with its
interpreter taken out: every function is compiled when it is first called, and compiled again, better,
once it has been used enough.

It is also the full example of a language on native-backend's reusable JIT layer (`jit/` there, see its
README): tiers, stack maps, entering better code in the middle of a loop, leaving it after a wrong guess,
and stack traces through functions put in place of calls all come from that. What is here is what is
Lox's own.

    coil build src/main.coil --release -o build/lox
    build/lox program.lox
    python3 tests/run.py build/lox          # the official 246 tests
    python3 tests/fuzz.py CLOX 0 1000       # random programs against the C clox

- `src/lox.coil`: scanner, bytecode compiler, objects and collector, as clox has them, but that an
  instance has a shape and an array of fields, and a global is a cell.
- `src/runtime.coil`: what compiled code calls, what is noted of each instruction as it runs, and errors.
- `src/jit.coil`: bytecode to CIR, for both tiers.
- `src/main.coil`: the command.
- `bench/`: the official benchmarks. Several do nothing with what they compute, so that a compiler may
  leave most of it out. `bench/programs/` has some whose output takes all their work.

## What better code does

It is made from what first code saw: which closure a call called, which shapes the objects had, whether
both sides of a `+` were numbers, which way branches went. It puts small functions in place of calls,
reads fields by their place, keeps numbers in floating-point registers, over loops too, and goes on in
first code where something else turns up. Errors are first code's alone.

For looking into it: `LOX_USES=n` (how much use is worth better code), `LOX_WAIT=1` (make it while the
program waits), `LOX_SHOW=1` (write the CIR), `LOX_COUNTS=1` (how much was compiled and left), and
`CLOX_GC_STRESS=1` (collect whenever anything is made).

## Against clox

Seconds on an Apple Silicon Mac, best of several, whole process; clox is the book's C, `clang -O3`.

| `bench/programs` | clox | stogir-lox | times faster |
|---|--:|--:|--:|
| closures | 0.99 | 0.12 | 8.2 |
| mandelbrot | 1.14 | 0.05 | 23 |
| nbody | 1.22 | 0.05 | 24 |
| queens | 0.60 | 0.04 | 14 |
| shapes | 1.06 | 0.07 | 14 |
| sort | 1.38 | 0.14 | 9.6 |
| strings | 0.54 | 0.34 | 1.6 |

`strings` is nearly all in the runtime: joining, hashing and finding equal ones.
