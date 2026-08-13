// ---------------------------------------------------------------------------
// bf16_mac.v  --  Y = (A * B) + C
//
//   A, B : BF16  (1 sign, 8 exponent, 7 mantissa)
//   C, Y : FP32  (1 sign, 8 exponent, 23 mantissa)
//
// This file is a SKELETON. The ports and the structure are here; the logic is
// yours to write. That is deliberate -- this is the part you will be asked
// about in an interview, so it has to be code you can defend line by line.
//
// Read docs/SPEC.md first. Do not start typing until the special-case table
// there is filled in.
//
// Style notes for ASIC (different from FPGA habits):
//   - Verilog-2001. Avoid SystemVerilog constructs until you've confirmed your
//     synthesis tool handles them.
//   - No initial blocks in synthesizable RTL. There is no bitstream to load
//     initial values from; flops power up unknown. Use the reset.
//   - Synchronous reset or async, but pick one and be consistent.
//   - No latches. Every combinational always block needs a full assignment on
//     every path. Check the synthesis log for latch warnings and treat them as
//     errors.
// ---------------------------------------------------------------------------

`default_nettype none

module bf16_mac (
    input  wire        clk,
    input  wire        rst_n,      // active low
    input  wire        in_valid,
    input  wire [15:0] a,
    input  wire [15:0] b,
    input  wire [31:0] c,
    output wire        out_valid,
    output wire [31:0] y
);

    // -----------------------------------------------------------------------
    // Unpack
    // -----------------------------------------------------------------------
    wire        a_sign = a[15];
    wire [7:0]  a_exp  = a[14:7];
    wire [6:0]  a_mant = a[6:0];

    wire        b_sign = b[15];
    wire [7:0]  b_exp  = b[14:7];
    wire [6:0]  b_mant = b[6:0];

    wire        c_sign = c[31];
    wire [7:0]  c_exp  = c[30:23];
    wire [22:0] c_mant = c[22:0];

    // Classification. Get these right before anything else.
    wire a_is_zero = (a_exp == 8'd0);                       // FTZ: denormals count as zero
    wire a_is_inf  = (a_exp == 8'hFF) && (a_mant == 7'd0);
    wire a_is_nan  = (a_exp == 8'hFF) && (a_mant != 7'd0);
    // TODO: same for b and c

    // Significands with the implicit leading 1 restored.
    wire [7:0] a_sig = a_is_zero ? 8'd0 : {1'b1, a_mant};
    wire [7:0] b_sig = b_is_zero ? 8'd0 : {1'b1, b_mant};

    // -----------------------------------------------------------------------
    // Stage 1: multiply  (see SPEC.md 3.1)
    //
    // The product of two 8-bit significands is exactly 16 bits and always in
    // [1.0, 4.0). No rounding required -- FP32 has room for all 16 bits.
    // -----------------------------------------------------------------------
    wire [15:0] prod_sig_raw = a_sig * b_sig;
    // TODO: exponent  = a_exp + b_exp - 127, in wide enough arithmetic to not wrap
    // TODO: normalize when prod_sig_raw[15] is set

    // -----------------------------------------------------------------------
    // Stage 2: align and add  (see SPEC.md 3.2)
    // TODO: exponent difference, right-shift the smaller operand,
    //       capture guard / round / sticky, add or subtract
    // -----------------------------------------------------------------------

    // -----------------------------------------------------------------------
    // Stage 3: normalize and round  (see SPEC.md 3.3)
    // TODO: leading-zero count, left shift, round-to-nearest-even,
    //       post-rounding renormalize, overflow/underflow, pack
    // -----------------------------------------------------------------------

    // Placeholder so the file elaborates. Delete when you write the real logic.
    assign y         = 32'd0;
    assign out_valid = 1'b0;

endmodule

`default_nettype wire
