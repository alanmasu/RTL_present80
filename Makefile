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

LIVE := work_live
NEXT := work_$(shell ls -d work_* 2>/dev/null | sed -n 's/^work_\([0-9][0-9]*\)$$/\1/p' | sort -n | tail -1 | awk '{print $$1+1} END {if (NR==0) print 1}')

.PHONY: synth pnr save discard compare

synth:
	@if [ -d $(LIVE) ] && [ "$(FORCE)" != 1 ]; then \
	  echo "ERROR: $(LIVE) has an unsaved run: make save | make discard | make synth FORCE=1"; exit 1; fi
	rm -rf $(LIVE)
	mkdir -p $(LIVE)/reports $(LIVE)/outputs
	cd $(LIVE) && genus -files ../scripts/genus.tcl

pnr:
	@if [ -d $(LIVE)/db ] && [ "$(FORCE)" != 1 ]; then \
	  echo "ERROR: $(LIVE) already has a P&R: make save | make discard | make pnr FORCE=1"; exit 1; fi
ifdef FROM
	mkdir -p $(LIVE)/reports $(LIVE)/outputs
	cp $(FROM)/outputs/* $(LIVE)/outputs/
endif
	rm -rf $(LIVE)/db $(LIVE)/reports/0[0-9]_* $(LIVE)/reports/10_*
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
