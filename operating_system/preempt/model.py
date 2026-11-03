"""Instruction and raw-device bench. All OS policy executes compiled C-minus."""
from collections import deque

from operating_system.target.model import BenchPeripheral, CPU
from tools.run_machine_code import decode_instruction, evaluate_condition, mask32, sign_extend, to_signed32


class CatalogPeripheral(BenchPeripheral):
    def __init__(self, catalog, blocks=None):
        super().__init__([bytes(64) for _ in range(7)] if blocks is None else blocks)
        self.catalog = catalog['programs']

    def send(self, word):
        word = mask32(word)
        if not self.packet:
            if word & 0xff000000 != 0xc0000000:
                return 1
            op = (word >> 16) & 255
            self.expected = {1:1,2:2,3:2,4:66,5:1,6:1,7:34,8:1,9:34,
                             10:2,11:2,12:2}.get(op,1)
        self.packet.append(word)
        if len(self.packet) == self.expected:
            packet, self.packet = self.packet, []
            self._execute(packet)
        return 1

    def _execute(self, packet):
        header = packet[0]
        op, pid = (header >> 16) & 255, (header >> 8) & 255
        self.commands.append(tuple(packet))
        if pid > 11:
            self._reply(header,-22)
        elif op >= 10:
            arg = packet[1]
            scale = 512 if op == 10 else 64
            index, offset = (arg,0) if op == 11 else divmod(arg,scale)
            if op > 12 or index >= len(self.catalog) or offset % 32:
                self._reply(header,-22)
                return
            item = self.catalog[index]
            data = item['header'] if op == 11 else item['words'] if op == 10 else item['data']
            data = list(data[offset:offset+32])
            self._reply(header,0,data + [0]*(32-len(data)))
        elif op in (1,6):
            self.waiting[pid] = header
            self._deliver_inputs()
        elif op == 2:
            self.outputs.append((pid,to_signed32(packet[1])))
            self._reply(header,0)
        elif op == 8:
            self._reply(header,0,[3])
        elif op in (7,9):
            count = packet[1]
            if count > 32 or any(n > 255 for n in packet[2:]):
                self._reply(header,-22)
            elif op == 9 and self.waiting:
                self._reply(header,-16)
            else:
                self.text.extend(packet[2:2+count])
                if op == 9:
                    self.waiting[pid] = header
                    self._deliver_inputs()
                else:
                    self._reply(header,0)
        elif op == 5:
            self.blocks = [bytearray(64) for _ in range(7)]
            self._reply(header,0)
        elif op in (3,4):
            block = packet[1]
            if self.blocks is None:
                self._reply(header,-5)
            elif block >= 7:
                self._reply(header,-22)
            elif op == 3:
                self._reply(header,0,self.blocks[block])
            elif any(n > 255 for n in packet[2:]):
                self._reply(header,-22)
            else:
                self.blocks[block][:] = bytes(packet[2:])
                self._reply(header,0)
        else:
            self._reply(header,-22)


class PreemptCPU(CPU):
    """Same ISA plus opt-in trap/cache mechanisms; no scheduler or PID selection."""
    def __init__(self, manifest, peripheral, quantum=1000):
        super().__init__(manifest,peripheral)
        self.rom = list(manifest['words']) + [0]*512
        self.quantum = quantum
        self.ticks = 0
        self.armed = None
        self.user_base = 1536
        self.user_mode = False
        self.cause = 0
        self.traps = []

    def restore(self, base):
        context = self.memory[base:base+35]
        self.registers = context[:32]
        self.pc,self.link = context[32:34]
        self.flags = [(context[34] >> n) & 1 for n in range(4)]
        self.user_mode = self.pc >= 8192
        self.ticks = 0

    def trap(self, cause, continuation):
        if self.armed is None:
            raise RuntimeError('user execution without a kernel return context')
        save, kernel = self.armed
        self.memory[save:save+35] = [*self.registers,continuation,self.link,
                                   sum(bit << n for n,bit in enumerate(self.flags))]
        self.cause = cause
        self.traps.append((self.steps,self.user_base,continuation,cause))
        self.restore(kernel)
        self.user_mode = False
        self.switches.append((self.steps,save,kernel,self.pc))
        self.steps += 1

    def step(self):
        if self.user_mode:
            if not 8192 <= self.pc < 8704:
                self.trap(2,self.pc)
                return
            if self.ticks >= self.quantum:
                self.trap(0,self.pc)
                return
        instruction = decode_instruction(self.rom[self.pc])
        if instruction.type_code == 2 and evaluate_condition(instruction.cond,self.flags):
            funct = instruction.funct
            if self.user_mode:
                if funct != 8:
                    self.trap(2,self.pc)
                else:
                    self.trap(1,self.pc+1)
                return
            a,b = self.registers[instruction.rh],self.registers[instruction.ro]
            if funct == 1:
                overlap = a != b and max(a,b) < min(a,b)+35
                if a+34 >= 3072 or b+34 >= 3072 or overlap:
                    self.registers[0] = mask32(-14)
                    self.pc += 1
                else:
                    self.memory[a:a+35] = [*self.registers,self.pc+1,self.link,
                                          sum(bit << n for n,bit in enumerate(self.flags))]
                    self.restore(b)
                    self.switches.append((self.steps,a,b,self.pc))
                self.steps += 1
                return
            if funct == 10:
                address = self.rom[self.pc] & 32767
                if address >= 3072:
                    raise RuntimeError('invalid kernel literal address')
                self.registers[instruction.rd] = self.memory[address]
                self.pc += 1
                self.steps += 1
                return
            if funct >= 5:
                status = 0
                if funct == 5:
                    overlap = a != b and max(a,b) < min(a,b)+35
                    if a+34 >= 3072 or b+34 >= 3072 or overlap:
                        status = -14
                    else:
                        self.armed = (a,b)
                elif funct == 6:
                    if not 1536 <= a <= 2400 or (a-1536)%96:
                        status = -22
                    else:
                        self.user_base = a
                elif funct == 7:
                    if a >= 512:
                        status = -22
                    else:
                        self.rom[8192+a] = b
                elif funct == 9:
                    self.registers[instruction.rd] = self.cause
                else:
                    status = -22
                if funct != 9:
                    self.registers[0] = mask32(status)
                self.pc += 1
                self.steps += 1
                return
        if self.user_mode and instruction.type_code == 1:
            if not evaluate_condition(instruction.cond,self.flags):
                self.pc += 1
                self.steps += 1
                self.ticks += 1
                return
            address = self.registers[instruction.ro]
            if not 64 <= address < 160:
                self.trap(2,self.pc)
                return
            address = self.user_base+address-64
            if instruction.load_bit:
                self.registers[instruction.rd] = self.memory[address]
            else:
                self.memory[address] = self.registers[instruction.rh]
            self.pc += 1
            self.steps += 1
            self.ticks += 1
            return
        if self.user_mode and instruction.type_code == 0 and instruction.funct == 3:
            divisor = (sign_extend(instruction.operand2,10) if instruction.is_immediate
                       else self.registers[instruction.ro])
            if divisor == 0 and evaluate_condition(instruction.cond,self.flags):
                self.trap(2,self.pc)
                return
        if self.user_mode and instruction.type_code == 0 and instruction.funct in (9,10):
            if evaluate_condition(instruction.cond,self.flags):
                self.trap(2,self.pc)
                return
        user = self.user_mode
        super().step()
        if user:
            self.ticks += 1
