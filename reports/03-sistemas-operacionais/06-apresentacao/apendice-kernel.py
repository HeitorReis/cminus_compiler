"""Recortes didáticos; os nomes e operações vêm das fontes citadas."""
import json
from pathlib import Path

topics=[]
def panel(label,file,anchor,code):
    return dict(label=label,language='C-minus',module='microOS · FPGA',file=file,anchor=anchor,code=code.strip())
P='operating_system/preempt/process.cm'
K='operating_system/preempt/kernel.cm'
S='operating_system/preempt/shell.cm'
def add(id,title,summary,*panels):topics.append(dict(id=id,title=title,summary=summary,panels=panels))

add('architecture','SO em C-minus','O núcleo decide; o hardware executa os mecanismos e o UNO fornece os dispositivos.',
panel('Núcleo e contextos',K,'int kernelctx[35];','''int kernelctx[35];
int ctx0[35];          // shell
int ctx1[35];          // usuário em execução
int processctx[350];   // 10 × 35
int state[12];
int pending[12];
int metadata[64];      // sistema de arquivos'''),
panel('Laço do sistema',P,'void main(void)', '''while (1) {
    poll();           // respostas de E/S
    service_users();  // concluir syscalls
    load_step();      // avançar carregamento
    // percorrer prontos e restaurar contexto
}'''))
add('loader','Carregador','Dados e contexto ficam no slot; o código é instalado no cache compartilhado.',
panel('Preparar processo',P,'int start_image(int program)', '''pid = free_process();
status = request(11, program); // header
// validar header antes de preparar o slot
entries[pid] = rxdata[3] + 8192;
codewords[pid] = rxdata[2];
checksums[pid] = rxdata[5];
base = 1536 + (pid - 1) * 96;
// request(12, ...) traz dados em blocos de 32
// zerar pilha e contexto; iniciar SP/FP/PC
state[pid] = 1;'''),
panel('Instalar próximo bloco',P,'void load_step(void)', '''i = 0;
while (i < 32) {
    word = rxdata[64 + i];
    if (loadpos[0] - 32 + i < codewords[loading[0]])
        loadsum[0] = loadsum[0] + word;
    hw_install(loadpos[0] - 32 + i, word);
    i = i + 1;
}'''))
add('checksum','Checksum do executável','Soma das palavras válidas do código; não é o CRC8 dos quadros SPI.',
panel('Acumular e conferir',P,'void load_step(void)', '''if (loadpos[0] - 32 + i < codewords[loading[0]])
    loadsum[0] = loadsum[0] + word;
// ao completar a imagem:
if (loadsum[0] != checksums[loading[0]]) {
    exitcode[loading[0]] = 0 - 8;
    state[loading[0]] = 4;
    cached[0] = 0 - 1;
} else {
    cached[0] = image[loading[0]];
}'''))
add('pcb','Estado por processo','PCB implementado como vetores paralelos: o índice identifica o PID.',
panel('Estruturas',K,'int parent[11];','''int parent[11];
int image[11];
int entries[11];
int codewords[11];
int checksums[11];
int syscall[11];
int exitcode[11];
int state[12];
int processctx[350];'''),
panel('Retorno da CPU',P,'void user_return(int pid)', '''cause = hw_cause();
state[pid] = 1;             // pronto
if (cause == 2) {
    exitcode[pid] = 0 - 14; // falha
    state[pid] = 4;         // terminado
}
// syscall pode bloquear ou terminar
i = 0;
while (i < 35) {
    processctx[(pid - 1) * 35 + i] = ctx1[i];
    i = i + 1;
}'''))
add('scheduler','Round-robin','A escolha do PID é software; o RTL salva e restaura o estado da CPU.',
panel('Percorrer prontos',P,'void main(void)', '''pid = last[0];
scanned = 0;
while (scanned < 11) {
    pid = pid + 1;
    if (pid == 11) pid = 0;
    if (state[pid] == 1) {
        // shell: contexto ctx0
        // usuário: carregar imagem se necessário
        // ou restaurar processctx e executar
    }
    scanned = scanned + 1;
}'''),
panel('Retomar usuário',P,'hw_map(1536 + (pid - 1) * 96);', '''// ctx1 recebe as 35 palavras salvas
current[0] = pid;
last[0] = pid;
state[pid] = 2;
hw_map(1536 + (pid - 1) * 96);
hw_arm(ctx1, kernelctx);
hw_switch(kernelctx, ctx1);
user_return(pid);'''))
add('cooperative','Cooperativo','Baseline preservado: a tarefa devolve a CPU ao ceder, bloquear ou terminar.',
panel('Ceder a CPU · baseline', 'operating_system/target/kernel.cm','void suspend(void)', '''void suspend(void) {
    if (current[0] == 0) hw_switch(ctx0, kernelctx);
    else if (current[0] == 1) hw_switch(ctx1, kernelctx);
    else hw_switch(ctx2, kernelctx);
}
void yield(void) {
    state[current[0]] = 1;
    suspend();
}'''),
panel('Esperar E/S · baseline','operating_system/target/kernel.cm','int request(int op, int arg)', '''// após enviar o pedido ao dispositivo
while (pending[pid] != 0) {
    state[pid] = 3;
    suspend();
}
return result[pid];'''))
add('syscalls','Chamadas de sistema','TRAP entrega o pedido ao kernel; o retorno depende do serviço solicitado.',
panel('Despacho do usuário',P,'void user_return(int pid)', '''if (cause == 1) {
    if (ctx1[1] == 3) {
        exitcode[pid] = ctx1[2];
        state[pid] = 4;             // exit
    } else if (ctx1[1] == 4)
        ctx1[0] = fork_user(pid);   // fork
    else if (ctx1[1] == 5) ctx1[0] = 0; // yield
    else if (ctx1[1] == 1) {
        syscall[pid] = 1; state[pid] = 3; // input
    }
    // output usa queue_io e bloqueio
}'''))
add('fork','fork','Cópia dos dados e do contexto; pai recebe o PID, filho recebe zero.',
panel('Duplicar processo',P,'int fork_user(int source)', '''child = free_process();
// copiar 96 palavras do slot source para child
i = 0;
while (i < 35) {
    processctx[(child - 1) * 35 + i] = ctx1[i];
    i = i + 1;
}
processctx[(child - 1) * 35] = 0;
parent[child] = source;
image[child] = image[source];
state[child] = 1;
return child;'''))
add('io','E/S e tokens','PID + operação + token associam a resposta ao pedido; token não é o bit de sequência SPI.',
panel('Emitir pedido',P,'int queue_io(int pid, int op, int argument)', '''token[pid] = token[pid] + 1;
if (token[pid] == 256) token[pid] = 0;
pending[pid] = op;
result[pid] = 0 - 5;
send_word((0 - 1073741824)
    + op * 65536 + pid * 256 + token[pid]);
if (op > 1) send_word(argument);
// tratamento de erro omitido'''),
panel('Concluir resposta',K,'void complete(void)', '''if (rxmatch[0] != 0) {
    result[rxpid[0]] = rxstatus[0];
    pending[rxpid[0]] = 0;
    if (state[rxpid[0]] == 3)
        state[rxpid[0]] = 1;
}
rxphase[0] = 0;'''))
add('microfs','MicroFS','Quatro entradas: nome, tamanho e uso; o kernel organiza, o Arduino lê/grava blocos.',
panel('Encontrar arquivo',K,'int find(int name[])', '''slot = 0;
while (slot < 4) {
    if (metadata[slot * 10 + 9] == 1) {
        same = 1; i = 0;
        while (i < 8) {
            if (metadata[slot * 10 + i] != name[i])
                same = 0;
            i = i + 1;
        }
        if (same == 1) return slot;
    }
    slot = slot + 1;
}'''),
panel('Persistir metadados',K,'int commit(void)', '''i = 0;
while (i < 64) {
    blockdata[i] = metadata[i];
    i = i + 1;
}
status = request(4, 0); // gravar bloco zero
if (status != 0) mounted[0] = 0;
return status;'''))
add('fileio','Criar, ler e gravar','O slot define o bloco de dados; tamanho é mantido nos metadados do SO.',
panel('Criação: recorte',K,'int file_open(int name[], int mode)', '''// após validar nome, modo, volume e slot livre
i = 0;
while (i < 8) {
    metadata[slot * 10 + i] = name[i];
    i = i + 1;
}
metadata[slot * 10 + 8] = 0; // tamanho
metadata[slot * 10 + 9] = 1; // em uso
status = commit();'''),
panel('Gravação: recorte',K,'int file_io(int fd, int buffer[], int count, int write)', '''// após validar handle e copiar bytes para blockdata
status = request(4, fd + 1);
if (status == 0) {
    metadata[fd * 10 + 8] = count;
    status = commit();
} else mounted[0] = 0;
// leitura: request(3, fd + 1), depois copiar rxdata'''))
add('filechange','Renomear e remover','Nome vazio remove a entrada; operações recusam arquivos abertos.',
panel('Alterar metadados',K,'int file_change(int name[], int replacement[])', '''// após validar volume, nomes e arquivo não aberto
i = 0;
while (i < 8) {
    metadata[slot * 10 + i] = replacement[i];
    i = i + 1;
}
if (replacement[0] == 0) {
    metadata[slot * 10 + 8] = 0;
    metadata[slot * 10 + 9] = 0;
}
status = commit();'''))
add('shell','Interpretador da shell','O UNO entrega caracteres; o C-minus interpreta os comandos.',
panel('Nome do comando em base 27',S,'int sh_parse(void)', '''// letras minúsculas, até seis; validar argumentos
code = 0;
while (c > 32) {
    code = code * 27 + c - 96;
    sh_pos[0] = sh_pos[0] + 1;
    c = rxdata[sh_pos[0]];
}
// sh_arg extrai filename e newname
return code;'''),
panel('Despacho',S,'int sh_command(int code)', '''if (code == 13703) {
    if (sh_argc[0] != 1) return 0 - 22;
    return sh_run();       // run
} else if (code == 378004) {
    if (sh_argc[0] != 2) return 0 - 22;
    return sh_send();      // send
}
// outros comandos têm seus próprios ramos'''))
add('editor','Editor e cópia','nano é um editor de linhas; cp lê o arquivo e grava o destino.',
panel('Controles do editor',S,'int sh_edit(void)', '''if (length == 2) {
    if (rxdata[0] == 46) {      // ponto
        if (rxdata[1] == 113) return 0; // .q
        if (rxdata[1] == 119) { // .w
            status = sh_save(filename, size);
            if (status >= 0) return status;
        }
        if (rxdata[1] == 99) size = 0; // .c
    }
}
// linhas comuns são acrescentadas ao buffer'''),
panel('Salvar arquivo',S,'int sh_save(int name[], int size)', '''fd = file_open(name, 1);
if (fd < 0) return fd;
status = file_io(fd, filedata, size, 1);
file_close(fd);
return status;'''))
add('batch','Lotes interativo e automático','Originais 0–9; automáticos 10–19. Carga/acarga inicia primeiro.',
panel('Preparar lote',S,'int sh_run(void)', '''// program = 0 para all; 10 para auto
batch[0] = 1;
pid = program + 9;
status = start_image(pid); // carga primeiro
while (program < pid) {
    if (status >= 0) status = start_image(program);
    program = program + 1;
}
// liberar estados 5 como prontos, ou rollback
batch[0] = 0;
return status;'''))
add('send','Entrada para um PID','Aceita valor somente para usuário bloqueado em input; conversão decimal omitida.',
panel('Validar destino e acordar',S,'int sh_send(void)', '''pid = sh_decimal(filename);
if (pid < 1) return 0 - 22;
if (pid > 10) return 0 - 22;
if (syscall[pid] != 1) return 0 - 22;
if (state[pid] != 3) return 0 - 22;
// converter newname em inteiro n de 32 bits
processctx[(pid - 1) * 35] = n;
syscall[pid] = 0;
state[pid] = 1;
return 0;'''))
add('ps','Inspeção de processos','ps lê estados; um OUTPUT não comprova que exit já ocorreu.',
panel('Estado e resultado',S,'void sh_status(int pid)', '''sh_identity(pid);
if (state[pid] == 1) sh_message(88); // pronto
else if (state[pid] == 2) sh_message(91); // executando
else if (state[pid] == 3) sh_message(96); // E/S
else if (state[pid] == 4) {
    if (exitcode[pid] == 0) sh_message(102);
    else {
        sh_message(110);
        sh_number(exitcode[pid]);
    }
}
sh_put(10);'''))
(Path(__file__).parent/'apendice-kernel.json').write_text(json.dumps(topics,ensure_ascii=False,indent=2),encoding='utf-8')
