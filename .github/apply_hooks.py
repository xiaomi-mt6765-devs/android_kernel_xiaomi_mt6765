import re, sys

def rd(p):
    with open(p) as f:
        return f.read()

def wr(p, s):
    with open(p, "w") as f:
        f.write(s)

def fail(msg):
    print("HOOK PATCH FAILED: " + msg)
    sys.exit(1)

def balance(s):
    return (len(re.findall(r'^[ \t]*#[ \t]*if', s, re.M))
            - len(re.findall(r'^[ \t]*#[ \t]*endif', s, re.M)))

OLD = re.compile(
    r'^[ \t]*#[ \t]*(?:ifdef[ \t]+CONFIG_KSU\b|if[ \t]+defined\(CONFIG_KSU\))[^\n]*\n'
    r'.*?^[ \t]*#[ \t]*endif[^\n]*\n', re.S | re.M)

FILES = ["drivers/input/input.c", "fs/read_write.c", "fs/exec.c", "fs/open.c",
         "fs/stat.c", "kernel/reboot.c", "kernel/sys.c"]

for p in FILES:
    try:
        s = rd(p)
    except FileNotFoundError:
        print("skip (missing): " + p)
        continue
    b0 = balance(s)
    s2, n = OLD.subn("", s)
    if balance(s2) != b0:
        fail("unbalanced #if/#endif after cleaning " + p + " - clean it by hand")
    wr(p, s2)
    print("cleaned %s: removed %d old block(s)" % (p, n))
    left = [l.strip() for l in s2.split("\n") if "ksu_" in l or "CONFIG_KSU" in l]
    if left:
        fail("old KSU lines still in " + p + ": " + " | ".join(left))

def add_decl(s, limit, decl):
    if decl is None or decl in s:
        return s
    ms = [m for m in re.finditer(r'^#include[^\n]*\n', s, re.M) if m.start() < limit]
    if not ms:
        fail("no #include found for declarations")
    pos = ms[-1].end()
    return s[:pos] + decl + s[pos:]

def patch(path, func, anchor, code, decl=None, after=False):
    s = rd(path)
    if s.count(func) != 1:
        fail("%s: function not found exactly once: %s" % (path, func))
    i = s.index(func)
    j = s.find(anchor, i)
    if j < 0:
        fail("%s: anchor not found after %s: %r" % (path, func, anchor))
    if after:
        j += len(anchor)
    s = s[:j] + code + s[j:]
    s = add_decl(s, i, decl)
    wr(path, s)
    print("patched %s" % path)

H = "#ifdef CONFIG_KSU\n"
E = "#endif\n"

patch("fs/exec.c",
      "static int do_execveat_common(int fd, struct filename *filename,",
      "\tif (IS_ERR(filename))\n\t\treturn PTR_ERR(filename);\n",
      H + "\tksu_handle_execveat(&fd, &filename, &argv, &envp, &flags);\n" + E + "\n",
      H + "extern int ksu_handle_execveat(int *fd, struct filename **filename_ptr,\n"
          "\t\t\t\tvoid *argv, void *envp, int *flags);\n"
          "extern int ksu_handle_post_execveat(int *fd, struct filename **filename_ptr,\n"
          "\t\t\t\tvoid *argv, void *envp, int *flags, int *retval);\n" + E)
patch("fs/exec.c",
      "static int do_execveat_common(int fd, struct filename *filename,",
      "out_ret:\n",
      H + "\tksu_handle_post_execveat(&fd, &filename, &argv, &envp, &flags, &retval);\n" + E,
      after=True)

patch("fs/open.c",
      "SYSCALL_DEFINE3(faccessat, int, dfd, const char __user *, filename, int, mode)",
      "\tif (mode & ~S_IRWXO)",
      H + "\tksu_handle_faccessat(&dfd, &filename, &mode, NULL);\n" + E + "\n",
      H + "extern int ksu_handle_faccessat(int *dfd, const char __user **filename_user,\n"
          "\t\t\t\tint *mode, int *flags);\n" + E)

patch("fs/stat.c",
      "SYSCALL_DEFINE4(newfstatat, int, dfd, const char __user *, filename,",
      "\terror = vfs_fstatat(dfd, filename, &stat, flag);",
      H + "\tksu_handle_stat(&dfd, &filename, &flag);\n" + E,
      H + "extern int ksu_handle_stat(int *dfd, const char __user **filename_user, int *flags);\n"
          "extern void ksu_handle_newfstat_ret(unsigned int *fd, struct stat __user **statbuf_ptr);\n" + E)
patch("fs/stat.c",
      "SYSCALL_DEFINE2(newfstat, unsigned int, fd, struct stat __user *, statbuf)",
      "\treturn error;",
      H + "\tksu_handle_newfstat_ret(&fd, &statbuf);\n" + E + "\n")

def insert_before(path, func, text):
    s = rd(path)
    if s.count(func) != 1:
        return False
    i = s.index(func)
    wr(path, s[:i] + text + s[i:])
    return True

# 32-bit / compat stat hooks (BakaSU's check wants fstat64 on this kernel)
FSTAT64 = "SYSCALL_DEFINE2(fstat64, unsigned long, fd, struct stat64 __user *, statbuf)"
if not insert_before("fs/stat.c", FSTAT64,
        H + "extern void ksu_handle_fstat64_ret(unsigned long *fd, struct stat64 __user **statbuf_ptr);\n" + E):
    fail("fs/stat.c: fstat64 function not found exactly once")
