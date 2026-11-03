# RZ301 EP4CE6 board reference

Use this reference for `processor/Processor_home_testing/` only.

## Verified target

- Family: Cyclone IV E
- Device: `EP4CE6E22C8`
- On-board oscillator: 50 MHz on `PIN_23`
- General board I/O used by the vendor examples: `3.3-V LVTTL`
- Configuration device in the basic vendor examples: EPCS4
- Unused pins: reserve as input tri-stated

One old vendor example selects `EP4CE10E22C8`; the remaining basic and
peripheral examples, the bundle name, and the supplied board material identify
the home target as EP4CE6. If the physical FPGA marking differs, the marking
wins and the project must be reviewed before compilation or programming.

### Photographed board, 2026-10-26

The user's new close-up reads **EP4CE10E22C8N** on an OMDAZZ board. This
overrides the EP4CE6 assumption for that physical board, not the device of
existing baseline projects. Quartus device for a new physical revision must
be EP4CE10E22C8; do not program the EP4CE6 virtual-fit SOF onto it. No physical
EP4CE10 fit or electrical test was performed in that 2026-10-26 documentation update.

On 2026-11-02, a separate SoftwareOS_EP4CE10.qpf/qsf was created and compiled:
EP4CE10E22C8, physical pins below, VIRTUAL_SPI=0, kernel ROM/RAM MIF parameters.
Fit/internal timing passed:3469/10320LEs,196608/423936 memorybits, setupmin0.551ns,
holdmin0.166ns; zero virtualpins. Baseline SoftwareOS.qsf is unchanged. External
SPI is still excluded by the inherited SDC: no cable/converter qualification or
board programming was performed. User supplied a successful UNO upload log onCOM9.

