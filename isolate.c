#define _GNU_SOURCE
#include <stdio.h>
#if !defined(__linux__) || !defined(__x86_64__) || defined(__ILP32__)
#error Linux x86-64 only
#endif
#include <string.h>
#include <sys/mman.h>
#include <sys/resource.h>
#include <unistd.h>
#include <sys/syscall.h>

#include <seccomp.h>

// Linux x86-64。古い libc ヘッダーでも未対応カーネルなら ENOSYS で拒否。
#ifndef SYS_mseal
#define SYS_mseal 462
#endif
#define MiB (1024UL * 1024)
static void disable(void) { _exit(4); }

// 入力前の匿名予約のうち、将来もアクセス権を付与できない部分だけを除く。
// mseal は munmap、MAP_FIXED による置換、mprotect も禁止する。
// 先頭 8 MiB はエンジン用に残し、通常のマッピングと同様に上限に含める。
static void limit_memory(void) {
    FILE *maps = fopen("/proc/self/maps", "r");
    if (!maps) disable();
    char line[512];
    unsigned long start, end, total = 0, sealed = 0;
    char perms[5];
    unsigned long inode, previous = 0;
    while (fgets(line, sizeof line, maps)) {
        if (sscanf(line, "%lx-%lx %4s %*s %*s %lu", &start, &end, perms, &inode) != 4 ||
            start < previous || end <= start) disable();
        previous = end;
        total += end - start;
        if (!inode && !strcmp(perms, "---p") && end - start > 32 * MiB) {
            unsigned long size = end - start - 8 * MiB;
            if (syscall(SYS_mseal, start + 8 * MiB, size, 0)) disable();
            sealed += size;
        }
    }
    if (ferror(maps) || !sealed || fclose(maps)) disable();

    struct rlimit cap = {sealed + 256 * MiB, sealed + 256 * MiB};
    if (total > cap.rlim_cur || setrlimit(RLIMIT_AS, &cap)) disable();
}

// Node-API の初期化時点で全スレッドに適用。失敗時は JS へ戻らない。
void *napi_register_module_v1(void *env, void *exports) {
    (void)env;
    limit_memory();
    scmp_filter_ctx ctx = seccomp_init(SCMP_ACT_KILL_PROCESS);
    if (!ctx || seccomp_attr_set(ctx, SCMP_FLTATR_CTL_TSYNC, 1)) disable();
    // 継承した記述子は親とのパイプと /dev/null のみ。V8 の eventfd も使う。
    if (seccomp_rule_add(ctx, SCMP_ACT_ALLOW, SCMP_SYS(mmap), 1,
                         SCMP_A3(SCMP_CMP_MASKED_EQ, MAP_ANONYMOUS, MAP_ANONYMOUS)))
        disable();
    const char *allowed[] = {
        "read", "write", "brk", "munmap", "mprotect",
        "epoll_pwait", "madvise", "futex", "clock_gettime", "rt_sigreturn", "exit",
        "exit_group", "getpid", "gettid", "sched_yield", "rt_sigprocmask", NULL
    };
    for (int i = 0; allowed[i]; ++i) {
        int nr = seccomp_syscall_resolve_name(allowed[i]);
        if (nr < 0 || seccomp_rule_add(ctx, SCMP_ACT_ALLOW, nr, 0)) disable();
    }
    if (seccomp_load(ctx)) disable();
    return exports;
}
