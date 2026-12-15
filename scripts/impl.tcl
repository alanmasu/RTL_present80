# Batch entry point for Innovus (make pnr): full flow, exit 1 on any error so make stops.
set SCRIPT_PATH [file normalize [info script]]
set SCRIPT_DIR  [file dirname $SCRIPT_PATH]

if {[catch {source $SCRIPT_DIR/innovus.tcl; doBuildAll} err]} {
    puts "FLOW ERROR: $err"
    exit 1
}
exit 0
