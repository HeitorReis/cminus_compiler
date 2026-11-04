create_clock -name CLOCK_50 -period 20.000 [get_ports {CLOCK_50}]
# CPU_HALF_PERIOD=2500. Update this divide if overriding the top parameter.
set cpu_register [get_registers {cpu_clock}]
if {[get_collection_size $cpu_register] != 1} {
    error "SoftwareOS requires exactly one constrained cpu_clock register"
}
create_generated_clock -name CPU -source [get_ports {CLOCK_50}] -divide_by 5000 $cpu_register
derive_clock_uncertainty
# Virtual external SPI timing is not board qualification.
set_false_path -from [get_ports {RESET_N SPI_SCK SPI_MOSI SPI_CS_N}]
set_false_path -to [get_ports {SPI_MISO LED DIG[*] SEG[*]}]
