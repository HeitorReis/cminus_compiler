# Software OS: corrected execution boundary

Requirement corrected on 2026-10-14: kernel code is C-minus compiled into the
FPGA ROM. The original ARM-like datapath remains the execution engine. The
previous hardware scheduler and PC filesystem do not satisfy this requirement.
They are historical prototypes, not the architecture of this profile.

## Ownership of decisions

- C-minus kernel: PCBs/states, selection of next task, cooperative yield,
  blocking/completion, file metadata/allocation/operations and user commands.
- FPGA: original ALU/registers/instruction formats/branches plus RAM sizing,
  context transfer assistance and nonblocking word RX/TX. No hardware task
  scheduler, PID bank, file provider or automatic time quantum.
- UNO R3: USB character I/O, reliable SPI link, block device in its EEPROM.
  No filesystem names, directories or process scheduling in the Arduino.
- PC: captures keyboard lines/displays text; it need not keep a disk image or
  dispatch service requests. Python model/peripheral classes are test benches.

## ISA additions (explicit SOFTWARE_OS parameter/profile)

Original 32-bit fields and existing operations remain unchanged. Type=10:

| Funct | Canonical assembly | Effect |
|---|---|---|
| 1 | ctx: rSave, rLoad | Transfer context to/from RAM selected by software. |
| 2 | rx: rResult | Return next word or 0xFFFFFFFF immediately if empty. |
| 3 | tx: rResult, rValue | Try enqueue; return 1 accepted or 0 busy. |
| 4 | avail: rResult | Return RX FIFO valid as 0/1 without consuming. |

Cond=0, Supp=0. CTX has Rd=0, Rh=rSave, Ro=rLoad; RX has Rh/Ro=0;
TX has Rh=rValue, Ro=0; AVAIL has Rh/Ro=0. Low five Operand2 bits are zero. Hardware-scheduled
SYS/Funct0 is not part of this software profile.

CTX snapshots all 32 registers, PC+1, dedicated link and flags into 35 words
at save base, then restores the 35 words at load base. It does not decide
which context to load. Invalid/partially overlapping regions return -14 in
r0 without memory mutation; identical save/load is legal. Valid ranges must
be within the 2048-word RAM. Restore PC is absolute, not per-task relocated.

## Memory and compilation

Console selection: the builder joins kernel.cm + demo.cm + scheduler.cm for
the integer demo (ROM4096), or kernel.cm + shell.cm + scheduler.cm with
--console shell (ROM8192). Same ISA and RAM2048, separate image directories and
physical Quartus revisions. Shell parsing, editor and file operations run only
in C-minus. See [text protocol and limits](SHELL_CONTRACT.md).

Single shared address space, 32 registers/32-bit words, word addressing.
Kernel and task functions link into a single image through the existing
front-end/IR/back-end. No dynamic loader, MMU, privilege isolation or preemption.

- Globals/literals: 64..1023, checked at build.
- Task 0 stack: 1024..1279; task 1:1280..1535; task 2:1536..1791.
- Kernel/main stack:1792..2047; initial SP/FP=2047.
- Context layout: registers0..31, PC32, link33, flags34.
- Initial task SP/FP and task entry PC are written by the C-minus kernel.
- hw_switch(save[], next[]), hw_poll(), hw_available(), hw_send(word), hw_entry(index) are
  compiler intrinsics. yield/input/output/file services are C-minus functions,
  not compiler builtins that bypass the kernel. Entry indices select the
  statically linked task0/task1/task2 functions.

Kernel checks hw_available before hw_poll. RX's empty fallback value is not
a sentinel in the application word stream: signed input -1 remains valid.

No claim of arbitrary-code isolation: original loads/stores use the shared
address space. Stack partitions are a software convention; bad pointers and
unbounded recursion can damage the kernel without additional hardware checks.
ROM depth/fitting must be measured from the compiled kernel, not inferred
from the previous microOS core fit. In SOFTWARE_OS only, DIV uses an iterative
execution unit and holds the instruction through result commit. This changes
latency, not the instruction/register ABI or scheduling policy. The legacy
profile keeps its original combinational unit. Division by zero is not a
defined, recoverable software exception in this original datapath profile;
kernel arithmetic only divides by nonzero constants. Do not claim arbitrary
program fault isolation from the successful kernel tests.

## Arduino word transport

SPI mode0, Arduino master125kHz, 8 bytes per CS-low transaction:
A5 5A flags wordLE32 crc8. CRC8 polynomial07/init0 over bytes0..6.
flags bit0 VALID, bit1 ACK last accepted peer sequence, bit2 own SEQ.
Initial own/last-RX sequence0, first pending word sequence1. Each direction
holds/retransmits its word until a valid peer ACK matches. Receiver enqueues
a changed sequence once, acknowledging only after acceptance. Full RX FIFO
does not accept/ACK a new word. CRC/header failures do not change state.
Snapshots are stable for the transaction. Empty polls carry ACKs as well.

Request word header: 0xC0000000 | operation<<16 | pid<<8 | token.
Response header: 0xD0000000 with identical lower24bits, then signed status.

| Operation | Request after header | Successful response after status0 |
|---|---|---|
| 1 INPUT | none | signed integer |
| 2 OUTPUT | integer | none |
| 3 READ_BLOCK | block index | 64 words, each a byte |
| 4 WRITE_BLOCK | block index +64 byte words | none |
| 5 FORMAT | none | none |
| 6 READLINE | none | 64 byte words, NUL/zero-padded |
| 7 WRITETEXT | length0..32 +32 byte words | none |
| 8 CONSOLE_INFO | none | version2 |
| 9 READLINE_PROMPT | length0..32 +32 byte words | 64 byte words, NUL/zero-padded |

An INPUT may stay pending while unrelated block/output commands advance.
One request per PID at a time, tokens matched by the C-minus kernel. FIFO
word acknowledgement is not a permanent application replay guarantee after
independent board reset: both ends must be reset into a known session.

## Persistent blocks and filesystem

UNO has only1024 bytes internal EEPROM. Two512-byte banks hold a versioned,
checksummed snapshot of seven64-byte logical blocks with a final commit marker.
FORMAT is explicit; corrupt storage must not be silently erased. The Arduino
offers raw blocks; metadata and filesystem policy belong to C-minus.
The planned compact layout reserves block0 for names/length/used metadata,
blocks1..4 for four files of at most64 bytes; remaining blocks reserved.
Exact delivered file API and restrictions must follow the compiled kernel
and its tests, not this capacity plan alone. EEPROM endurance/commit latency
are real limitations; it is not a high-throughput SD disk.
