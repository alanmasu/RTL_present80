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

# Write git.md: commit (or tag), uncommitted changes, how to check it out
proc doSaveGitInfo {} {
    set git [list env -u LD_LIBRARY_PATH git --git-dir=$::BASE_DIR/.git --work-tree=$::BASE_DIR]
    if {[catch {exec {*}$git rev-parse HEAD} hash]} {
        return
    }
    set ref $hash
    if {![catch {exec {*}$git describe --tags --exact-match HEAD} tag]} {
        set ref $tag
    }
    set dirty "no"
    if {[catch {exec {*}$git status --porcelain} changes] || $changes ne ""} {
        set dirty "YES (the exact scripts are in script_snapshots/)"
    }
    set fh [open $::WORK_DIR/git.md w]
    puts $fh "# Git\n"
    puts $fh "- Commit: `$ref`"
    puts $fh "- Uncommitted changes: $dirty"
    puts $fh "\nCheckout:\n"
    puts $fh "```sh\ngit checkout $ref\n```"
    close $fh
}

# Regenerate scratch/comparrison.html
proc doCompareRuns {} {
    if {[catch {exec env -u LD_LIBRARY_PATH -u PYTHONHOME -u PYTHONPATH \
            /usr/bin/python3 -u $::BASE_DIR/utils/compare.py $::BASE_DIR \
            >@ stdout 2>@ stderr} err]} {
        puts "WARNING: comparison failed: $err"
    }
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
        # Critical path with both clock paths (launch and capture "Other End Path"):
        # path skew = clock arrival at capture CK - clock arrival at launch CK
        report_timing -path_type full_clock -max_paths 1 > $::REPORT_DIR/${name}_timing_full_clock.rpt
    }
}
