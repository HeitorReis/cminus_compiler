"""Execute the compiled preemptive OS; Python only supplies raw I/O and images."""
import copy
import tempfile
from pathlib import Path
import unittest

from operating_system.preempt.build import build_image
from operating_system.preempt.programs import build_catalog, compile_program
from operating_system.preempt.model import PreemptCPU, CatalogPeripheral
from operating_system.target.verify import advance, values
from tools.run_machine_code import SELECTED_TEN_PRESET_VECTORS, mask32
from tools.run_preempt_kernel import BATCH_ORDER


class StackCheckedCPU(PreemptCPU):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.input_traps=[]
        self.user_starts=[]
        self.terminations=[]

    def restore(self,base):
        super().restore(base)
        if self.user_mode and self.user_base not in self.user_starts:
            self.user_starts.append(self.user_base)

    def trap(self,cause,continuation):
        if cause==1 and self.registers[1]==1:
            self.input_traps.append(self.user_base)
        if cause==1 and self.registers[1]==3:
            self.terminations.append(self.user_base)
        super().trap(cause,continuation)

    def step(self):
        super().step()
        sp,fp=self.registers[29],self.registers[31]
        if self.user_mode:
            if not 128<=sp<=159:
                raise AssertionError(f'user stack outside32 words: SP{sp} PC{self.pc}')
        elif 2496<=fp<=2783 and not 2496<=sp<=2783:
            raise AssertionError(f'shell stack escaped: SP{sp} FP{fp}')
        elif 2784<=fp<=3071 and not 2784<=sp<=3071:
            raise AssertionError(f'kernel stack escaped: SP{sp} FP{fp}')


class KernelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='preempt-acceptance-')
        cls.manifest = build_image(Path(cls.temp.name)/'kernel')
        cls.catalog = build_catalog(Path(cls.temp.name)/'catalog')

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def boot(self, catalog=None, quantum=1000):
        self.peripheral=CatalogPeripheral(catalog or self.catalog)
        self.cpu=StackCheckedCPU(self.manifest,self.peripheral,quantum)
        self.wait_prompt()

    def state(self):
        return values(self.cpu,self.manifest,'state',11)

    def wait_prompt(self):
        advance(self.cpu,lambda: 0 in self.peripheral.waiting and self.state()[0]==3,
                budget=1500000)

    def line(self,line):
        before=len(self.peripheral.text)
        self.peripheral.feed_line(0,line)
        self.wait_prompt()
        return bytes(self.peripheral.text[before:]).decode('ascii')

    def until(self,predicate,budget=3000000):
        advance(self.cpu,predicate,budget)

    def test_ten_native_images_preempt_and_preserve_results(self):
        self.boot()
        text=self.line('run all')
        self.assertIn('concluido com sucesso',text)
        self.assertTrue(all(n in (1,3) for n in self.state()[1:]))
        # Carga starts first; soma (PID2) can block while maior (PID6) finishes.
        self.until(lambda:(6,25) in self.peripheral.outputs)
        self.assertEqual(self.state()[2],3)
        for pid,index in enumerate(BATCH_ORDER,1):
            _,inputs,_=SELECTED_TEN_PRESET_VECTORS[index]
            for datum in inputs:
                self.until(lambda:values(self.cpu,self.manifest,'syscall',11)[pid]==1)
                self.assertIn('concluido com sucesso',self.line(f'send {pid} {datum}'))
        self.until(lambda:self.state()[1:]==[4]*10,budget=5000000)
        expected={pid:list(SELECTED_TEN_PRESET_VECTORS[index][2])
                  for pid,index in enumerate(BATCH_ORDER,1)}
        got={pid:[value for owner,value in self.peripheral.outputs if owner==pid]
             for pid in range(1,11)}
        self.assertEqual(got,expected)
        self.assertEqual(values(self.cpu,self.manifest,'exitcode',11),[0]*11)
        self.assertTrue(any(cause==0 for _,_,_,cause in self.cpu.traps))
        self.assertGreaterEqual(len({base for _,base,_,_ in self.cpu.traps}),10)
        self.assertTrue(any((cmd[0]>>16)&255==10 for cmd in self.peripheral.commands))
        result=self.line('ps')
        self.assertIn('$> PID 10, pai 0: encerrado com sucesso',result)

    def test_shell_files_editor_cancel_copy_and_read_after_reboot(self):
        self.boot()
        self.assertIn('Editando: teste',self.line('nano teste'))
        self.line('ola');self.line('.w')
        self.assertIn('ola\n',self.line('cat teste'))
        self.line('cp teste copia')
        self.line('nano teste');self.line('.c');self.line('discard');self.line('.q')
        self.assertIn('ola\n',self.line('cat teste'))
        self.line('mv copia outra');self.line('rm outra')
        blocks=self.peripheral.blocks
        self.peripheral=CatalogPeripheral(self.catalog,blocks)
        self.cpu=StackCheckedCPU(self.manifest,self.peripheral)
        self.wait_prompt()
        self.assertIn('teste 4',self.line('ls'))
        self.assertIn('ola\n',self.line('cat teste'))
        self.assertIn('erro -2',self.line('cat outra'))

    def test_auto_batch_completes_without_user_input_and_keeps_interactive_available(self):
        self.boot()
        self.assertIn('concluido com sucesso',self.line('run auto'))
        self.until(lambda:self.state()[1:]==[4]*10,budget=6000000)
        got={pid:[value for owner,value in self.peripheral.outputs if owner==pid]
             for pid in range(1,11)}
        expected={pid:list(SELECTED_TEN_PRESET_VECTORS[index][2])
                  for pid,index in enumerate(BATCH_ORDER,1)}
        self.assertEqual(got,expected)
        self.assertEqual(self.cpu.input_traps,[])
        self.assertTrue(any(cause==0 for _,_,_,cause in self.cpu.traps))
        self.assertEqual(values(self.cpu,self.manifest,'image',11)[1:],[19,10,11,12,13,14,15,16,17,18])
        self.assertEqual(self.cpu.user_starts[0],1536)  # PID1 carga really executes first.
        self.assertNotEqual(self.cpu.terminations[0],1536)
        self.assertEqual(set(self.cpu.terminations),set(range(1536,2496,96)))
        self.assertEqual(values(self.cpu,self.manifest,'exitcode',11),[0]*11)
        # Same boot/catalog, select the original version; it must really block.
        self.line('run soma')
        self.until(lambda:self.cpu.input_traps and self.state()[1]==3)
        self.assertEqual(self.state()[1],3)
        self.line('send 1 10')
        self.until(lambda:self.state()[1]==4)
        self.assertEqual([v for pid,v in self.peripheral.outputs if pid==1],[4992,55])

    def test_select_individual_auto_and_reject_batch_when_slots_are_occupied(self):
        self.boot()
        self.line('run soma')
        self.until(lambda:values(self.cpu,self.manifest,'syscall',11)[1]==1)
        self.line('run asoma')
        self.until(lambda:self.state()[2]==4)
        self.assertIn((2,55),self.peripheral.outputs)
        self.assertEqual(values(self.cpu,self.manifest,'image',3)[1:],[0,10])
        self.assertIn('erro -11',self.line('run auto'))
        self.assertEqual(self.state()[1],3)
        self.assertEqual(self.state()[2:],[0]*9)
        self.line('send 1 10')
        self.until(lambda:self.state()[1]==4)
        self.assertIn((1,55),self.peripheral.outputs)
        self.assertIn('erro -2',self.line('run autox'))
        self.assertIn('erro -2',self.line('run allx'))

    def test_auto_preparation_failure_frees_every_new_slot(self):
        catalog=copy.deepcopy(self.catalog)
        catalog['programs'][15]['header'][0]=0
        self.boot(catalog)
        self.assertIn('erro -8',self.line('run auto'))
        self.assertEqual(self.state()[1:],[0]*10)
        self.assertEqual(self.cpu.traps,[])
        self.line('run soma')
        self.until(lambda:values(self.cpu,self.manifest,'syscall',11)[1]==1)
        self.line('send 1 10')
        self.until(lambda:self.state()[1]==4)
        self.assertIn((1,55),self.peripheral.outputs)

    def test_rtl_runner_oracle_rejects_terminated_but_failed_auto_program(self):
        from tools.run_preempt_kernel import verify_results
        catalog=copy.deepcopy(self.catalog)
        catalog['programs'][19]['words'][0]^=1
        self.boot(catalog)
        self.line('run auto')
        self.until(lambda:self.state()[1:]==[4]*10,budget=6000000)
        with self.assertRaisesRegex(AssertionError,'exit successfully'):
            verify_results(self.cpu,self.manifest,self.peripheral)

    def fixture(self,source):
        sourcefile=Path(self.temp.name)/'fixture.cm'
        sourcefile.write_text(source,encoding='ascii')
        item=compile_program(sourcefile,9)
        catalog=copy.deepcopy(self.catalog)
        catalog['programs'][9]=item
        return catalog

    def test_fork_returns_distinct_values_and_copies_virtual_stack_and_globals(self):
        catalog=self.fixture('''int shared[1];
void main(void) {
    int child; int local[2];
    shared[0]=7; local[0]=42;
    child=fork();
    if(child==0) { shared[0]=9; local[0]=99; output(shared[0]); output(local[0]); }
    else { output(child); output(shared[0]); output(local[0]); }
}''')
        self.boot(catalog,quantum=5)
        self.line('run carga')
        self.until(lambda:self.state()[1:3]==[4,4])
        got={pid:[value for owner,value in self.peripheral.outputs if owner==pid]
             for pid in (1,2)}
        self.assertEqual(got,{1:[2,7,42],2:[9,99]})
        self.assertEqual(values(self.cpu,self.manifest,'parent',3),[0,0,1])
        self.assertEqual(self.cpu.memory[1536],7)
        self.assertEqual(self.cpu.memory[1632],9)
        self.assertIn('$> PID 2, pai 1: encerrado com sucesso',self.line('ps'))

    def test_checksum_error_never_executes_corrupt_program(self):
        catalog=copy.deepcopy(self.catalog)
        catalog['programs'][0]['words'][0]^=1
        self.boot(catalog)
        self.line('run soma')
        self.until(lambda:self.state()[1]==4)
        self.assertEqual(values(self.cpu,self.manifest,'exitcode',2)[1],mask32(-8))
        self.assertFalse(self.cpu.traps)

    def test_catalog_negative_data_length_rejected_before_user_dispatch(self):
        catalog=copy.deepcopy(self.catalog)
        catalog['programs'][0]['header'][4]=mask32(-1)
        self.boot(catalog)
        self.assertIn('erro -8',self.line('run soma'))
        self.assertEqual(self.state()[1],0)
        self.assertFalse(self.cpu.traps)

    def test_filesystem_operations_while_user_code_advances(self):
        self.boot(quantum=250)
        self.line('run carga')
        self.line('nano teste');self.line('paralelo');self.line('.w')
        self.line('cp teste copia')
        self.assertIn('paralelo',self.line('cat copia'))
        self.until(lambda:self.state()[1]==4,budget=3000000)
        self.assertIn((1,4992),self.peripheral.outputs)

    def test_user_cannot_send_direct_device_or_overwrite_kernel(self):
        for source in ['void main(void) { hw_send(123); }',
                       'void main(void) { hw_write(0,123); }']:
            catalog=self.fixture(source)
            self.boot(catalog)
            self.line('run carga')
            self.until(lambda:self.state()[1]==4)
            self.assertEqual(values(self.cpu,self.manifest,'exitcode',2)[1],mask32(-14))
            self.assertFalse(self.peripheral.outputs)
            self.assertIn('PID 0: comando',self.line('pwd'))


if __name__=='__main__':
    unittest.main()
