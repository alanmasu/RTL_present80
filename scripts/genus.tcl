set DESIGN PresentEnc
set LIB "/cad/dk/c/Sky130/sky130_scl_9T_0.1.2/sky130_scl_9T/lib/sky130_tt_1.8_25_nldm.lib"

set WORK_DIR "$env(PWD)"
set BASE_DIR "$WORK_DIR/.."
set SCRIPTS_DIR "$BASE_DIR/script"
set SRC_DIR "$BASE_DIR/rtl/vhdl"

proc doDelete {} {
    delete_obj [get_db designs]
}

proc doCompareRuns {} {
    set script "$::BASE_DIR/utils/compare.py"

    if {![file exists $script]} {
        error "Comparison script not found: $script"
    }

    puts "Project directory: $::BASE_DIR"
    puts "Python script: $script"
    puts "Running comparison..."

    exec env \
        -u LD_LIBRARY_PATH \
        -u PYTHONHOME \
        -u PYTHONPATH \
        /usr/bin/python3 -u $script $::BASE_DIR \
        >@ stdout 2>@ stderr

    puts "Comparison completed."
}

# Save the exact input scripts for later comparison.
set snapshot_dir [file join $WORK_DIR script_snapshots genus_[clock microseconds]]
file mkdir $snapshot_dir
file copy [info script] $snapshot_dir/
file copy "$BASE_DIR/constraints/${DESIGN}_typ.sdc" $snapshot_dir/

set_db library $LIB
read_hdl -language vhdl "$SRC_DIR/PresentEnc.vhd" "$SRC_DIR/AsyncMux.vhd" "$SRC_DIR/counter.vhd" "$SRC_DIR/keyupd.vhd" "$SRC_DIR/kody.vhd" "$SRC_DIR/pLayer.vhd" "$SRC_DIR/PresentStateMachine.vhd" "$SRC_DIR/Reg.vhd" "$SRC_DIR/slayer.vhd"
elaborate $DESIGN
read_sdc "$BASE_DIR/constraints/${DESIGN}_typ.sdc"
check_design -all
set_db / .use_scan_seqs_for_non_dft false

#Optimization
set_db syn_generic_effort high
set_db syn_map_effort high
set_db syn_opt_effort high
set_db tns_opto true

syn_generic
syn_map
syn_opt
report_area > reports/baseline_area.rpt
report_timing -max_paths 10 > reports/baseline_timing.rpt
report_gates > reports/baseline_gates.rpt
report_power > reports/baseline_power.rpt

write_hdl > outputs/${DESIGN}_synth.v
write_sdc > outputs/${DESIGN}_synth.sdc
write_db baseline.db

doCompareRuns