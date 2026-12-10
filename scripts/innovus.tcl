setMultiCpuUsage -keepLicense true -localCpu 8
# This will be a relative path to the working directory.

set WORK_DIR [exec pwd]
set BASE_DIR "$WORK_DIR/.."

set SCRIPT_DIR "$BASE_DIR/scripts"
set REPORT_DIR  "$WORK_DIR/reports"

set BL_DIR "$WORK_DIR/outputs"
## Exporting script path for re-load the same
set script_path [info script]
# set DB_DIR "$BL_DIR/baseline.db"

## Source the environment file to set up the Innovus environment variables and paths.
# Save the exact input scripts for later comparison.
set snapshot_dir [file join $WORK_DIR script_snapshots innovus_[clock microseconds]]
file mkdir $snapshot_dir
file copy [info script] $snapshot_dir/
foreach name {environment.tcl utils.tcl mmmc.tcl} {
    file copy "$SCRIPT_DIR/$name" $snapshot_dir/
}
if {[file exists "$BASE_DIR/env.tcl"]} {
    file copy "$BASE_DIR/env.tcl" $snapshot_dir/
}

source "$SCRIPT_DIR/environment.tcl"
source "$SCRIPT_DIR/utils.tcl"

proc doDelete {} {
    freeDesign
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

## Exporting script path for re-load the same
set script_path [info script]

set init_verilog $NETLIST
set init_top_cell $TOP
set init_lef_file [list $TECH_LEF $CELL_LEF $PHYS_LEF]
set init_mmmc_file $MMMC

setDesignMode -process 130
set init_gnd_net VSS
set init_pwr_net VDD

file mkdir $REPORT_DIR db

proc enableOptimizations { } {
    group_path -name reg2reg -from [all_registers] -to [all_registers]
    group_path -name in2reg  -from [all_inputs] -to [all_registers]
    group_path -name reg2out -from [all_registers] -to [all_outputs]
    group_path -name in2out  -from [all_inputs] -to [all_outputs]

    # setPathGroupOptions is applied AFTER the named group exists.
    # -effortLevel high/low is seen in Innovus command examples; confirm supported
    # values and effect in 21.35. High effort can increase runtime.
    setPathGroupOptions reg2reg -effortLevel high
    setPathGroupOptions in2reg  -effortLevel low
    setPathGroupOptions reg2out -effortLevel low
    setPathGroupOptions in2out  -effortLevel low



    # Useful-skew controls vary with Innovus release and CTS methodology.
    # The following switches appeared in the supplied script; confirm every option
    # and numeric unit with `help setUsefulSkewMode` in the installed 21.35 build.
    # Do not assume a delay number is in ns without checking the command reference.
    setUsefulSkewMode -maxAllowedDelay 0.400 -noBoundary false -delayPreCts true
}

# Exact command/options can vary by Innovus release.
proc doInitDesign {} {
    init_design


    checkDesign -all > $::REPORT_DIR/01_checkDesign.rpt
    check_timing > $::REPORT_DIR/01_check_timing.rpt
    # report_analysis_views > $::REPORT_DIR/01_analysis_views.rpt
    # report_constraint -all_violators > $::REPORT_DIR/01_constraints.rpt
    # report_area > $::REPORT_DIR/01_area.rpt
    # report_timing -max_paths 10 > $::REPORT_DIR/01_timing.rpt

    enableOptimizations
    
    saveDesign db/01_initialized.enc
}

# Pin assignment is a deliberate physical decision.
proc doPinPlacement {} {
    # Place all input and spread it again to left edge
    getPinAssignMode -pinEditInBatch -quiet
    setPinAssignMode -pinEditInBatch true
    editPin -fixOverlap 1 -spreadDirection clockwise -side Top -layer 1 -spreadType side -pin {{plaintext[0]} {plaintext[1]} {plaintext[2]} {plaintext[3]} {plaintext[4]} {plaintext[5]} {plaintext[6]} {plaintext[7]} {plaintext[8]} {plaintext[9]} {plaintext[10]} {plaintext[11]} {plaintext[12]} {plaintext[13]} {plaintext[14]} {plaintext[15]} {plaintext[16]} {plaintext[17]} {plaintext[18]} {plaintext[19]} {plaintext[20]} {plaintext[21]} {plaintext[22]} {plaintext[23]} {plaintext[24]} {plaintext[25]} {plaintext[26]} {plaintext[27]} {plaintext[28]} {plaintext[29]} {plaintext[30]} {plaintext[31]} {plaintext[32]} {plaintext[33]} {plaintext[34]} {plaintext[35]} {plaintext[36]} {plaintext[37]} {plaintext[38]} {plaintext[39]} {plaintext[40]} {plaintext[41]} {plaintext[42]} {plaintext[43]} {plaintext[44]} {plaintext[45]} {plaintext[46]} {plaintext[47]} {plaintext[48]} {plaintext[49]} {plaintext[50]} {plaintext[51]} {plaintext[52]} {plaintext[53]} {plaintext[54]} {plaintext[55]} {plaintext[56]} {plaintext[57]} {plaintext[58]} {plaintext[59]} {plaintext[60]} {plaintext[61]} {plaintext[62]} {plaintext[63]} {plaintext[64]} {plaintext[65]} {plaintext[66]} {plaintext[67]} {plaintext[68]} {plaintext[69]} {plaintext[70]} {plaintext[71]} {plaintext[72]} {plaintext[73]} {plaintext[74]} {plaintext[75]} {plaintext[76]} {plaintext[77]} {plaintext[78]} {plaintext[79]} {plaintext[80]} {plaintext[81]} {plaintext[82]} {plaintext[83]} {plaintext[84]} {plaintext[85]} {plaintext[86]} {plaintext[87]} {plaintext[88]} {plaintext[89]} {plaintext[90]} {plaintext[91]} {plaintext[92]} {plaintext[93]} {plaintext[94]} {plaintext[95]} {plaintext[96]} {plaintext[97]} {plaintext[98]} {plaintext[99]} {plaintext[100]} {plaintext[101]} {plaintext[102]} {plaintext[103]} {plaintext[104]} {plaintext[105]} {plaintext[106]} {plaintext[107]} {plaintext[108]} {plaintext[109]} {plaintext[110]} {plaintext[111]} {plaintext[112]} {plaintext[113]} {plaintext[114]} {plaintext[115]} {plaintext[116]} {plaintext[117]} {plaintext[118]} {plaintext[119]} {plaintext[120]} {plaintext[121]} {plaintext[122]} {plaintext[123]} {plaintext[124]} {plaintext[125]} {plaintext[126]} {plaintext[127]}}
    editPin -fixOverlap 1 -spreadDirection clockwise -side Left -layer 1 -spreadType side -pin {{key[0]} {key[1]} {key[2]} {key[3]} {key[4]} {key[5]} {key[6]} {key[7]} {key[8]} {key[9]} {key[10]} {key[11]} {key[12]} {key[13]} {key[14]} {key[15]} {key[16]} {key[17]} {key[18]} {key[19]} {key[20]} {key[21]} {key[22]} {key[23]} {key[24]} {key[25]} {key[26]} {key[27]} {key[28]} {key[29]} {key[30]} {key[31]} {key[32]} {key[33]} {key[34]} {key[35]} {key[36]} {key[37]} {key[38]} {key[39]} {key[40]} {key[41]} {key[42]} {key[43]} {key[44]} {key[45]} {key[46]} {key[47]} {key[48]} {key[49]} {key[50]} {key[51]} {key[52]} {key[53]} {key[54]} {key[55]} {key[56]} {key[57]} {key[58]} {key[59]} {key[60]} {key[61]} {key[62]} {key[63]} {key[64]} {key[65]} {key[66]} {key[67]} {key[68]} {key[69]} {key[70]} {key[71]} {key[72]} {key[73]} {key[74]} {key[75]} {key[76]} {key[77]} {key[78]} {key[79]} {key[80]} {key[81]} {key[82]} {key[83]} {key[84]} {key[85]} {key[86]} {key[87]} {key[88]} {key[89]} {key[90]} {key[91]} {key[92]} {key[93]} {key[94]} {key[95]} {key[96]} {key[97]} {key[98]} {key[99]} {key[100]} {key[101]} {key[102]} {key[103]} {key[104]} {key[105]} {key[106]} {key[107]} {key[108]} {key[109]} {key[110]} {key[111]} {key[112]} {key[113]} {key[114]} {key[115]} {key[116]} {key[117]} {key[118]} {key[119]} {key[120]} {key[121]} {key[122]} {key[123]} {key[124]} {key[125]} {key[126]} {key[127]}}
    editPin -fixOverlap 1 -spreadDirection clockwise -side Bottom -layer 1 -spreadType side -pin {{ciphertext[0]} {ciphertext[1]} {ciphertext[2]} {ciphertext[3]} {ciphertext[4]} {ciphertext[5]} {ciphertext[6]} {ciphertext[7]} {ciphertext[8]} {ciphertext[9]} {ciphertext[10]} {ciphertext[11]} {ciphertext[12]} {ciphertext[13]} {ciphertext[14]} {ciphertext[15]} {ciphertext[16]} {ciphertext[17]} {ciphertext[18]} {ciphertext[19]} {ciphertext[20]} {ciphertext[21]} {ciphertext[22]} {ciphertext[23]} {ciphertext[24]} {ciphertext[25]} {ciphertext[26]} {ciphertext[27]} {ciphertext[28]} {ciphertext[29]} {ciphertext[30]} {ciphertext[31]} {ciphertext[32]} {ciphertext[33]} {ciphertext[34]} {ciphertext[35]} {ciphertext[36]} {ciphertext[37]} {ciphertext[38]} {ciphertext[39]} {ciphertext[40]} {ciphertext[41]} {ciphertext[42]} {ciphertext[43]} {ciphertext[44]} {ciphertext[45]} {ciphertext[46]} {ciphertext[47]} {ciphertext[48]} {ciphertext[49]} {ciphertext[50]} {ciphertext[51]} {ciphertext[52]} {ciphertext[53]} {ciphertext[54]} {ciphertext[55]} {ciphertext[56]} {ciphertext[57]} {ciphertext[58]} {ciphertext[59]} {ciphertext[60]} {ciphertext[61]} {ciphertext[62]} {ciphertext[63]} {ciphertext[64]} {ciphertext[65]} {ciphertext[66]} {ciphertext[67]} {ciphertext[68]} {ciphertext[69]} {ciphertext[70]} {ciphertext[71]} {ciphertext[72]} {ciphertext[73]} {ciphertext[74]} {ciphertext[75]} {ciphertext[76]} {ciphertext[77]} {ciphertext[78]} {ciphertext[79]} {ciphertext[80]} {ciphertext[81]} {ciphertext[82]} {ciphertext[83]} {ciphertext[84]} {ciphertext[85]} {ciphertext[86]} {ciphertext[87]} {ciphertext[88]} {ciphertext[89]} {ciphertext[90]} {ciphertext[91]} {ciphertext[92]} {ciphertext[93]} {ciphertext[94]} {ciphertext[95]} {ciphertext[96]} {ciphertext[97]} {ciphertext[98]} {ciphertext[99]} {ciphertext[100]} {ciphertext[101]} {ciphertext[102]} {ciphertext[103]} {ciphertext[104]} {ciphertext[105]} {ciphertext[106]} {ciphertext[107]} {ciphertext[108]} {ciphertext[109]} {ciphertext[110]} {ciphertext[111]} {ciphertext[112]} {ciphertext[113]} {ciphertext[114]} {ciphertext[115]} {ciphertext[116]} {ciphertext[117]} {ciphertext[118]} {ciphertext[119]} {ciphertext[120]} {ciphertext[121]} {ciphertext[122]} {ciphertext[123]} {ciphertext[124]} {ciphertext[125]} {ciphertext[126]} {ciphertext[127]}}
    editPin -pinWidth 0.3 -pinDepth 0.8 -fixOverlap 1 -spreadDirection clockwise -side Right -layer 3 -spreadType side -pin {clk reset start ready}
    setPinAssignMode -pinEditInBatch false

    # Legalize pin placement
    checkPinAssignment
    legalizePin
}

# Baseline experiment. Change ONE variable at a time.
proc doFloorPlan {} {
    # floorPlan -fplanOrigin l -s 500 700 20 20 20 20
    floorPlan -site CoreSite -r 1 0.50 20 20 20 20
    checkFPlan

    # Call the pin assignment procedure
    doPinPlacement

    # Reporting and saving the design after floorplanning
    # report_area > $::REPORT_DIR/02_floorplan_area.rpt
    # report_timing -max_paths 10 > $::REPORT_DIR/02_floorplan_timing.rpt
    # reportCongestion -overflow > $::REPORT_DIR/02_floorplan_congestion.rpt

    saveDesign db/02_floorplan.enc
}

# Power planning is technology dependent.
# Define VDD/VSS, rings, stripes and standard-cell rail connections.
#
proc doPowerPlan {} {
    globalNetConnect VDD -type pgpin -pin VDD -all
    globalNetConnect VSS -type pgpin -pin VSS -all

    setAddRingMode \
        -ring_target default \
        -extend_over_row 0 \
        -ignore_rows 0 \
        -avoid_short 0 \
        -skip_crossing_trunks none \
        -stacked_via_top_layer met5 \
        -stacked_via_bottom_layer met1 \
        -via_using_exact_crossover_size 1 \
        -orthogonal_only true \
        -skip_via_on_pin {  standardcell } \
        -skip_via_on_wire_shape { noshape }


    addRing \
        -nets {VSS VDD} \
        -around user_defined \
        -user_defined_region {} \
        -type core_rings \
        -layer {top met5 bottom met5 left met4 right met4} \
        -width {top 5 bottom 5 left 5 right 5} \
        -spacing {top 5 bottom 5 left 5 right 5} \
        -offset {top 2.5 bottom 2.5 left 2.5 right 2.5} \
        -center 0 \
        -threshold 0 \
        -jog_distance 0 \
        -snap_wire_center_to_grid None


    # Vertcal power stipes
    setAddStripeMode \
        -ignore_block_check false \
        -break_at none \
        -route_over_rows_only false \
        -rows_without_stripes_only false \
        -extend_to_closest_target none \
        -stop_at_last_wire_for_area false \
        -partial_set_thru_domain false \
        -ignore_nondefault_domains false \
        -trim_antenna_back_to_shape none \
        -spacing_type edge_to_edge \
        -spacing_from_block 0 \
        -stripe_min_length stripe_width \
        -stacked_via_top_layer met5 \
        -stacked_via_bottom_layer met1 \
        -via_using_exact_crossover_size false \
        -split_vias false \
        -orthogonal_only true \
        -allow_jog { padcore_ring  block_ring } \
        -skip_via_on_pin {  standardcell } \
        -skip_via_on_wire_shape {  noshape   }

    set stripe_width   4
    set stripe_spacing 4
    set core_width [dbGet top.fplan.coreBox_sizex]
    set stripe_startOffset [expr ($core_width / 2) - ($stripe_width + ($stripe_spacing / 2))]

    addStripe \
        -nets {VSS VDD} \
        -layer met4 \
        -direction vertical \
        -width $stripe_width \
        -spacing $stripe_spacing \
        -number_of_sets 1 \
        -start_from left \
        -start_offset $stripe_startOffset \
        -stop_offset 0 \
        -switch_layer_over_obs false \
        -max_same_layer_jog_length 2 \
        -padcore_ring_top_layer_limit met5 \
        -padcore_ring_bottom_layer_limit met1 \
        -block_ring_top_layer_limit met5 \
        -block_ring_bottom_layer_limit met1 \
        -use_wire_group 0 \
        -snap_wire_center_to_grid None

    # # Horizontal power stripes
    # setAddStripeMode \
    #     -ignore_block_check false \
    #     -break_at none \
    #     -route_over_rows_only false \
    #     -rows_without_stripes_only false \
    #     -extend_to_closest_target none \
    #     -stop_at_last_wire_for_area false \
    #     -partial_set_thru_domain false \
    #     -ignore_nondefault_domains false \
    #     -trim_antenna_back_to_shape none \
    #     -spacing_type edge_to_edge \
    #     -spacing_from_block 0 \
    #     -stripe_min_length stripe_width \
    #     -stacked_via_top_layer met5 \
    #     -stacked_via_bottom_layer met1 \
    #     -via_using_exact_crossover_size false \
    #     -split_vias false \
    #     -orthogonal_only true \
    #     -allow_jog { padcore_ring  block_ring } \
    #     -skip_via_on_pin {  standardcell } \
    #     -skip_via_on_wire_shape {  noshape   }\


    # addStripe 
    #     -nets {VSS VDD} \
    #     -layer met5 \
    #     -direction horizontal \
    #     -width 4 \
    #     -spacing 4 \
    #     -number_of_sets 4 \
    #     -start_from bottom \
    #     -start_offset 75 \
    #     -stop_offset 75 \
    #     -switch_layer_over_obs false \
    #     -max_same_layer_jog_length 2 \
    #     -padcore_ring_top_layer_limit met5 \
    #     -padcore_ring_bottom_layer_limit met1 \
    #     -block_ring_top_layer_limit met5 \
    #     -block_ring_bottom_layer_limit met1 \
    #     -use_wire_group 0 \
    #     -snap_wire_center_to_grid None

    # Power Rails
    setSrouteMode -viaConnectToShape { noshape }
    sroute -connect { blockPin padPin padRing corePin floatingStripe } -layerChangeRange { met1(1) met5(5) } -blockPinTarget { nearestTarget } -padPinPortConnect { allPort oneGeom } -padPinTarget { nearestTarget } -corePinTarget { firstAfterRowEnd } -floatingStripeTarget { blockring padring ring stripe ringpin blockpin followpin } -allowJogging 1 -crossoverViaLayerRange { met1(1) met5(5) } -nets { VDD VSS } -allowLayerChange 1 -blockPin useLef -targetViaLayerRange { met1(1) met5(5) }

    # Do not copy stripe width/spacing without checking local technology rules.
    report_area > $::REPORT_DIR/03_power_area.rpt
    saveDesign db/03_power.enc
}

# run a useful congestion experiment in Innovus: 1-Adjust stripe layers or pitch, 2-Reduce utilization or spread a hotspot
proc doPlaceCells {} {
    # # Typical placement concept:
    # place_opt_design # New Innovus UI

    # Old Innovus UI
    placeDesign

    set rpt_name "04_place"
    doReports $rpt_name
    saveDesign db/${rpt_name}.enc
}

proc doPreCTS {} {
    timeDesign -preCTS

    # Typical pre-CTS optimization concept:
    optDesign -preCTS

    set rpt_name "05_prects"
    doReports $rpt_name
    saveDesign db/${rpt_name}.enc
}

proc doClockTreeSynthesis {} {
    # Use these two commands after placement is done
    set_ccopt_property buffer_cells { CLKBUF* }
    set_ccopt_property inverter_cells { CLKINV* CLKAND* }
    
    # Modern Innovus CTS is commonly handled through CCOpt.
    # Typical concepts:
    create_ccopt_clock_tree_spec
    ccopt_design

    set rpt_name "06_cts"
    doReports $rpt_name 1
    saveDesign db/${rpt_name}.enc

    setAnalysisMode -analysisType onChipVariation
    optDesign -postCTS -hold
    timeDesign -postCTS -hold -outDir $::REPORT_DIR/07_postcts_timeDesign.rpt

    set rpt_name "07_postcts"
    doReports $rpt_name 1
    saveDesign db/${rpt_name}.enc
}

proc doRoutingDesign {} {
    
    routeDesign -globalDetail

    extractRC
    rcOut -spef $::REPORT_DIR/08_route_rc.spef

    set rpt_name "08_route"
    doReports $rpt_name 1
    saveDesign db/${rpt_name}.enc
}

proc doPostRouteOptimization {} {
    optDesign -postRoute -hold

    extractRC
    rcOut -spef $::REPORT_DIR/09_postroute_rc.spef

    set rpt_name "09_postroute"
    doReports $rpt_name 1
    saveDesign db/${rpt_name}.enc

    timeDesign -postRoute -outDir $::REPORT_DIR/09_postroute_timeDesign.rpt
}

proc doFinalChecks {} {
    set rpt_name "10_verify"
    verify_drc > $::REPORT_DIR/${rpt_name}DRC.rpt
    verifyConnectivity -type all > $::REPORT_DIR/${rpt_name}LVS.rpt
}

proc doBuildAll {} {
    doBuild 0
}

proc doBuild {fromStep} {
    if {$fromStep < 1} {
        doInitDesign
    }
    if {$fromStep < 2} {
        doFloorPlan
    }
    if {$fromStep < 3} {
        doPowerPlan
    }
    if {$fromStep < 4} {
        doPlaceCells
    }
    if {$fromStep < 5} {
        doPreCTS
    }
    if {$fromStep < 6} {
        doClockTreeSynthesis
    }
    if {$fromStep < 7} {
        doRoutingDesign
    }
    if {$fromStep < 8} {
        doPostRouteOptimization
    }
    if {$fromStep < 9} {
        doFinalChecks
    }
    doCompareRuns
}

proc doReload {} {
    puts "Reloading script: $::script_path"
    source $::script_path
}