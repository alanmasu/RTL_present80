# Version:1.0 MMMC View Definition File
# Do Not Remove Above Line

# Read lib
# Also known as bc
create_library_set -name LIB_FF -timing $SKY130_DIR/sky130_scl_9T_0.1.2/sky130_scl_9T/lib/sky130_ff_1.98_0_nldm.lib

# Also known as wc
create_library_set -name LIB_SS -timing $SKY130_DIR/sky130_scl_9T_0.1.2/sky130_scl_9T/lib/sky130_ss_1.62_125_nldm.lib

# Also known as nc
create_library_set -name LIB_TT -timing $SKY130_DIR/sky130_scl_9T_0.1.2/sky130_scl_9T/lib/sky130_tt_1.8_25_nldm.lib

# Operating conditions
create_opcond -name OP_FF -process 1.0 -voltage 1.98 -temperature 0
create_opcond -name OP_SS -process 1.0 -voltage 1.62 -temperature 125
create_opcond -name OP_TT -process 1.0 -voltage 1.8 -temperature 25

# Timing conditions
create_timing_condition -name TC_FF -opcond OP_FF -library_sets { LIB_FF }
create_timing_condition -name TC_SS -opcond OP_SS -library_sets { LIB_SS }
create_timing_condition -name TC_TT -opcond OP_TT -library_sets { LIB_TT }

# Creating RC corners
create_rc_corner -name RC_TYP \
    -qrc_tech "$SKY130_DIR/sky130_release_0.1.0/quantus/extraction/typical/qrcTechFile" \
    -temperature 25

# Creating Delay corners
create_delay_corner -name DC_SETUP \
    -early_timing_condition TC_SS \
    -late_timing_condition TC_SS \
    -early_rc_corner RC_TYP \
    -late_rc_corner RC_TYP

create_delay_corner -name DC_HOLD \
    -early_timing_condition TC_FF \
    -late_timing_condition TC_FF \
    -early_rc_corner RC_TYP \
    -late_rc_corner RC_TYP

# Constraining
create_constraint_mode -name FUNC -sdc_files $SDC_FILE

# Creating analysis views
create_analysis_view -name SETUP -constraint_mode FUNC -delay_corner DC_SETUP
create_analysis_view -name HOLD  -constraint_mode FUNC -delay_corner DC_HOLD

set_analysis_view -setup SETUP -hold HOLD