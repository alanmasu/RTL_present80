set_units -time ns
set_units -capacitance pF

# Clock specification
set CLK_PERIOD 2.1

create_clock -name clk \
    -period $CLK_PERIOD [get_ports clk]

# Clock uncertainty
set_clock_uncertainty -setup 0.045 [get_clocks clk]
set_clock_uncertainty -hold  0.020 [get_clocks clk]

# Data inputs (exclude clock)
set DATA_INPUTS [remove_from_collection \
    [all_inputs] [get_ports clk]]

# Input timing
set_input_delay -max 0.09 -clock clk $DATA_INPUTS
set_input_delay -min 0.00 -clock clk $DATA_INPUTS

# Output timing
set_output_delay -max 0.09 -clock clk [all_outputs]
set_output_delay -min 0.00 -clock clk [all_outputs]

# Electrical constraints
set_input_transition 0.05 $DATA_INPUTS
set_load 0.010 [all_outputs]