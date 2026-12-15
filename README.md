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
