# microOS v1: execution and transport contract

> Historical prototype: RTL scheduling and PC filesystem provider, rejected
> for the course. Not the current software OS ABI or a wiring guide. Current:
> [C-minus contract](target/CONTRACT.md), [usage](target/USAGE.md) and
> [hardware wiring](target/HARDWARE.md).

Implementation contract, distinct from the legacy single-program profile.
Target: home Cyclone IV EP4CE6E22C8, Arduino UNO R3. No preemption.

## Execution

- Up to four static programs in one ROM image, initially 4096 x 32-bit words.
- Each program has a ROM base/length and a LOCAL word-addressed PC. Register
  branch targets and software return addresses are local to that program.
- Shared physical data RAM: 1024 x 32-bit words. Words 0..127 are reserved.
  PID 0..3 gets 224 words at physical base `128 + pid * 224`.
- Task loads/stores use LOCAL data addresses 0..223, translated by the core.
  Stack grows down through 0..63, initialized at 63. Globals/literals start
  at 64. No modulo wrapping of invalid code/data addresses.
- Context includes all 32 registers, dedicated link, local PC, Z/N flags.
  r28 is software return, r29 SP, r31 FP; they are ordinary saved registers.
- State: UNUSED=0, READY=1, RUNNING=2, BLOCKED=3, TERMINATED=4.
- Round-robin from current PID + 1 on yield, blocking, termination or fault.
  No instruction budget causes a switch. An idle CPU accepts completions.
- Invalid instruction/address or division by zero terminates the offending
  task with an observable error. This is a checked educational profile,
  not a privilege boundary or a claim of arbitrary-code isolation.
- Reaching main's end terminates the task. Legacy ret loops remain legacy.
- File data cannot change executable ROM. Starting a task restarts one of
  the static installed programs, with cleared context and its RAM partition.
- Builder exports `rom.hex/mif` (4096 words), `ram.hex/mif` (1024 physical
  words including reserved 0..127) and `manifest.json` with program base,
  length, words and local data. Reset initialization and START use the same
  immutable data image. Physical RTL starts UNUSED; the host issues START.

## Voluntary service instruction

`sys: N` encodes Cond=0000, Type=10, Supp=00, Funct=0000,
Rd=Rh=0, Operand2=unsigned service ID 0..1023. Other reserved bits must be zero.
Conditional forms may be added only with coordinated model/RTL tests.
Arguments r1/r2/r3; return r0 (signed negative errno on error).
All other registers/link/flags survive the service; PC resumes at PC+1.
Unknown service terminates the task with ENOSYS=-38. Legacy IN/OUT in this
profile produce services 3/4; IN completes its encoded destination register,
OUT preserves registers. Their unused event arguments are zero.

| ID | Service | Arguments | Result |
|---|---|---|---|
| 0 | yield | none | 0; move to next ready task |
| 1 | exit | r1=code | terminated; no return |
| 2 | getpid | none | current PID |
| 3 | input | none | signed console integer; may block |
| 4 | output | r1=integer | 0 after console accepts integer |
| 5 | open | r1=name address, r2=mode | fd; mode 0 read, 1 create/truncate, 2 append |
| 6 | read | r1=fd, r2=buffer address, r3=byte count | count |
| 7 | write | r1=fd, r2=buffer address, r3=byte count | count |
| 8 | close | r1=fd | 0 |
| 9 | remove | r1=name address | 0 |
| 10 | rename | r1=old name address, r2=new name address | 0 |

FD 0/1 reserved for console, at most two file handles per task (2/3).
Strings/buffers: one byte in each 32-bit RAM word, checked 0..255.
Names: ASCII, at most 16 bytes plus zero terminator; no path separators.
File calls cross to the external service provider; the FPGA retains task
state and memory ownership. Pending I/O blocks only its requesting task.
Transport/backends must not be called a kernel running on the target CPU.

## SPI/serial frames

Frame: `A5 5A version opcode sequence length payload crc_lo crc_hi`.
Version=1. Sequence and length are 8-bit. Payload max48 bytes.
CRC16-CCITT polynomial0x1021 init0xFFFF, over version through payload.
USB UART:115200 baud. SPI mode0, Arduino master, initial clock125kHz.
FPGA PHY synchronizes SCK/MOSI/CS to CLOCK_50. At least4 CLOCK_50 cycles
per SPI half period. MISO releases electrically when CS_N=1.
SPI transactions transfer64 bytes; zero pad after one complete frame.
Response prepared after a command is read in a later POLL transaction.
Commands use sequence echoed in response; duplicate retries do not repeat
side effects. Host timeout and bounded retries are explicit, no infinite wait.
Successful response opcode is request|0x80; failure is opcode0xFF with signed
errno i32 payload. Empty POLL is opcode0, sequence0, length0. Queue pressure
leaves requests retryable without overwriting the outstanding command/reply.

| Opcode | Request payload | Response payload |
|---|---|---|
| 0x00 POLL | empty | next queued response/event or empty POLL |
| 0x01 STATUS | empty | per task: state u8, PC u32, exit_code i32 (4 records) |
| 0x02 START | pid u8 | errno i32 |
| 0x03 REG_READ | pid u8, register u8 (0..31,32=PC,33=link,34=flags) | value u32 |
| 0x04 MEM_READ | pid u8, local addr u16, count u8 (1..10) | words u32 |
| 0x05 MEM_WRITE | pid u8, local addr u16, count u8, words u32 | errno i32 |
| 0x06 COMPLETE | pid u8, token u8, return i32 | errno i32 |
| 0x07 EVENT | empty (query) | pid u8, token u8, service u16, r1/r2/r3 u32 |

Multi-byte integers little-endian. Token identifies a task's outstanding
I/O generation; reset/start invalidates old tokens. Event stays pending until
matching COMPLETE. EVENT queries rotate among pending tasks to avoid starvation.
MEM_WRITE is permitted only for BLOCKED/UNUSED/TERMINATED tasks; diagnostic
writes never race a running process. Read/write/complete validate PID and range.
Malformed frames, unsupported opcodes and queue pressure return errors or
remain retryable; they do not apply partial mutations.
Generations are bounded 8-bit counters, not permanent replay protection.
Drain old frames and establish a known session after reset/reconnect; equality
alone cannot identify a response delayed across a complete token wrap.

## External storage implementation

The initial peripheral provider runs on the PC and serves the FPGA through
the UNO USB/SPI bridge. MicroFS uses 64-byte blocks, a checksummed directory
and contiguous extents in a 256-block default image. File backend commits
complete snapshots by fsync plus atomic replacement, subject to host media
guarantees. It is not the earlier proposed FAT/SD backend; SD is not required
or silently claimed as implemented. Kernel scheduling remains on the FPGA.
No automatic repair/format of corrupt media. Failed storage leaves console
diagnostics available. I/O input timeout is implemented in the provider.

## Ownership

- Coordinator: this contract, package entry points, integration CLI and docs.
- Compiler agent: compiler sources/back-end, static image builder, C- fixtures.
- RTL agent: new home microOS core/transport/top-level/QSF tests, legacy memory fix.
- Simulator/kernel agent: Python execution model and scheduling tests.
- Arduino agent: firmware bridge, frame codec, serial host transport tests.
- Storage agent: block image/MicroFS and its tests.
- Independent reviewer: read-only review and regression evidence.

Contract revisions must name affected producers/consumers and corresponding tests.
