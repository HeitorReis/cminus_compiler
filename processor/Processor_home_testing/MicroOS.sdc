create_clock -name CLOCK_50 -period 20.000 [get_ports {CLOCK_50}]
derive_clock_uncertainty
# Async controls terminate at input synchronizers. SPI external timing is not
# qualified by this virtual-pin fit profile.
set_false_path -from [get_ports {RESET_N SPI_SCK SPI_MOSI SPI_CS_N KEY[*]}]
set_false_path -to [get_ports {SPI_MISO DIG[*] SEG[*] LED}]
