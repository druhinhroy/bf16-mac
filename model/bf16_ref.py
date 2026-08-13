#!/usr/bin/env python3
"""
Golden reference model for the BF16 MAC unit.

This is the thing your RTL gets compared against. It is NOT the design -- it is the
answer key. Write it first, trust it, and never let the RTL define correctness.

Everything here works on integer bit patterns, because that is what the hardware sees
and what the testbench will read out of a hex file. Floats only appear in the middle.

Requires: numpy  (pip install numpy)
"""

import struct
import numpy as np

CANONICAL_QNAN = 0x7FC00000


# ---------------------------------------------------------------------------
# Bit-pattern <-> float conversions
# ---------------------------------------------------------------------------

def f32_bits_to_float(bits: int) -> np.float32:
    """32-bit IEEE-754 pattern -> numpy float32."""
    return np.frombuffer(struct.pack(">I", bits & 0xFFFFFFFF), dtype=">f4")[0]


def float_to_f32_bits(x) -> int:
    """numpy/python float -> 32-bit IEEE-754 pattern."""
    return struct.unpack(">I", struct.pack(">f", np.float32(x)))[0]


def bf16_bits_to_float(bits: int) -> np.float32:
    """
    16-bit BF16 pattern -> float32.

    BF16 is literally the top 16 bits of an FP32, so this conversion is a shift.
    In hardware it is a wire, not a circuit. That is the whole point of the format.
    """
    return f32_bits_to_float((bits & 0xFFFF) << 16)


def float_to_bf16_bits(x) -> int:
    """
    float32 -> BF16 pattern, round-to-nearest-even.

    The trick: add 0x7FFF + (lsb of the surviving mantissa) before truncating. That
    single expression implements RNE exactly, and it is also how you would do it in
    Verilog. Worth understanding rather than copying.
    """
    b = float_to_f32_bits(x)
    exp = (b >> 23) & 0xFF
    mant = b & 0x7FFFFF
    if exp == 0xFF and mant != 0:          # NaN in, NaN out
        return CANONICAL_QNAN >> 16
    lsb = (b >> 16) & 1
    return ((b + 0x7FFF + lsb) >> 16) & 0xFFFF


# ---------------------------------------------------------------------------
# Classification helpers
# ---------------------------------------------------------------------------

def bf16_is_denormal(bits: int) -> bool:
    return ((bits >> 7) & 0xFF) == 0 and (bits & 0x7F) != 0


def f32_is_denormal(bits: int) -> bool:
    return ((bits >> 23) & 0xFF) == 0 and (bits & 0x7FFFFF) != 0


def flush_bf16(bits: int) -> int:
    """Flush-to-zero, preserving sign. See SPEC.md section 2."""
    return (bits & 0x8000) if bf16_is_denormal(bits) else bits


def flush_f32(bits: int) -> int:
    return (bits & 0x80000000) if f32_is_denormal(bits) else bits


# ---------------------------------------------------------------------------
# The model itself
# ---------------------------------------------------------------------------

def mac(a_bits: int, b_bits: int, c_bits: int, ftz: bool = True) -> int:
    """
    Y = (A * B) + C

    A, B are BF16 patterns (16-bit ints). C and Y are FP32 patterns (32-bit ints).

    Why numpy float32 rather than hand-rolled bit twiddling: numpy does genuinely
    correctly-rounded float32 arithmetic, so this model is trustworthy by construction.
    Doing the alignment and rounding by hand here would just give you a second piece of
    code that can be wrong in the same way as your RTL -- which defeats the purpose.

    The one thing that makes this valid: A * B is EXACT. Two 8-bit significands make a
    16-bit product, and float32 holds 24 bits of significand. So there is no
    double-rounding hazard, and a single float32 add gives the correctly-rounded result.
    """
    if ftz:
        a_bits = flush_bf16(a_bits)
        b_bits = flush_bf16(b_bits)
        c_bits = flush_f32(c_bits)

    a = bf16_bits_to_float(a_bits)
    b = bf16_bits_to_float(b_bits)
    c = f32_bits_to_float(c_bits)

    with np.errstate(all="ignore"):
        product = np.float32(a) * np.float32(b)
        y = np.float32(product) + np.float32(c)

    y_bits = float_to_f32_bits(y)

    # Canonicalize NaN. numpy's NaN payload is not something we want to promise in RTL.
    if ((y_bits >> 23) & 0xFF) == 0xFF and (y_bits & 0x7FFFFF) != 0:
        return CANONICAL_QNAN

    if ftz:
        y_bits = flush_f32(y_bits)

    return y_bits


# ---------------------------------------------------------------------------
# Self-check: run `python model/bf16_ref.py` to sanity check the model
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    def bf(x):
        return float_to_bf16_bits(np.float32(x))

    def f32(x):
        return float_to_f32_bits(np.float32(x))

    cases = [
        # (A, B, C, expected Y)  -- all as ordinary numbers
        (1.0, 1.0, 0.0, 1.0),
        (2.0, 3.0, 1.0, 7.0),
        (-2.0, 3.0, 10.0, 4.0),
        (0.5, 0.5, 0.0, 0.25),
        (0.0, 5.0, 7.0, 7.0),
        (1.5, 1.5, -2.25, 0.0),
    ]

    ok = True
    for a, b, c, want in cases:
        got = mac(bf(a), bf(b), f32(c))
        want_bits = f32(want)
        status = "PASS" if got == want_bits else "FAIL"
        if got != want_bits:
            ok = False
        print(f"{status}  ({a} * {b}) + {c} = {f32_bits_to_float(got)}  "
              f"[0x{got:08X}, want 0x{want_bits:08X}]")

    # Special cases
    inf32, nan16 = 0x7F800000, 0x7FC0
    print()
    print(f"Inf * 0     -> 0x{mac(0x7F80, 0x0000, 0):08X}  (want 0x{CANONICAL_QNAN:08X})")
    print(f"NaN in      -> 0x{mac(nan16, bf(1.0), 0):08X}  (want 0x{CANONICAL_QNAN:08X})")
    print(f"big * big   -> 0x{mac(bf(3e38), bf(3e38), 0):08X}  (want 0x{inf32:08X})")

    print("\nAll directed cases passed." if ok else "\nSome cases FAILED.")
