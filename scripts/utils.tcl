# Helpers shared by genus.tcl and innovus.tcl.

# Copy the scripts used by this run into script_snapshots/<name>_<time>/
proc doSnapshot {name files} {
    set dir $::WORK_DIR/script_snapshots/${name}_[clock microseconds]
    file mkdir $dir
    foreach f $files {
        if {[file exists $f]} {
            file copy $f $dir/
        }
    }
}

# Write the current git commit hash into git.txt
proc doSaveGitHash {} {
    catch {exec env -u LD_LIBRARY_PATH git --git-dir=$::BASE_DIR/.git rev-parse HEAD > $::WORK_DIR/git.txt}
}

# Regenerate scratch/comparrison.html
proc doCompareRuns {} {
    exec env -u LD_LIBRARY_PATH -u PYTHONHOME -u PYTHONPATH \
        /usr/bin/python3 -u $::BASE_DIR/utils/compare.py $::BASE_DIR \
        >@ stdout 2>@ stderr
}

# ---- Innovus only ----

proc doCoreReport {name} {
    # Die and core: box, W x H, area
    redirect $::REPORT_DIR/${name}_core.rpt {
        puts "Die  box : [dbGet top.fPlan.box]"
        puts "Die  W x H: [dbGet top.fPlan.box_sizex] x [dbGet top.fPlan.box_sizey]"
        puts "Die  area: [dbGet top.fPlan.box_area]"
        puts "Core box : [dbGet top.fPlan.coreBox]"
        puts "Core W x H: [dbGet top.fPlan.coreBox_sizex] x [dbGet top.fPlan.coreBox_sizey]"
        puts "Core area: [dbGet top.fPlan.coreBox_area]"
    }
}

proc doReports {name {withCTS 0}} {
    report_area > $::REPORT_DIR/${name}_area.rpt
    report_timing -max_paths 20 > $::REPORT_DIR/${name}_timing_setup.rpt
    report_timing -max_paths 20 -early > $::REPORT_DIR/${name}_timing_hold.rpt
    reportCongestion -overflow > $::REPORT_DIR/${name}_congestion_overflow.rpt
    reportCongestion -hotSpot > $::REPORT_DIR/${name}_congestion_hotspot.rpt
    report_constraint -all_violators > $::REPORT_DIR/${name}_constraint.rpt
    # WNS/TNS/violating paths, setup and hold
    report_analysis_summary > $::REPORT_DIR/${name}_analysis_summary.rpt
    # Core/chip area, std cell area, utilization
    summaryReport -noHtml -outfile $::REPORT_DIR/${name}_summary.rpt
    doCoreReport $name
    report_power -outfile $::REPORT_DIR/${name}_power.rpt
    if {$withCTS == 1} {
        report_clock_tree > $::REPORT_DIR/${name}_clock_tree.rpt
        # Insertion delay and skew
        report_ccopt_skew_groups -file $::REPORT_DIR/${name}_skew_groups.rpt
    }
}
