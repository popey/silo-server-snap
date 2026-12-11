/* Parse the configured URI with libpq, keeping credentials out of pg_dump argv. */
#define _POSIX_C_SOURCE 200809L
#include <libpq-fe.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(int argc, char **argv)
{
    const char *uri = getenv("DATABASE_URL");
    const char *snap = getenv("SNAP");
    char *error = NULL;
    if (!uri || !*uri || !snap || snap[0] != '/') {
        fputs("Missing configured database URL or snap directory\n", stderr);
        return 1;
    }
    PQconninfoOption *options = PQconninfoParse(uri, &error);
    if (!options) {
        /* libpq's detailed error can contain the supplied URI and credentials. */
        PQfreemem(error);
        fputs("Invalid configured PostgreSQL connection URL\n", stderr);
        return 1;
    }
    for (PQconninfoOption *option = options; option->keyword; option++) {
        if (option->val && (!option->envvar || !*option->envvar)) {
            fprintf(stderr, "Backup does not support connection option: %s\n", option->keyword);
            PQconninfoFree(options);
            return 1;
        }
    }
    for (PQconninfoOption *option = options; option->keyword; option++) {
        if (!option->envvar)
            continue;
        /* Remove inherited bundled defaults before applying an external URI. */
        if (option->val) {
            if (setenv(option->envvar, option->val, 1) != 0) {
                fputs("Cannot configure backup environment\n", stderr);
                PQconninfoFree(options);
                return 1;
            }
        } else if (strcmp(option->envvar, "PGCONNECT_TIMEOUT") != 0) {
            unsetenv(option->envvar);
        }
    }
    PQconninfoFree(options);
    unsetenv("DATABASE_URL");
    const char *suffix = "/usr/lib/postgresql/18/bin/pg_dump";
    char *program = malloc(strlen(snap) + strlen(suffix) + 1);
    char **arguments = calloc((size_t)argc + 1, sizeof(char *));
    if (!program || !arguments) {
        free(program);
        free(arguments);
        fputs("Cannot allocate backup command\n", stderr);
        return 1;
    }
    strcpy(program, snap);
    strcat(program, suffix);
    arguments[0] = program;
    for (int i = 1; i < argc; i++)
        arguments[i] = argv[i];
    execv(program, arguments);
    fputs("Cannot execute packaged pg_dump\n", stderr);
    free(program);
    free(arguments);
    return 1;
}