patch("fs/stat.c", FSTAT64, "\treturn error;",
      H + "\tksu_handle_fstat64_ret(&fd, &statbuf);\n" + E + "\n")

FSTATAT64 = "SYSCALL_DEFINE4(fstatat64, int, dfd, const char __user *, filename,"
s_ = rd("fs/stat.c")
if s_.count(FSTATAT64) == 1:
    patch("fs/stat.c", FSTATAT64,
          "\terror = vfs_fstatat(dfd, filename, &stat, flag);",
          H + "\tksu_handle_stat(&dfd, &filename, &flag);\n" + E)
else:
    print("note: fstatat64 not found, skipped (only needed for 32-bit su)")

patch("kernel/reboot.c",
      "SYSCALL_DEFINE4(reboot, int, magic1, int, magic2, unsigned int, cmd,",
      "\t/* We only trust the superuser with rebooting the system. */",
      H + "\tksu_handle_sys_reboot(magic1, magic2, cmd, &arg);\n" + E + "\n",
      H + "extern int ksu_handle_sys_reboot(int magic1, int magic2, unsigned int cmd, void __user **arg);\n" + E)

# --- Extra hooks required by ReSukiSU's inline_hook_check.mk (SUSFS mode) ---
# Under CONFIG_KSU_MANUAL_HOOK, these three were covered automatically by
# CONFIG_KSU_MANUAL_HOOK_AUTO_SETUID_HOOK / AUTO_INITRC_HOOK / AUTO_INPUT_HOOK
# (LSM-hook based, no source patch needed). SUSFS mode's check
# (drivers/kernelsu/tools/inline_hook_check.mk) has no such auto-hook escape
# hatch -- it unconditionally requires these as manual call-site hooks.
#
# IMPORTANT: ksu_sys_read_hook / ksu_handle_setresuid / ksu_input_hook etc.
# are only ever DEFINED on the driver side (drivers/kernelsu/, fetched by
# ReSukiSU's setup.sh at build time) when CONFIG_KSU_SUSFS is on. Building
# with plain CONFIG_KSU_MANUAL_HOOK (no SUSFS) but calling these symbols
# unconditionally fails at final link with "undefined reference" -- hit
# this for real on 2026-12-03 (fs/read_write.c:596 -> ksu_sys_read_hook).
# Fix: guard these three specifically with CONFIG_KSU_SUSFS (not the
# broader CONFIG_KSU), same pattern already used below for
# ksu_handle_vfs_fstat. The call sites are still inserted into the source
# either way -- they just compile out cleanly when CONFIG_KSU_SUSFS isn't
# defined, so this script doesn't need a separate on/off toggle.
HS = "#ifdef CONFIG_KSU_SUSFS\n"
ES = "#endif\n"

patch("kernel/sys.c",
      "SYSCALL_DEFINE3(setresuid, uid_t, ruid, uid_t, euid, uid_t, suid)",
      "\tkuid_t kruid, keuid, ksuid;\n",
      HS + "\t(void)ksu_handle_setresuid(ruid, euid, suid);\n" + ES,
      HS + "extern int ksu_handle_setresuid(uid_t ruid, uid_t euid, uid_t suid);\n" + ES)

patch("fs/read_write.c",
      "SYSCALL_DEFINE3(read, unsigned int, fd, char __user *, buf, size_t, count)",
      "\tstruct fd f = fdget_pos(fd);\n",
      HS + "\tif (unlikely(ksu_sys_read_hook))\n\t\tksu_handle_sys_read(fd, &buf, &count);\n" + ES,
      HS + "extern bool ksu_sys_read_hook __read_mostly;\n"
          "extern __attribute__((cold)) int ksu_handle_sys_read(unsigned int fd,\n"
          "\tchar __user **buf_ptr, size_t *count_ptr);\n" + ES)

patch("drivers/input/input.c",
      "void input_event(struct input_dev *dev,",
      "\tunsigned long flags;\n",
      HS + "\tif (unlikely(ksu_input_hook))\n"
          "\t\tksu_handle_input_handle_event(&type, &code, &value);\n" + ES,
      HS + "extern bool ksu_input_hook __read_mostly;\n"
          "extern __attribute__((cold)) int ksu_handle_input_handle_event(\n"
          "\tunsigned int *type, unsigned int *code, int *value);\n" + ES)

# ksu_handle_vfs_fstat (SUSFS's initrc-size-spoof hook; only compiled under
# CONFIG_KSU_SUSFS in ksud_integration.c, so this call site is also guarded
# by CONFIG_KSU_SUSFS specifically rather than the broader CONFIG_KSU, to
# avoid calling an undefined symbol when building with plain CONFIG_KSU and
# no SUSFS at all).
patch("fs/stat.c",
      "int vfs_fstat(unsigned int fd, struct kstat *stat)",
      "\t\terror = vfs_getattr(&f.file->f_path, stat);\n",
      "#ifdef CONFIG_KSU_SUSFS\n\t\tif (!error)\n\t\t\tksu_handle_vfs_fstat(fd, &stat->size);\n#endif\n",
      "#ifdef CONFIG_KSU_SUSFS\nextern void ksu_handle_vfs_fstat(int fd, loff_t *kstat_size_ptr);\n#endif\n")

print("ALL MANUAL HOOKS APPLIED")

        
