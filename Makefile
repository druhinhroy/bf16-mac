# Simple Icarus Verilog flow.
#   make vectors  -> regenerate test vectors from the golden model
#   make sim      -> compile and run the testbench
#   make wave     -> open the waveform in GTKWave

RTL     := $(wildcard rtl/*.v)
TB      := tb/tb_bf16_mac.v
VVP     := sim/mac.vvp
VECTORS := tb/vectors.hex
N       ?= 10000

.PHONY: all vectors sim wave clean

all: sim

$(VECTORS):
	@mkdir -p tb
	cd model && python gen_vectors.py --n $(N) --out ../$(VECTORS)

vectors:
	@rm -f $(VECTORS)
	@$(MAKE) $(VECTORS)

$(VVP): $(RTL) $(TB)
	@mkdir -p sim
	iverilog -g2005 -Wall -o $@ $(RTL) $(TB)

sim: $(VVP) $(VECTORS)
	vvp $(VVP)

wave: sim
	gtkwave sim/dump.vcd &

clean:
	rm -rf sim $(VECTORS) model/__pycache__
