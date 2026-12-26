/* Windows in-process binding. We never enable METIS_OPTION_ONDISK.
   Avoid linking Unix shell/file helpers or querying /proc in the host. */
#include <GKlib.h>

int gk_rmpath(char *path) { (void)path; return -1; }
int gk_fexists(char *path) { (void)path; return 0; }
FILE *gk_fopen(char *path, char *mode, const char *msg) {
    (void)path; (void)mode; (void)msg;
    gk_errexit(SIGERR, "File access not supported by in-memory FlowCut");
    return NULL;
}
void gk_fclose(FILE *fp) { if (fp) fclose(fp); }
