set DESIGN timing_challenge
set LIB "/cad/dk/c/Sky130/sky130_scl_9T_0.1.2/sky130_scl_9T/lib/sky130_tt_1.8_25_nldm.lib"

set WORK_DIR "$env(PWD)"
set BASE_DIR "$WORK_DIR/.."
set SYNTH_DIR "$BASE_DIR/synthesis"

set_db library $LIB
read_hdl -language sv "$SYNTH_DIR/timing_challenge.sv"
elaborate $DESIGN
read_sdc "$SYNTH_DIR/constraints_8ns.sdc"
check_design -all
syn_generic
syn_map
syn_opt
report_area > reports/baseline_area.rpt
report_timing -max_paths 10 > reports/baseline_timing.rpt
report_gates > reports/baseline_gates.rpt

write_hdl > reports/baseline_mapped.v
write_db baseline.db
