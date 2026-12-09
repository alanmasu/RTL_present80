set SCRIPT_PATH [file normalize [info script]]
set SCRIPT_DIR  [file dirname $SCRIPT_PATH]
source $SCRIPT_DIR/innovus.tcl

doBuildAll

exit 0