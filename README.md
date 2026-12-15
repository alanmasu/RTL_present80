# Design Process description
## Synth
1) I syntetized the design without optimization targeting 1.1ns slack (work_1)
2) I tryed using less time (0.9ns) but with maximum optimization -> FAILED: WNS < 0 (commit #1687e0a354af316fc7e18196f1bc00d4d48e563e)

## Impl
3) I tried with 50% opt aspect ratio 1 -> FAILED: WNS -1.060ns / Utilization 80.2% (work_2)
4) I tried with 20% opt aspect ratio 1 -> FAILED: WNS -0.977ns / Utilization 38.7% (work_3)

## Simulation
Testbenches are `rtl/sim/test_<NAME>.sv` (module `test_<NAME>`).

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
