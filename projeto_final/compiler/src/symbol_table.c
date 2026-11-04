#include "symbol_table.h"
#include "utils.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TYPE_INT 1
#define TYPE_VOID 2
#define TYPE_ARRAY 3

static int softwareOsEnabled(void) {
    const char *profile = getenv("CMINUS_SOFTWARE_OS");
    return profile && strcmp(profile, "1") == 0;
}

static void appendLine(LineNode **head, int line) {
    LineNode *node = malloc(sizeof(*node));
    if (!node) {
        perror("malloc");
        exit(EXIT_FAILURE);
    }

    node->line = line;
    node->next = NULL;

    if (!*head) {
        *head = node;
        return;
    }

    LineNode *tail = *head;
    while (tail->next) {
        tail = tail->next;
    }
    tail->next = node;
}

static Symbol *findSymbol(
    SymbolTable *table, 
    const char *name, 
    const char *scope
) {
    for (Symbol *s = table->head; s; s = s->next) {
        if (strcmp(s->name, name) == 0 && strcmp(s->scope, scope) == 0)
            return s;
    }
    return NULL;
}

Symbol *getSymbol(
    SymbolTable *table, 
    const char *name, 
    const char *scope
) {
    if (!table || !name || !scope) {
        return NULL;
    }
    return findSymbol(table, name, scope);
}

Symbol *resolveSymbol(
    SymbolTable *table,
    const char *name,
    const char *scope
) {
    if (!table || !name) {
        return NULL;
    }

    if (scope && isScopeActive(scope)) {
        for (int index = getScopeDepth() - 1; index >= 0; --index) {
            const char *active_scope = getScopeNameAt(index);
            Symbol *symbol = findSymbol(table, name, active_scope);
            if (symbol) {
                return symbol;
            }
        }
    }

    if (scope) {
        Symbol *symbol = findSymbol(table, name, scope);
        if (symbol) {
            return symbol;
        }
    }

    return findSymbol(table, name, "global");
}

void initSymbolTable(SymbolTable *table) {
    table->head = NULL;
    const char *profile = getenv("CMINUS_MICROOS");
    if (softwareOsEnabled()) {
        struct {
            const char *name;
            int result, count, args[2];
        } builtins[] = {
            {"hw_switch", TYPE_VOID, 2, {TYPE_ARRAY, TYPE_ARRAY}},
            {"hw_poll", TYPE_INT, 0, {0}},
            {"hw_available", TYPE_INT, 0, {0}},
            {"hw_send", TYPE_INT, 1, {TYPE_INT}},
            {"hw_entry", TYPE_INT, 1, {TYPE_INT}},
            {"hw_arm", TYPE_VOID, 2, {TYPE_ARRAY, TYPE_ARRAY}},
            {"hw_map", TYPE_VOID, 1, {TYPE_INT}},
            {"hw_install", TYPE_VOID, 2, {TYPE_INT, TYPE_INT}},
            {"hw_trap", TYPE_INT, 2, {TYPE_INT, TYPE_INT}},
            {"hw_cause", TYPE_INT, 0, {0}},
            {"hw_read", TYPE_INT, 1, {TYPE_INT}},
            {"hw_write", TYPE_VOID, 2, {TYPE_INT, TYPE_INT}},
        };
        for (size_t i = 0; i < sizeof(builtins) / sizeof(builtins[0]); ++i) {
            declareSymbol(table, builtins[i].name, "global", SYMBOL_FUNC,
                          0, builtins[i].result, 0);
            setFunctionParams(table, builtins[i].name, "global",
                              builtins[i].count, builtins[i].args);
        }
    } else if (profile && strcmp(profile, "1") == 0) {
        struct {
            const char *name;
            int result, count, args[3];
        } builtins[] = {
            {"yield", TYPE_VOID, 0, {0}},
            {"exit", TYPE_VOID, 1, {TYPE_INT}},
            {"getpid", TYPE_INT, 0, {0}},
            {"os_open", TYPE_INT, 2, {TYPE_ARRAY, TYPE_INT}},
            {"os_read", TYPE_INT, 3, {TYPE_INT, TYPE_ARRAY, TYPE_INT}},
            {"os_write", TYPE_INT, 3, {TYPE_INT, TYPE_ARRAY, TYPE_INT}},
            {"os_close", TYPE_INT, 1, {TYPE_INT}},
            {"os_remove", TYPE_INT, 1, {TYPE_ARRAY}},
            {"os_rename", TYPE_INT, 2, {TYPE_ARRAY, TYPE_ARRAY}},
        };
        for (size_t i = 0; i < sizeof(builtins) / sizeof(builtins[0]); ++i) {
            declareSymbol(table, builtins[i].name, "global", SYMBOL_FUNC,
                          0, builtins[i].result, 0);
            setFunctionParams(table, builtins[i].name, "global",
                              builtins[i].count, builtins[i].args);
        }
    }
}

void freeSymbolTable(SymbolTable *table) {
    if (!table) {
        return;
    }

    Symbol *symbol = table->head;
    while (symbol) {
        Symbol *next_symbol = symbol->next;
        LineNode *line = symbol->declLines;
        while (line) {
            LineNode *next_line = line->next;
            free(line);
            line = next_line;
        }
        line = symbol->useLines;
        while (line) {
            LineNode *next_line = line->next;
            free(line);
            line = next_line;
        }
        free(symbol->name);
        free(symbol->scope);
        free(symbol->paramTypes);
        free(symbol);
        symbol = next_symbol;
    }
    table->head = NULL;
}

