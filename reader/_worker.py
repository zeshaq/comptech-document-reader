"""One-use Linux decoder launcher. No document data is read before confinement."""
import ctypes
import errno
import os
import resource
import struct
import sys
import warnings

UNAVAILABLE = 69
INVALID = 65
TOOL = {"info": "/usr/bin/pdfinfo", "page": "/usr/bin/pdftoppm"}


def _limits():
    for kind, value in ((resource.RLIMIT_CORE, 0), (resource.RLIMIT_FSIZE, 0),
                        (resource.RLIMIT_CPU, 4), (resource.RLIMIT_NOFILE, 64),
                        (resource.RLIMIT_AS, 512 * 1024 * 1024)):
        soft, hard = resource.getrlimit(kind)
        limit = value if hard == resource.RLIM_INFINITY else min(value, hard)
        quota = min(limit, 3) if kind == resource.RLIMIT_CPU else limit
        resource.setrlimit(kind, (quota if soft == resource.RLIM_INFINITY else min(soft, quota), limit))


def _check(ret):
    if ret < 0:
        raise OSError
    return ret


def _files(seccomp, executable):
    """Landlock ABI 3. The initial file descriptor table holds only the pipes."""
    libc = ctypes.CDLL(None)
    libc.syscall.restype = ctypes.c_long
    create, add, restrict = (_check(seccomp.seccomp_syscall_resolve_name(name)) for name in
                             (b"landlock_create_ruleset", b"landlock_add_rule",
                              b"landlock_restrict_self"))
    _check(libc.prctl(38, 1, 0, 0, 0))  # PR_SET_NO_NEW_PRIVS
    # Handle all filesystem rights through TRUNCATE, granting only named reads.
    mask = ctypes.c_uint64((1 << 15) - 1)
    rules = _check(libc.syscall(create, ctypes.byref(mask), ctypes.sizeof(mask), 0))
    execute, read, list_dir = 1, 4, 8

    def allow(path, access):
        fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
        try:
            attr = struct.pack("=Qi", access, fd)
            _check(libc.syscall(add, rules, 1, attr, 0))  # PATH_BENEATH
        finally:
            os.close(fd)

    try:
        if executable:
            allow(executable, execute | read)
            allow("/etc/ld.so.cache", read)
            for path in ("/usr/lib", "/etc/fonts", "/usr/share/fontconfig",
                         "/usr/share/fonts", "/usr/share/poppler", "/var/cache/fontconfig"):
                if os.path.isdir(path):
                    allow(path, read | list_dir)
            # execve also opens the ELF interpreter.
            for path in ("/lib64/ld-linux-x86-64.so.2", "/lib/ld-linux-aarch64.so.1"):
                if os.path.isfile(path):
                    allow(path, execute | read)
        _check(libc.syscall(restrict, rules, 0))
    finally:
        os.close(rules)


def _sandbox(executable=None):
    """Deny unlisted syscalls, including sockets, process creation and file changes."""
    sec = ctypes.CDLL("libseccomp.so.2")
    sec.seccomp_init.restype = ctypes.c_void_p
    sec.seccomp_init.argtypes = (ctypes.c_uint32,)
    sec.seccomp_rule_add.argtypes = (ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint)
    sec.seccomp_load.argtypes = (ctypes.c_void_p,)
    sec.seccomp_release.argtypes = (ctypes.c_void_p,)
    _files(sec, executable)
    allowed = b"""
        read readv pread64 lseek write writev close fcntl ioctl
        brk mmap munmap mremap mprotect madvise
        futex set_tid_address set_robust_list rseq arch_prctl prlimit64
        rt_sigaction rt_sigprocmask rt_sigreturn sigaltstack
        clock_gettime gettimeofday time times getrusage getrandom
        getpid gettid getuid geteuid getgid getegid uname
        exit exit_group
    """.split()
    if executable:
        allowed += b"""execve openat getdents64 readlink readlinkat getcwd
                       faccessat faccessat2 access newfstatat statx stat lstat fstat""".split()
    # SCMP_ACT_ERRNO(EPERM), SCMP_ACT_ALLOW
    ctx = sec.seccomp_init(0x00050000 | errno.EPERM)
    if not ctx:
        raise OSError
    try:
        for name in allowed:
            nr = sec.seccomp_syscall_resolve_name(name)
            if nr >= 0:
                _check(sec.seccomp_rule_add(ctx, 0x7fff0000, nr, 0))
        _check(sec.seccomp_load(ctx))
    finally:
        sec.seccomp_release(ctx)


def main(mode, *args):
    _limits()
    if mode in TOOL:
        program = TOOL[mode]
        if mode == "info":
            flags = ["-box", "-f", "1", "-l", "33"]
        else:
            page, dpi = args
            flags = ["-gray", "-singlefile", "-cropbox", "-r", dpi, "-f", page, "-l", page]
        _sandbox(program)
        os.execv(program, [program, *flags, "-"])
    if mode != "image":
        return UNAVAILABLE
    # Isolated mode excludes the checkout and cwd. Only import our sibling
    # module and the installed libraries, before locking down filesystem reads.
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
    from reader._raster import render
    _sandbox()
    try:
        warnings.simplefilter("error")
        return render(*args)
    except MemoryError:
        return 70
    except Exception:
        return INVALID


if __name__ == "__main__":
    try:
        status = main(*sys.argv[1:])
    except Exception:
        status = UNAVAILABLE
    sys.exit(status)
