# PresentEnc: RTL to layout flow (Genus + Innovus + Xcelium)

## Template setup

| Folder | Content |
|---|---|
| `rtl/vhdl/` | synthesizable RTL |
| `rtl/sim/` | testbenches `test_<NAME>.sv` |
| `constraints/` | SDC `<DESIGN>_typ.sdc` |
| `scripts/` | Genus (`genus.tcl`, `synthesis_mmmc.tcl`), Innovus (`innovus.tcl`, `environment.tcl`, `mmmc.tcl`), shared helpers (`utils.tcl`) |
| `utils/compare.py` | run comparison page (`scratch/comparrison.html`) |
| `work_live/` | current run (not saved) |
| `work_<N>/` | saved runs |
| `sim/` | SimVision layouts `test_<NAME>.svcf`; `sim/out/` simulation output |

What to change for a new design:

| What | Where |
|---|---|
| Top module / entity name | `DESIGN` in [scripts/genus.tcl:1](scripts/genus.tcl#L1) **and** `TOP` in [scripts/environment.tcl:1](scripts/environment.tcl#L1) |
| RTL directory | `RTL_DIR` in [Makefile:32](Makefile#L32) (or `make ... RTL_DIR=<dir>`) |
| RTL files | `RTL` in [Makefile:33](Makefile#L33): VHDL packages before the files that use them, otherwise any order (also not the instantiation order) |
| RTL language | nothing: chosen by extension, `.vhd`/`.vhdl` VHDL, `.v` Verilog, `.sv` SystemVerilog (Genus and xrun) |
| Clock period, I/O delays | [constraints/PresentEnc_typ.sdc:5](constraints/PresentEnc_typ.sdc#L5) (file name `<DESIGN>_typ.sdc`, see [scripts/genus.tcl:9](scripts/genus.tcl#L9); clock port `clk`) |
| Pin placement | `doPinPlacement` in [scripts/innovus.tcl:80](scripts/innovus.tcl#L80): the pin names are PresentEnc's (`plaintext`, `key`, `ciphertext`, `clk reset start ready`), rewrite them |
| Floorplan density / aspect ratio | `floorPlan -site CoreSite -r <aspect> <density> ...` in [scripts/innovus.tcl:98](scripts/innovus.tcl#L98) |
| Power ring / stripes | `doPowerPlan` in [scripts/innovus.tcl:115](scripts/innovus.tcl#L115) |
| Genus mode | `mode_MMMC`, `mode_physical` in [scripts/genus.tcl:11](scripts/genus.tcl#L11) |
| PDK / libraries | `SKY130_DIR` in [scripts/genus.tcl:2](scripts/genus.tcl#L2) and [scripts/environment.tcl:3](scripts/environment.tcl#L3); single library (non-MMMC Genus) `LIB` in [scripts/genus.tcl:4](scripts/genus.tcl#L4) |
| Corners | [scripts/synthesis_mmmc.tcl:6](scripts/synthesis_mmmc.tcl#L6) (Genus), [scripts/mmmc.tcl:7](scripts/mmmc.tcl#L7) (Innovus) |
| Testbench | `rtl/sim/test_<NAME>.sv`, e.g. [rtl/sim/test_PresentEnc.sv](rtl/sim/test_PresentEnc.sv) (see Simulation) |

## Simulation
What to set up:
1. **RTL files**: list them in the `Makefile`, variable `RTL` (see Template setup).
2. **Testbench**: `rtl/sim/test_<NAME>.sv`, with `module test_<NAME>`.
   It must print `TEST PASSED` when everything is OK and end with `$finish`.

Then:

```sh
make sim_PresentEnc      # run xrun in sim/out/test_PresentEnc/, prints PASS/FAIL
make waves_PresentEnc    # open SimVision on the waveforms
```

To save the SimVision layout (signals, groups, zoom...):
1. In SimVision: **File > Save Command Script...**
2. Save it as `sim/test_PresentEnc.svcf` (in the project, not in `sim/out/`)

`make waves_PresentEnc` loads it automatically when it exists. Commit it to keep it.


## Place and Route

### Critical path and path skew
After CTS the flow writes `reports/<stage>_timing_full_clock.rpt`
(`report_timing -path_type full_clock -max_paths 1`): the critical path plus the
clock path of both flops. Example from work_17 (`09_postroute`):

```
Path 1: VIOLATED Setup Check with Pin regKey_reg_reg[8]/CK
Endpoint:   regKey_reg_reg[8]/D (^) checked with  leading edge of 'clk'   <- CAPTURE flop
Beginpoint: count_cnt_reg[3]/Q  (^) triggered by  leading edge of 'clk'   <- LAUNCH flop
Path Groups: {reg2reg}
Analysis View: SETUP
Other End Arrival Time          0.203    <- clock at the capture CK (= (C) below)
- Setup                         0.119    <- setup time of the capture flop
+ Phase Shift                   2.100    <- clock period
- Uncertainty                   0.045
= Required Time                 2.139    <- the data must arrive by here
- Arrival Time                  2.395    <- the data arrives here (critical path delay)
= Slack Time                   -0.256    <- Required - Arrival
     Clock Rise Edge                      0.000
     + Source Insertion Delay            -0.195    <- latency added by Innovus, NOT a cell
     = Beginpoint Arrival Time           -0.195
     Timing Path:                                  <- launch clock + data path
     +---------------------------------------------------------------------------+
     |      Instance       |     Arc     |   Cell   | Delay | Arrival | Required |
     |                     |             |          |       |  Time   |   Time   |
     |---------------------+-------------+----------+-------+---------+----------|
     |                     | clk ^       |          |       |  -0.195 |   -0.451 |
     | CTS_ccl_a_buf_00007 | A ^ -> Y ^  | CLKBUFX8 | 0.200 |   0.005 |   -0.251 |  <- (L) clock buffer
     | count_cnt_reg[3]    | CK ^ -> Q ^ | DFFRX4   | 0.689 |   0.694 |    0.438 |  <- launch flop: data starts
     | FE_RC_2_0           | A ^ -> Y v  | NOR2X4   | 0.087 |   0.781 |    0.526 |
     | FE_RC_1969_0        | A v -> Y ^  | NAND2X2  | 0.080 |   0.862 |    0.606 |
     | FE_RC_1968_0        | B ^ -> Y v  | NOR2X2   | 0.065 |   0.927 |    0.671 |
     | FE_RC_1967_0        | B v -> Y ^  | NOR2X2   | 0.153 |   1.080 |    0.824 |
     | FE_OCPC100_n_247    | A ^ -> Y ^  | BUFX16   | 0.486 |   1.566 |    1.310 |
     | g13473__9315        | S0 ^ -> Y ^ | MX2X1    | 0.617 |   2.182 |    1.927 |
     | FE_RC_890_0         | B ^ -> Y v  | NAND2X2  | 0.129 |   2.311 |    2.055 |
     | FE_RC_973_0         | B v -> Y ^  | NAND2X1  | 0.084 |   2.395 |    2.139 |
     | regKey_reg_reg[8]   | D ^         | DFFRX4   | 0.000 |   2.395 |    2.139 |  <- data at capture D
     +---------------------------------------------------------------------------+
     Clock Rise Edge                      0.000
     = Beginpoint Arrival Time            0.000
     Other End Path:                               <- capture clock path
     +--------------------------------------------------------------------------+
     |      Instance       |    Arc     |   Cell   | Delay | Arrival | Required |
     |                     |            |          |       |  Time   |   Time   |
     |---------------------+------------+----------+-------+---------+----------|
     |                     | clk ^      |          |       |   0.000 |    0.256 |
     | CTS_ccl_a_buf_00003 | A ^ -> Y ^ | CLKBUFX8 | 0.201 |   0.201 |    0.457 |  <- clock buffer
     | regKey_reg_reg[8]   | CK ^       | DFFRX4   | 0.003 |   0.203 |    0.459 |  <- (C) clock at capture CK
     +--------------------------------------------------------------------------+
```

**How to compute the path skew** (skew = when the clock reaches the capture flop
− when it reaches the launch flop):

1. **Launch clock**: in `Timing Path`, add the `Delay` of the rows from `clk ^`
   down to the launch flop (only the clock buffers, not the flop itself):
   `0.200` (L).
2. **Capture clock**: last `Arrival Time` of `Other End Path`, i.e. the `CK ^` row
   of the capture flop: `0.203` (C).
3. **Skew = C − L = 0.203 − 0.200 = 0.003 ns.**

Use the `Delay` column for the launch side, not the `Arrival Time` column:
the launch arrivals include the `-0.195` source latency, the capture ones do not.

## Commands

### make (from the project root)

| Command | What it does |
|---|---|
| `make all` | `synth` + `pnr` + `save` + `compare` |
| `make synth [FORCE=1]` | Genus in a new `work_live/` (refuses if `work_live` exists, unless `FORCE=1`) |
| `make pnr [FORCE=1] [FROM=work_N]` | Innovus full flow in `work_live/` (refuses if a P&R exists, unless `FORCE=1`, which deletes the old one); `FROM` takes the netlist of `work_N` |
| `make save` | `work_live/` → `work_<N+1>/`, creates an empty `note.md` |
| `make discard` | deletes `work_live/` |
| `make compare` | regenerates `scratch/comparrison.html` |
| `make genus` | interactive Genus in `work_live/` (`source ../scripts/genus.tcl` runs the synthesis) |
| `make innovus` | interactive Innovus in `work_live/` with `innovus.tcl` loaded (commands below) |
| `make sim_<NAME>` | simulates `rtl/sim/test_<NAME>.sv`, prints PASS/FAIL |
| `make waves_<NAME>` | SimVision on the last `sim_<NAME>` |

`synth` and `pnr` stop `make` with an error if the tool flow fails.

### Innovus console (`make innovus`)

| Command | What it does |
|---|---|
| `doBuildAll` | whole flow, then comparison |
| `doBuild <N>` | flow from step N: 0 init, 1 floorplan, 2 power, 3 place, 4 pre-CTS, 5 CTS, 6 route, 7 post-route, 8 DRC/LVS. For N > 0 restore the previous stage first: `restoreDesign db/<stage>.enc.dat PresentEnc` |
| `doInitDesign`, `doFloorPlan`, `doPowerPlan`, `doPlaceCells`, `doPreCTS`, `doClockTreeSynthesis`, `doRoutingDesign`, `doPostRouteOptimization`, `doFinalChecks` | one step each |
| `doReports <name> [1]` | all reports as `reports/<name>_*.rpt` (`1` = also clock-tree reports) |
| `doReload` | reloads `innovus.tcl` after editing it |
| `doCompareRuns` | regenerates the comparison page |
| `doDelete` | frees the loaded design |