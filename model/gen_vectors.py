#!/usr/bin/env python3
"""
Generate test vectors for the Verilog testbench.

Output format, one test per line, whitespace separated hex:

    AAAA BBBB CCCCCCCC YYYYYYYY

The testbench reads this with $readmemh (or a plain $fscanf loop), drives A/B/C into
the DUT, and compares against Y.

Two kinds of vectors get produced:

  1. DIRECTED  -- hand-picked corner cases. Zeros, infinities, NaNs, the largest and
                  smallest normals, values that cause exact cancellation, values that
                  land exactly on a rounding tie. These are where bugs live.

  2. RANDOM    -- bulk coverage. But NOT uniform random 16-bit patterns: those are
                  almost all enormous or tiny numbers that never interact. Instead
                  sample exponents so operands land in comparable ranges, which is
                  what actually exercises the alignment shifter and the leading-zero
                  counter.

Usage:
    python model/gen_vectors.py --n 10000 --out tb/vectors.hex
"""

import argparse
import random
import struct

import numpy as np

from bf16_ref import mac, float_to_bf16_bits, float_to_f32_bits


def directed_cases():
    """Corner cases, as (a_bf16, b_bf16, c_f32) bit patterns."""
    bf = lambda x: float_to_bf16_bits(np.float32(x))
    f32 = lambda x: float_to_f32_bits(np.float32(x))

    ZERO_P, ZERO_N = 0x0000, 0x8000
    INF_P, INF_N = 0x7F80, 0xFF80
    NAN = 0x7FC0
    MAX_NORM = 0x7F7F          # largest finite BF16
    MIN_NORM = 0x0080          # smallest normal BF16
    DENORM = 0x0001            # smallest denormal -- should flush to zero

    a_pool = [ZERO_P, ZERO_N, INF_P, INF_N, NAN, MAX_NORM, MIN_NORM, DENORM,
              bf(1.0), bf(-1.0), bf(2.0), bf(0.5), bf(3.0), bf(-7.5)]
    c_pool = [f32(0.0), f32(-0.0), 0x7F800000, 0xFF800000, 0x7FC00000,
              f32(1.0), f32(-1.0), f32(1e30), f32(1e-30), f32(0.1)]

    cases = []
    for a in a_pool:
        for b in a_pool:
            for c in c_pool:
                cases.append((a, b, c))

    # Exact cancellation: (x * y) + -(x * y) should be exactly +0.
    for x, y in [(1.5, 1.5), (3.0, 7.0), (0.25, 8.0)]:
        prod = np.float32(np.float32(x) * np.float32(y))
        cases.append((bf(x), bf(y), float_to_f32_bits(-prod)))

    return cases


def random_cases(n, seed=0):
    """
    Randomized vectors with correlated magnitudes.

    The exponent spread is deliberately narrow-ish so that A*B and C are usually within
    a few binades of each other. That is what forces the alignment shifter and the
    normalizer to do interesting work. Occasionally we widen it to check the extremes.
    """
    rng = random.Random(seed)
    cases = []
    for _ in range(n):
        # BF16 exponent field, avoiding 0 (denormal) and 255 (inf/nan) most of the time
        ea = rng.randint(100, 154)
        eb = rng.randint(100, 154)
        sa, sb = rng.randint(0, 1), rng.randint(0, 1)
        ma, mb = rng.randint(0, 127), rng.randint(0, 127)
        a = (sa << 15) | (ea << 7) | ma
        b = (sb << 15) | (eb << 7) | mb

        # Put C near the product's magnitude most of the time
        e_prod = ea + eb - 127
        if rng.random() < 0.8:
            ec = max(1, min(254, e_prod + rng.randint(-30, 30)))
        else:
            ec = rng.randint(1, 254)
        sc = rng.randint(0, 1)
        mc = rng.randint(0, (1 << 23) - 1)
        c = (sc << 31) | (ec << 23) | mc

        cases.append((a, b, c))
    return cases


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=10000, help="number of random vectors")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--out", default="tb/vectors.hex")
    args = p.parse_args()

    cases = directed_cases() + random_cases(args.n, args.seed)

    with open(args.out, "w") as f:
        f.write(f"// {len(cases)} vectors: A(bf16) B(bf16) C(fp32) Y(fp32)\n")
        for a, b, c in cases:
            y = mac(a, b, c)
            f.write(f"{a:04X} {b:04X} {c:08X} {y:08X}\n")

    print(f"wrote {len(cases)} vectors to {args.out} "
          f"({len(directed_cases())} directed, {args.n} random)")


if __name__ == "__main__":
    main()