/* record a declaration (and allow multiple declLines) */
void declareSymbol(
    SymbolTable *table,
    const char  *name,
    const char  *scope,
    SymbolKind   kind,
    int          declLine,
    int          dataType,
    int          array_size
) {
    /* main.c registers legacy I/O at line zero before parsing user code. */
    if (softwareOsEnabled() && declLine == 0 &&
        (strcmp(name, "input") == 0 || strcmp(name, "output") == 0)) {
        return;
    }
    Symbol *sym = getSymbol(table, name, scope);
    if (sym) {
        appendLine(&sym->declLines, declLine);
    } else {
        /* brand-new symbol */
        sym = malloc(sizeof(*sym));
        if (!sym) {
            perror("malloc");
            exit(EXIT_FAILURE);
        }
        sym->name     = strdup(name);
        sym->scope    = strdup(scope);
        sym->kind     = kind;
        
        sym->array_size = array_size;
        
        if (kind == SYMBOL_FUNC) {
            sym->dataType = dataType; // Para funções, dataType é o tipo de retorno
            sym->baseType = 0;        // Não se aplica
        } else { // kind == SYMBOL_VAR
            if (array_size != 0) { // Lida com vetores declarados (>0) e parâmetros de vetor (-1)
                sym->dataType = TYPE_ARRAY; // O tipo principal é VETOR
                sym->baseType = dataType;   // O tipo base é INT
            } else {
                sym->dataType = dataType;   // O tipo principal é INT
                sym->baseType = 0;          // Não se aplica
            }
        }

        sym->declLines = NULL;
        sym->useLines  = NULL;
        sym->paramCount = 0;  /* no params yet */
        sym->paramTypes = NULL; /* no param types yet */
        appendLine(&sym->declLines, declLine);
        /* insert into table head */
        sym->next      = table->head;
        table->head    = sym;
    }
}

void registerSymbolUse(Symbol *symbol, int useLine) {
    if (!symbol) {
        return;
    }

    appendLine(&symbol->useLines, useLine);
}

void setFunctionParams(
    SymbolTable *table,
    const char *name,
    const char *scope,
    int paramCount,
    int *paramTypes
) {
    Symbol *sym = getSymbol(table, name, scope);
    if (!sym || sym->kind != SYMBOL_FUNC) {
        return;
    }

    free(sym->paramTypes);
    sym->paramTypes = NULL;
    sym->paramCount = paramCount;
    sym->array_size = 0;
    if (paramCount <= 0) {
        sym->paramTypes = NULL;
    } else {
        sym->paramTypes = malloc(paramCount * sizeof(int));
        if (!sym->paramTypes) {
            perror("malloc");
            exit(EXIT_FAILURE);
        }
        memcpy(sym->paramTypes, paramTypes, paramCount * sizeof(int));
    }
}

int getParamCount(
    SymbolTable *table,
    const char *name,
    const char *scope
) {
    Symbol *sym = getSymbol(table, name, scope);
    return sym ? sym->paramCount : -1;
}

int getParamType(
    SymbolTable *table,
    const char *name,
    const char *scope,
    int index
) {
    Symbol *sym = getSymbol(table, name, scope);
    if (!sym || index < 0 || index >= sym->paramCount) {
        return -1; // invalid request
    }
    return sym->paramTypes[index];
}

void printSymbolTableToStream(FILE *out, const SymbolTable *table) {
    const char *kindStr;
    if (!out) {
        return;
    }

    fputs("======= SYMBOL TABLE =======\n", out);
    fprintf(
        out,
        "%-15s %-10s %-6s %-20s %-20s %-6s\n",
        "Name", "Scope", "Kind", "Decl Lines", "Use Lines", "Type"
    );
    fputs("--------------------------------------------------------------------------\n", out);

    for (Symbol *s = table->head; s; s = s->next) {
        kindStr = (s->kind == SYMBOL_VAR ? "VAR" : "FUNC");

        /* Print basic info */
        fprintf(out, "%-15s %-10s %-6s ", s->name, s->scope, kindStr);

        /* Print all declaration lines as comma-separated */
        for (LineNode *ln = s->declLines; ln; ln = ln->next) {
            fprintf(out, "%d", ln->line);
            if (ln->next) fprintf(out, ",");
        }

        fprintf(out, "\t");

        /* Print all use lines as comma-separated */
        for (LineNode *ln = s->useLines; ln; ln = ln->next) {
            fprintf(out, "%d", ln->line);
            if (ln->next) fprintf(out, ",");
        }
        
        fprintf(out, "\t");

        if (s->dataType == TYPE_ARRAY) {
            const char* baseTypeStr = (s->baseType == TYPE_INT) ? "INT" : "?";
            // Imprime no formato "ARRAY(10, INT)"
            fprintf(out, "ARRAY(%d, %s)\n", s->array_size, baseTypeStr);
        } else {
            // Comportamento antigo para INT e VOID
            const char *typeStr = (s->dataType == TYPE_INT ? "INT" : "VOID");
            fprintf(out, "%s\n", typeStr);
        }
    }

    fputs("======= END OF TABLE =======\n", out);
}

void printSymbolTable(const SymbolTable *table) {
    printSymbolTableToStream(stdout, table);
}