The wiring guide selects P1 labels 11/7/2/3 for CS/MOSI/SCK/MISO, respectively.
With USB/display above the FPGA, P1 is the upper horizontal yellow header:
11 = column 3 upper, 7 = column 4 upper, 2 = column 5 upper, 3 = column 5 lower.
Columns include the leftmost 5V and 3V3; GND is at the far right. The silkscreen
numbers identify FPGA pins, not header contact indices. These lines share
LCD D7/D6/D4/D3 in the [OMDAZZ pin table](https://raw.githubusercontent.com/DmitryZlobec/yrv-omdazz/main/Plus/boards/omdazz/omdazz_pinout.jpg);
leave LCD/J4 disconnected. These assignments are now applied in the separate
SoftwareOS_EP4CE10.qsf, not in the virtual baseline QSF.
See [HARDWARE.md](../../../../operating_system/target/HARDWARE.md) for photos,
voltage conversion and required physical-revision assignments/validation.

## Core user-interface pins

The vector mappings below follow the indexing used by the vendor example QSFs.

| Function | Top-level signal | FPGA location |
|---|---|---|
| 50 MHz clock | `CLOCK_50` | `PIN_23` |
| Reset button | `RESET_N` or documented equivalent | `PIN_25` |
| User input 0 | `KEY[0]` | `PIN_88` |
| User input 1 | `KEY[1]` | `PIN_89` |
| User input 2 | `KEY[2]` | `PIN_90` |
| User input 3 | `KEY[3]` | `PIN_91` |
| LED 0 / physical LED4 | `LED[0]` | `PIN_87` |
| LED 1 / physical LED3 | `LED[1]` | `PIN_86` |
| LED 2 / physical LED2 | `LED[2]` | `PIN_85` |
| LED 3 / physical LED1 | `LED[3]` | `PIN_84` |
| Digit select 0 / DIG1 | `DIG[0]` | `PIN_133` |
| Digit select 1 / DIG2 | `DIG[1]` | `PIN_135` |
| Digit select 2 / DIG3 | `DIG[2]` | `PIN_136` |
| Digit select 3 / DIG4 | `DIG[3]` | `PIN_137` |
| Segment 0 | `SEG[0]` | `PIN_128` |
| Segment 1 | `SEG[1]` | `PIN_121` |
| Segment 2 | `SEG[2]` | `PIN_125` |
| Segment 3 | `SEG[3]` | `PIN_129` |
| Segment 4 | `SEG[4]` | `PIN_132` |
| Segment 5 | `SEG[5]` | `PIN_126` |
| Segment 6 | `SEG[6]` | `PIN_124` |
| Segment 7 / decimal point | `SEG[7]` | `PIN_127` |

The vendor material labels `PIN_88..91` both as keys and dial switches. Treat
them as one four-bit input bank unless the physical board or a measured test
proves that the specific revision exposes distinct controls.

## Relevant QSF form

Use explicit assignments rather than relying on fitter defaults:

```tcl
set_global_assignment -name FAMILY "Cyclone IV E"
set_global_assignment -name DEVICE EP4CE6E22C8
set_global_assignment -name STRATIX_DEVICE_IO_STANDARD "3.3-V LVTTL"
set_global_assignment -name RESERVE_ALL_UNUSED_PINS "AS INPUT TRI-STATED"
set_location_assignment PIN_23 -to CLOCK_50
```

If a peripheral requires a different voltage standard, verify it against the
schematic and apply a per-pin or per-interface assignment rather than changing
unrelated board I/O. The supplied LM75A example is a known exception that uses
2.5 V.

## Differences from the university board

The university top level cannot be pinned unchanged:

- RZ301 has a multiplexed four-digit display: four digit-select lines and eight
  shared segment lines. The DE2-115 wrapper drives eight independent groups of
  seven segment lines.
- RZ301 provides four shared key/switch inputs plus a reset button, not the
  DE2-115 `SW[17:0]` interface.
- The home FPGA has far fewer logic elements and package pins. Internal
  `output_value[31:0]` and `pc[31:0]` buses must not be left as physical
  top-level outputs.

## Home processor interaction contract

The home wrapper uses the following verified project contract:

- `RESET_N` on `PIN_25` is the dedicated active-low processor reset.
- `KEY[2:0]` is an unsigned value from 0 through 7 and is zero-extended to
  32 bits before entering the processor core.
- `KEY[3]` is the active-low submit/strobe input. The existing control unit
  keeps an `IN` instruction blocked until it observes the submit signal's
  1-to-0 transition; do not replace this with automatic acknowledgement.
- Manual clock gating from the DE2-115 wrapper is not exposed on the RZ301.
- The four-digit display shows the processor `OUT` value using the board's
  multiplexed, active-low digit and segment lines.
- The single assigned LED is active-low and indicates the processor's
  conditional write signal.

## Validation

- QSF device, family, top-level entity, and source list agree.
- Every QSF `-to` target resolves to a top-level port.
- No physical pin is assigned more than once.
- Clock is on `PIN_23` and constrained to a 20 ns period in an SDC.
- Fitter reports no automatically placed user I/O and no incompatible I/O-bank
  voltage assignments.
- EP4CE6 resource usage fits with margin.
- Display digit order, segment order, and active polarity are confirmed on
  hardware with a minimal display test before processor output is trusted.
- Reset and user-input polarity are confirmed with a minimal bring-up test.
- An `IN` test proves that the PC remains blocked before submit, captures only
  values 0 through 7, and resumes on a new active-low submit event.

## Current C-minus software OS profile

Shell textual de2026-11-02: SoftwareOS_Shell_EP4CE10.qpf/qsf seleciona o mesmo
SoftwareOS.v com ROM_ADDR_WIDTH13, imagens target/build-shell, EP4CE10 e mesmo
P1 11/7/2/3. Demo SoftwareOS_EP4CE10 continua ROM4096/build. O parametro do
wrapper tem default12 para preservar esse perfil. Shell usa FITTER_EFFORT
STANDARD FIT: Auto Fit inicial violou setup(-0.125ns); Standard Fit passou
setup0.321ns/2.024ns e holdmin0.165ns,3454LEs/327680bitsRAM,zero virtualpins.
Nao afrouxou SDC nem alterou ISA. Fit nao comprova ensaio fisico da shell.
Uso: [SHELL.md](../../../../operating_system/target/SHELL.md).

`SoftwareOS.v/qsf/qpf/sdc` instantiates the original `integrated.v` datapath
with SOFTWARE_OS=1. Scheduling and filesystem run from compiled
`operating_system/target/kernel.cm`, not RTL/Python. RAM is2048x32, ROM4096x32.
CTX only transfers the context chosen by software; RX/TX/AVAIL expose FIFOs.
DIV uses an iterative execution unit to meet timing without changing the ISA.
The original branch/store pass-through operands bypass the arithmetic mux.
Legacy SOFTWARE_OS=0 preserves the original execution paths.

The virtual-pin fit passed at55% logic and71% memory in2026-10-15, but setup
margin is only0.058ns. Base and generated CPU clocks must both be checked;
no_clock=0 and a successful fit alone do not prove external SPI timing.
The physical P1 wiring selection from the 2026-10-26 photos is implemented in
SoftwareOS_EP4CE10.qpf/qsf since2026-11-02. Internal fit/timing passed; electrical
and external SPI bench acceptance remains mandatory. SoftwareOS.qpf is still
the EP4CE6 virtual baseline and must not be programmed on the pictured board.
Current instructions:
[software OS hardware guide](../../../../operating_system/target/HARDWARE.md).

## Historical microOS profile (rejected for the course)

`MicroOS.v/qsf/qpf/sdc` is an opt-in profile with a single 50 MHz clock,
banked task contexts, bounded 1024x32 RAM and static ROM programs. It does
not instantiate the legacy integrated core. KEY inputs do not submit console
values in this profile; console uses the UNO R3 SPI bridge. The display shows
the low 16 output bits in hexadecimal; LED is active-low instruction trace.

The checked-in SPI assignments are virtual and `VIRTUAL_SPI=1`. A physical
build requires four verified GPIO connector mappings, `VIRTUAL_SPI=0`, proper
3.3-V standards and a new fit/timing validation. Never program its virtual-pin
SOF onto the board. The physical connector positions remain unverified.
See [microOS contract](../../../../operating_system/CONTRACT.md).

## Preemptive C-minus profile (2026-11-02)

`PreemptOS_EP4CE10.qpf/qsf` targets the photographed EP4CE10E22C8N, the same
P1 11/7/2/3 and SDC as the cooperative physical profile. It requires the
separate `preempt_os_io` sketch (console version3) and preempt/build MIFs.
ROM8192 + RAM3072 + user cache512 occupies **46/46 M9K**, despite89% logical
memory bits. Do not increase RAM to4096 or treat logical bit slack as free RAM.
The C-minus kernel chooses PIDs; PREEMPT_OS adds mechanisms to the original
CPU, not a replacement scheduler core. New timing fixes in InstructionMemory
and PC_main are opt-in; old profiles remain default. Final internal fit/timing
passed; physical testing is pending. See
[preempt guide](../../../../operating_system/preempt/README.md) and its VALIDATION.md.

## Evidence provenance

This reference was curated from the vendor pin-information spreadsheet,
schematic V2.5, QSF examples, FAQ, and development-board manual. Those source
packages are external evidence and are intentionally not stored with the skill.
Request only the specific source document needed when the curated information is
insufficient. Do not copy e-books, drivers, build outputs, component-datasheet
collections, or module archives into the repository.
