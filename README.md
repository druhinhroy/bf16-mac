# bf16-mac

A BF16 multiply-accumulate unit, written in Verilog and taken from RTL to GDSII on the
SkyWater 130nm open PDK.

**Status:** in development. See [Roadmap](#roadmap).

---

## What it does

Computes `Y = (A x B) + C`, where:

| Signal | Format | Width | Notes |
|---|---|---|---|
| `A`, `B` | BF16 | 16 bits | 1 sign, 8 exponent, 7 mantissa |
| `C` | FP32 | 32 bits | accumulator input |
| `Y` | FP32 | 32 bits | accumulator output |

BF16 inputs with an FP32 accumulator is the standard arrangement in real AI
accelerators (Google TPU, NVIDIA tensor cores). The reason is precision: BF16 has only
8 bits of significand, so accumulating a long dot product in BF16 loses most of the
result to rounding. Widening the accumulator to FP32 costs area in the adder but keeps
the answer usable.

A useful consequence: **the multiply is exact.** Two 8-bit significands produce a 16-bit
product, which fits inside FP32's 24-bit significand with room to spare. So no rounding
happens in the multiplier at all — every bit of rounding error in this design comes from
the FP32 add. That makes the design easier to verify and easier to reason about.

## Results

<!-- Fill these in as you get them. This table is the single most important thing in
     the README for a technical reader. Numbers > adjectives. -->

| Metric | Value | How measured |
|---|---|---|
| Cell area | _TBD_ | Yosys/OpenROAD, sky130_fd_sc_hd |
| Cell count | _TBD_ | post-synthesis netlist |
| Max frequency | _TBD_ | STA, typical corner |
| Pipeline depth | _TBD_ | cycles from input to output |
| Test vectors passed | _TBD_ | vs. golden model |

## Verification

Every RTL change is checked against a Python golden model (`model/bf16_ref.py`) using
both directed edge cases and randomized vectors. See [docs/SPEC.md](docs/SPEC.md) for the
exact numeric behaviour being tested, including rounding mode and denormal handling.

## Repo layout

```
rtl/      synthesizable Verilog
tb/       testbenches
model/    Python golden reference model + test vector generator
syn/      synthesis and physical design scripts
docs/     specification and design notes
sim/      build artifacts (gitignored)
```

## Quick start

```bash
pip install numpy
python model/gen_vectors.py --n 10000 --out tb/vectors.hex
make sim
```

## Roadmap

- [ ] Golden model + test vectors
- [ ] Combinational BF16 multiplier
- [ ] FP32 adder (align / add / normalize / round)
- [ ] Integrated MAC, passing randomized tests
- [ ] Pipelined version
- [ ] Synthesis on sky130, PPA numbers
- [ ] Full OpenLane/LibreLane run to GDSII
- [ ] Tiny Tapeout submission
- [ ] Post-silicon bring-up

## License

Apache 2.0
