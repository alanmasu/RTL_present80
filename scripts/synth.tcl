# Batch entry point for Genus (make synth): full flow, exit 1 on any error so make stops.
if {[catch {source ../scripts/genus.tcl} err]} {
    puts "FLOW ERROR: $err"
    exit 1
}
exit 0
