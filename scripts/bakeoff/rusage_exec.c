/* Minimal ~2 MiB POSIX wait4/CLOCK_MONOTONIC wrapper for honest child peak RSS.
 * Avoids Linux fork() inheriting Python's ~28 MiB hiwater_rss floor on small binaries.
 * Usage: rusage_exec <metrics_out_file> <cmd> [args...]
 */
#define _GNU_SOURCE
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

static long long now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (long long)ts.tv_sec * 1000000000LL + (long long)ts.tv_nsec;
}

int main(int argc, char **argv) {
    if (argc < 3) {
        fprintf(stderr, "usage: rusage_exec <metrics_file> <cmd> [args...]\n");
        return 2;
    }
    const char *metrics_path = argv[1];
    long long t0 = now_ns();
    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        return 3;
    }
    if (pid == 0) {
        execvp(argv[2], &argv[2]);
        _exit(127);
    }
    int status = 0;
    struct rusage ru;
    while (wait4(pid, &status, 0, &ru) < 0) {
        if (errno != EINTR) {
            perror("wait4");
            return 4;
        }
    }
    long long t1 = now_ns();
    FILE *f = fopen(metrics_path, "w");
    if (f) {
        fprintf(f, "%ld %.6f\n", ru.ru_maxrss, (double)(t1 - t0) / 1e6);
        fclose(f);
    }
    if (WIFEXITED(status)) return WEXITSTATUS(status);
    if (WIFSIGNALED(status)) return 128 + WTERMSIG(status);
    return 1;
}
