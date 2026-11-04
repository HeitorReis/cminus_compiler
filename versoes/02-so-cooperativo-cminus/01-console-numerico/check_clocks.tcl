project_open SoftwareOS_EP4CE10
create_timing_netlist
read_sdc
update_timing_netlist
if {[get_collection_size [get_clocks CPU]] != 1} {error {CPU clock missing}}
if {[get_collection_size [get_clocks CLOCK_50]] != 1} {error {base clock missing}}
report_clocks -file software_os_ep4ce10_output/clocks.txt
report_sdc -ignored -file software_os_ep4ce10_output/ignored_sdc.txt
check_timing -file software_os_ep4ce10_output/timing_checks.txt
report_ucp -file software_os_ep4ce10_output/unconstrained_paths.txt
delete_timing_netlist
project_close
