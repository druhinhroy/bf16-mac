# BF16 MAC — Design Specification

This document is the contract. The RTL, the golden model, and the testbench all have to
agree with what's written here. If you change your mind about something, change it here
first, then propagate.

---

## 1. Number formats

### BF16 (inputs A, B)

```
 15 14        7 6         0
+--+-----------+-----------+
|S |  exp[7:0] | mant[6:0] |
+--+-----------+-----------+
```

- Exponent bias: 127
- Normal numbers: value = (-1)^S x 1.mant x 2^(exp-127), for exp in [1, 254]
- exp = 0, mant = 0: zero (signed)
- exp = 0, mant != 0: denormal
- exp = 255, mant = 0: infinity (signed)
- exp = 255, mant != 0: NaN

BF16 is bit-for-bit the top half of an FP32. Converting BF16 -> FP32 is a left shift by
16 with zero fill. This is why the format exists and why it is cheap.

### FP32 (input C, output Y)

Standard IEEE 754 binary32. 1 sign, 8 exponent (bias 127), 23 mantissa.

## 2. Numeric behaviour

| Decision | Choice | Rationale |
|---|---|---|
| Rounding mode | Round to nearest, ties to even (RNE) | IEEE default; what every reference implementation does |
| Denormal inputs | Flush to zero (FTZ) | Standard in AI accelerators; denormal handling costs real area for negligible benefit here |
| Denormal results | Flush to zero | Same |
| NaN output | Canonical quiet NaN `0x7FC00000` | Simplest defensible behaviour; document it rather than propagate payloads |
| Exception flags | Not implemented | Out of scope; note as a limitation |

**Write down whichever of these you change.** A recruiter asking "what rounding mode?"
and getting a confident, reasoned answer is worth more than the RTL itself.

### Special-case table

Fill this out completely before writing any RTL. It is the thing that catches bugs.

| A | B | C | Y |
|---|---|---|---|
| NaN | any | any | qNaN |
| any | NaN | any | qNaN |
| any | any | NaN | qNaN |
| 0 | Inf | any | qNaN (invalid) |
| Inf | 0 | any | qNaN (invalid) |
| Inf | finite != 0 | -Inf (opposite sign) | qNaN (invalid) |
| Inf | finite != 0 | finite | Inf, sign = sA ^ sB |
| 0 | finite | C | C |
| +0 | +0 | -0 | +0 (RNE: -0 + +0 = +0) |
| finite | finite | overflow | Inf |

## 3. Microarchitecture

Three stages of work. Whether they are three pipeline stages or one combinational blob
is a separate decision (start combinational, pipeline later).

### Stage 1 — Multiply

1. Unpack A and B into (sign, exp, significand). Prepend the implicit 1 to get 8-bit
   significands.
2. `sign_p = sA ^ sB`
3. `exp_p = expA + expB - 127`
4. `sig_p = sigA * sigB` — an 8x8 unsigned multiply giving 16 bits, in [1.0, 4.0)
5. Normalize: if `sig_p[15]` is set, shift right by 1 and increment `exp_p`.

No rounding here. The 16-bit product is exact and fits in FP32.

### Stage 2 — Align and add

1. `exp_diff = exp_p - exp_C`
2. Shift the smaller operand's significand right by `|exp_diff|`. Capture guard, round,
   and sticky bits from what falls off the end.
3. If signs match: add. If not: subtract, larger magnitude minus smaller.

### Stage 3 — Normalize and round

1. On add: if there is a carry out, shift right 1 and increment exponent.
2. On subtract: count leading zeros, shift left, decrement exponent by the same amount.
   This leading-zero counter is usually the critical path.
3. Round to nearest even using guard/round/sticky.
4. If rounding causes a carry out of the significand, shift right 1 and increment
   exponent again.
5. Check overflow (exp >= 255 -> Inf) and underflow (exp <= 0 -> zero, per FTZ).
6. Pack.

## 4. Interfaces

### Core module

```verilog
module bf16_mac (
    input  wire        clk,
    input  wire        rst_n,
    input  wire        in_valid,
    input  wire [15:0] a,
    input  wire [15:0] b,
    input  wire [31:0] c,
    output wire        out_valid,
    output wire [31:0] y
);
```

### Chip-level wrapper

The tapeout shuttle gives you 8 dedicated inputs, 8 dedicated outputs, and 8
bidirectional pins. The core needs 64 bits in and 32 bits out, so a serial or byte-wise
loading interface is mandatory.

**This is not a footnote — it is a real architectural constraint and a good story.**
Decide between:

- **Byte-wise parallel:** load 8 bytes of {A, B, C} over `ui_in[7:0]` with a small FSM,
  then read 4 result bytes back over `uo_out[7:0]`. Simple, ~12 cycles per MAC.
- **SPI slave:** 4 pins on the bidirectional bank, plugs into anything, and the demo
  board's microcontroller speaks it natively. More logic, better bring-up story.

Whichever you pick, note in the README that the I/O interface, not the datapath, sets
the throughput ceiling. That is exactly the kind of observation a hardware interviewer
is listening for.

## 5. Open questions

- [ ] Combinational or pipelined for v1?
- [ ] Byte-wise FSM or SPI for the chip wrapper?
- [ ] Does the accumulator register live inside the chip (true accumulate) or does C come
      in fresh each time (pure MAC)?
