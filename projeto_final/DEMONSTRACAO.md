# Demonstração curta

1. Iniciar conforme README. `help`, `ls`, `cat demo`: conferir volume preservado. `progs` deve listar20imagens.
2. Em boot limpo executar `run auto`, aguardar16valores e `ps`: dez usuários encerrados com sucesso. PID1 carga=4992;2 soma=55;3 fat=120;4 fib=55;5 primo=1;6 maior=25;7 busca=4;8 bubble=1,2,3,7,8,9;9 mdc=6;10 matriz=100,30. Ordem das saídas pode variar. OUTPUT não prova exit: conferir ps.
3. Esperar slots livres. `run all` demonstra entrada bloqueante; conferir ps e fornecer somente quando PID pede entrada: `send 2 10`, `send 3 5`, `send 4 10`, `send 5 29`, `send 7 15`, `send 9 48`, esperar nova espera do PID9 e `send 9 18`. Conferir mesmos resultados e ps final.
4. Durante lote, `ls`/`cat demo` mostram shell/arquivos enquanto processos avançam. Não colar comandos; aguardar prompt. Operações de escrita/editor e confirmação destrutiva estão no guia COMMANDS; não executar format no volume preservado.
5. Apresentar as responsabilidades: a FPGA executa o SO C-minus; Arduino fornece E/S, EEPROM e catálogo; o PC serve de terminal. Os dez programas não chamam fork automaticamente.
