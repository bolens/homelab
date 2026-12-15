"""Test-only filesystem metadata transitions."""


def change_ctime(path, temporary_mode):
    """Round-trip permissions until ctime actually differs, including on coarse tmpfs."""
    import time
    before = path.stat()
    mode = before.st_mode & 0o7777
    deadline = time.monotonic() + 1
    while True:
        path.chmod(temporary_mode)
        path.chmod(mode)
        current = path.stat()
        if current.st_mode != before.st_mode or current.st_ino != before.st_ino:
            raise AssertionError("fixture changed mode or inode")
        if current.st_ctime_ns != before.st_ctime_ns:
            return
        if time.monotonic() >= deadline:
            raise AssertionError("fixture ctime never advanced")
        time.sleep(0.005)
