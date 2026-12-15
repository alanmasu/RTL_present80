set DESIGN PresentEnc
set SKY130_DIR "/cad/dk/c/Sky130"

set LIB "${SKY130_DIR}/sky130_scl_9T_0.1.2/sky130_scl_9T/lib/sky130_tt_1.8_25_nldm.lib"

set WORK_DIR "$env(PWD)"
set BASE_DIR "$WORK_DIR/.."
set SCRIPTS_DIR "$BASE_DIR/scripts"
set SDC_FILE "$BASE_DIR/constraints/${DESIGN}_typ.sdc"

set mode_MMMC       "false"
set mode_physical   "true"

source "$SCRIPTS_DIR/utils.tcl"

proc doDelete {} {
    delete_obj [get_db designs]
}

doSnapshot genus [list $SCRIPTS_DIR/genus.tcl $SCRIPTS_DIR/synthesis_mmmc.tcl $SCRIPTS_DIR/utils.tcl $SDC_FILE]
doSaveGitInfo

# # Logical Synthesis

# Physical Synthesis
if {$mode_MMMC == "true"} {
    puts "USING MMMC Mode"
    read_mmmc "$SCRIPTS_DIR/synthesis_mmmc.tcl"
} else {
    set_db library $LIB
}

if {$mode_physical == "true"} {
    puts "USING Physical Sythesis Mode"
    set CELL_LEF "$SKY130_DIR/sky130_scl_9T_0.1.2/sky130_scl_9T/lef/sky130_scl_9T.lef"
    set TECH_LEF "$SKY130_DIR/sky130_scl_9T_0.1.2/sky130_scl_9T_tech/lef/sky130_scl_9T.tlef"
    set PHYS_LEF "$SKY130_DIR/sky130_scl_9T_0.1.2/sky130_scl_9T_tech/lef/sky130_scl_9T_phyCells.lef"
    if {$mode_MMMC == "true"} {
        read_physical -lef [concat $TECH_LEF $CELL_LEF $PHYS_LEF]
    } else {
        set_db lef_library [concat $TECH_LEF $CELL_LEF $PHYS_LEF]
    }
}

#Optimization
set_db syn_generic_effort high
set_db syn_map_effort high
set_db syn_opt_effort high
set_db tns_opto true

# RTL file list (compile order) comes from the Makefile: variable RTL
if {![info exists env(RTL_FILES)]} {
    error "RTL_FILES not set: run Genus with make (make synth / make genus)"
}
# One file at a time, in list order; language from the extension
foreach f $env(RTL_FILES) {
    switch -- [file extension $f] {
        .vhd - .vhdl { read_hdl -language vhdl $f }
        .sv          { read_hdl -sv $f }
        default      { read_hdl $f }
    }
}
elaborate $DESIGN

# if {$mode_MMMC == "true" || $mode_physical == "true" } {
if {$mode_MMMC == "true" } {
    init_design -top $DESIGN
} 

if {$mode_MMMC != "true"} {
    read_sdc "$BASE_DIR/constraints/${DESIGN}_typ.sdc"
}

check_design -all
set_db / .use_scan_seqs_for_non_dft false

if {$mode_physical == "true"} {
    syn_generic -create_floorplan -physical
    syn_map -physical
    if {$mode_MMMC == "true"} {
        syn_opt -spatial
    } else {
        syn_opt
    }
} else {
    syn_generic
    syn_map
    syn_opt
}

report_area > reports/baseline_area.rpt
report_gates > reports/baseline_gates.rpt
# WNS, TNS, violating paths, cell count, area
report_qor > reports/baseline_qor.rpt

if {$mode_MMMC == "true"} {
    report_timing -views SETUP -max_paths 10 > reports/baseline_timing.rpt
    report_power -view SETUP > reports/baseline_power.rpt
} else {
    report_timing -max_paths 10 > reports/baseline_timing.rpt
    report_power > reports/baseline_power.rpt
}

write_hdl > outputs/${DESIGN}_synth.v
if {$mode_MMMC == "true"} {
    write_sdc -view SETUP > outputs/${DESIGN}_synth.sdc
} else {
    write_sdc > outputs/${DESIGN}_synth.sdc
}
write_db baseline.db

if {$mode_physical == "true"} {
    write_db -common baseline_innovus 
}

doCompareRuns
