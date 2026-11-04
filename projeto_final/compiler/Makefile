.DEFAULT_GOAL := bin/c-c
# === Directories ===
TOOLS_DIR := ../tools
PROCESSOR_DIR := ../processor
SRC_DIR := src
PARSER_DIR := parser
BUILD_DIR := build
BIN_DIR := bin
DOCS_DIR := docs/input/cminus
GENERATED_DIR := docs/generated
FRONTEND_LOG_DIR := $(GENERATED_DIR)/diagnostics/frontend
CODEGEN_LOG_DIR := $(GENERATED_DIR)/diagnostics/codegen
MACHINE_RUNNER_DIR := $(GENERATED_DIR)/diagnostics/machine_runner
FINAL_MACHINE_CODE := $(GENERATED_DIR)/final/assembler/machine_code/generated_machine_code.txt
ASSEMBLY_LISTING := $(GENERATED_DIR)/diagnostics/assembler/assembly_to_machine.txt
ALL_OUTPUT_DIR := $(GENERATED_DIR)/batch/final_machine_code
ALL_LOG_DIR := $(GENERATED_DIR)/batch/diagnostics
SELECTED_TEN_OUTPUT_DIR := $(GENERATED_DIR)/batch/selected_10_machine_code
SELECTED_TEN_LOG_DIR := $(GENERATED_DIR)/batch/selected_10_diagnostics
SELECTED_TEN_ASSEMBLY_DIR := $(GENERATED_DIR)/batch/selected_10_assembly
SELECTED_TEN_FPGA_DIAGNOSTIC_DIR := $(GENERATED_DIR)/batch/selected_10_fpga_diagnostics
ROM_MIF_DIR := $(PROCESSOR_DIR)/Processor/modules
ROM_ACTIVE_MIF := $(ROM_MIF_DIR)/program.mif
ROM_PROGRAM ?= 1
RUN_ALL_COMPLETE := $(strip $(filter 1 true yes on,$(COMPLETE)) $(filter complete c --complete -c,$(MAKECMDGOALS)))
RUN_TRACE := $(strip $(filter 1 true yes on,$(TRACE)) $(filter trace --trace,$(MAKECMDGOALS)))
RUN_MACHINE_ARGS ?= --max-cycles 500 --default-input 0

# === Files ===
LEX_FILE := $(PARSER_DIR)/lexer.l
YACC_FILE := $(PARSER_DIR)/parser.y
# The front-end executable is named c-c to match the linker output.
EXEC := $(BIN_DIR)/c-c

# === Intermediate files ===
YACC_C := $(BUILD_DIR)/parser.tab.c
YACC_H := $(BUILD_DIR)/parser.tab.h
LEX_C := $(BUILD_DIR)/lex.yy.c
OBJECTS := $(BUILD_DIR)/main.o \
           $(BUILD_DIR)/parser.tab.o \
           $(BUILD_DIR)/lex.yy.o \
           $(BUILD_DIR)/analysis_state.o \
           $(BUILD_DIR)/semantic.o \
           $(BUILD_DIR)/symbol_table.o \
           $(BUILD_DIR)/syntax_tree.o \
           $(BUILD_DIR)/utils.o \
					 $(BUILD_DIR)/ir.o \

# === Compiler and Linker Settings ===
CC := gcc
CXX := g++   # using g++ for linking
CPPFLAGS := -D_POSIX_C_SOURCE=200809L -I$(BUILD_DIR) -I$(SRC_DIR)
CFLAGS := -Wall -Wextra
LDFLAGS := -lfl


$(BUILD_DIR) $(BIN_DIR):
	mkdir -p $@
# Generate parser using bison with flags -d -v -g
$(YACC_C) $(YACC_H) &: $(YACC_FILE) | $(BUILD_DIR)
	bison -d -v -g $(YACC_FILE)
	mv -f parser.tab.c $(BUILD_DIR)/
	mv -f parser.tab.h $(BUILD_DIR)/
	touch $(YACC_C) $(YACC_H)


# Generate lexer using flex
$(LEX_C): $(LEX_FILE) $(YACC_H) | $(BUILD_DIR)
	flex -o $(LEX_C) $(LEX_FILE)
	touch $(LEX_C)

# Compile .c files in the project root
$(BUILD_DIR)/%.o: %.c $(YACC_H) | $(BUILD_DIR)
	$(CC) $(CPPFLAGS) $(CFLAGS) -c $< -o $@

# Compile .c files in the src directory
$(BUILD_DIR)/%.o: $(SRC_DIR)/%.c $(YACC_H) | $(BUILD_DIR)
	$(CC) $(CPPFLAGS) $(CFLAGS) -c $< -o $@

# Compile parser C file (from bison) into an object file
$(BUILD_DIR)/parser.tab.o: $(YACC_C)
	$(CC) $(CPPFLAGS) $(CFLAGS) -c $(YACC_C) -o $@

# Compile lexer file into an object file (ensuring gcc -c lex.yy.c is run)
$(BUILD_DIR)/lex.yy.o: $(LEX_C)
	$(CC) $(CPPFLAGS) $(CFLAGS) -c $(LEX_C) -o $@

# Link all object files using g++ with the -lfl flag
$(EXEC): $(BUILD_DIR) $(BIN_DIR) $(YACC_C) $(LEX_C) $(OBJECTS) 
	$(CXX) $(OBJECTS) -o $(EXEC) $(LDFLAGS)

