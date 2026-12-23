/* cadical <file.cnf> [option=value ...]: CaDiCaL (the library of the tool image) on one CNF. Prints UNSAT, SAT or UNKNOWN. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
typedef struct CCaDiCaL CCaDiCaL;
extern CCaDiCaL *ccadical_init(void);
extern void ccadical_add(CCaDiCaL *, int), ccadical_set_option(CCaDiCaL *, const char *, int);
extern int ccadical_solve(CCaDiCaL *);
extern const char *ccadical_signature(void);
int main(int n, char **a) {
    CCaDiCaL *s = ccadical_init();
    FILE *f = n > 1 ? fopen(a[1], "r") : 0;
    long vars = 0, clauses = 0, seen = 0;
    int c, lit;
    if (!f) return 1;
    for (int i = 2; i < n; i++) { char *e = strchr(a[i], '='); if (!e) return 1; *e = 0; ccadical_set_option(s, a[i], atoi(e + 1)); }
    while ((c = getc(f)) == 'c') while ((c = getc(f)) != '\n' && c != EOF);
    if (c != 'p' || fscanf(f, " cnf %ld %ld", &vars, &clauses) != 2) return 1;
    while (fscanf(f, "%d", &lit) == 1) { if (labs(lit) > vars) return 1; ccadical_add(s, lit); seen += lit == 0; }
    if (!feof(f) || seen != clauses) { printf("file not complete: %ld of %ld clauses\n", seen, clauses); return 1; }
    int r = ccadical_solve(s);
    printf("%s %ld variables %ld clauses %s\n", ccadical_signature(), vars, clauses, r == 20 ? "UNSAT" : r == 10 ? "SAT" : "UNKNOWN");
    return r;
}
