# Flow:  make synth  ->  make pnr  ->  make save   (or make discard)
#
# Everything runs in work_live/. A run becomes work_<N> only with `make save`.
# synth/pnr refuse to overwrite an unsaved run unless FORCE=1.
#
#   make synth [FORCE=1]                Genus in a fresh work_live
#   make pnr [FORCE=1] [FROM=work_12]   Innovus on the live synthesis (or on work_12's netlist)
#   make save                           work_live -> work_<N+1>
#   make discard                        delete work_live
#   make compare                        regenerate scratch/comparrison.html
#   make genus                          interactive Genus in work_live
#   make innovus                        interactive Innovus in work_live, innovus.tcl loaded (doBuild, doReports...)
#
# Functional simulation of testbench rtl/sim/test_<NAME>.sv (module test_<NAME>):
#   make sim_<NAME>                     xrun in sim/out/test_<NAME>/ (log, waves .shm)
#   make waves_<NAME>                   open SimVision on that simulation
# SimVision layout: File > Save Command Script... as sim/test_<NAME>.svcf; it is
# then loaded by every `make waves_<NAME>`.   Example: make sim_PresentEnc

LIVE := work_live
NEXT := work_$(shell ls -d work_* 2>/dev/null | sed -n 's/^work_\([0-9][0-9]*\)$$/\1/p' | sort -n | tail -1 | awk '{print $$1+1} END {if (NR==0) print 1}')

# Everything Innovus leaves in the run dir (removed before every pnr, so the
# live run holds only the session that produced the reports)
INNOVUS_FILES := db checkDesign timingReports .cadence innovus.* innovus_temp_* \
                 reports/0[0-9]_* reports/10_* script_snapshots/innovus_* \
                 *.checkPin.rpt *.conn.rpt* *.geom.rpt* pvsUI_ipvs.log rc_model.bin scheduling_file.cts.*

# RTL files (paths from the project root), used by Genus and xrun.
# Order: VHDL packages before the files that use them; otherwise any order.
# Language by extension: .vhd/.vhdl = VHDL, .v = Verilog, .sv = SystemVerilog.
RTL_DIR ?= rtl/vhdl
RTL := $(RTL_DIR)/kody.vhd $(RTL_DIR)/AsyncMux.vhd $(RTL_DIR)/counter.vhd $(RTL_DIR)/keyupd.vhd \
       $(RTL_DIR)/pLayer.vhd $(RTL_DIR)/slayer.vhd $(RTL_DIR)/Reg.vhd \
       $(RTL_DIR)/PresentStateMachine.vhd $(RTL_DIR)/PresentEnc.vhd
export RTL_FILES := $(addprefix $(CURDIR)/,$(RTL))
SIM_OUT := sim/out

.PHONY: all synth pnr save discard compare genus innovus

all: synth pnr save compare

synth:
	@if [ -d $(LIVE) ] && [ "$(FORCE)" != 1 ]; then \
	  echo "ERROR: $(LIVE) has an unsaved run: make save | make discard | make synth FORCE=1"; exit 1; fi
	rm -rf $(LIVE)
	mkdir -p $(LIVE)/reports $(LIVE)/outputs
	cd $(LIVE) && genus -files ../scripts/synth.tcl

pnr:
	@if [ -d $(LIVE)/db ] && [ "$(FORCE)" != 1 ]; then \
	  echo "ERROR: $(LIVE) already has a P&R: make save | make discard | make pnr FORCE=1"; exit 1; fi
ifdef FROM
	mkdir -p $(LIVE)/reports $(LIVE)/outputs
	cp $(FROM)/outputs/* $(LIVE)/outputs/
endif
	cd $(LIVE) && rm -rf $(INNOVUS_FILES)
	cd $(LIVE) && innovus -init ../scripts/impl.tcl

save:
	@if [ ! -d $(LIVE) ]; then echo "ERROR: nothing to save"; exit 1; fi
	mv $(LIVE) $(NEXT)
	touch $(NEXT)/note.md
	@echo "Saved as $(NEXT). Write your notes in $(NEXT)/note.md"

discard:
	rm -rf $(LIVE)

compare:
	python3 utils/compare.py .

genus:
	mkdir -p $(LIVE)/reports $(LIVE)/outputs
	cd $(LIVE) && genus

innovus:
	mkdir -p $(LIVE)/reports $(LIVE)/outputs
	cd $(LIVE) && innovus -init ../scripts/innovus.tcl

sim_%:
	rm -rf $(SIM_OUT)/test_$* && mkdir -p $(SIM_OUT)/test_$*
	printf 'database -open waves -shm -into test_$*.shm -default\nprobe -create test_$* -all -depth all -database waves\nrun\nexit\n' \
	    > $(SIM_OUT)/test_$*/test_$*.tcl
	cd $(SIM_OUT)/test_$* && xrun -64bit -v93 -access +rwc -l test_$*.log \
	    $(RTL_FILES) ../../../rtl/sim/test_$*.sv \
	    -top test_$* -input test_$*.tcl
	@grep -q "TEST PASSED" $(SIM_OUT)/test_$*/test_$*.log && echo "SIM test_$*: PASS" || \
	  { echo "SIM test_$*: FAIL (see $(SIM_OUT)/test_$*/test_$*.log)"; exit 1; }

waves_%:
	cd $(SIM_OUT)/test_$* && simvision test_$*.shm $(if $(wildcard sim/test_$*.svcf),-input ../../test_$*.svcf)
