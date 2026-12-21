"""
win32_job.py — Windows Job Object Sandbox Wrapper for Jarvis AI OS

Ported from Axiom TaskFlow's Win32JobObject.cs using pure Python ctypes (0 extra deps).
Enforces:
  - JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE: kills entire child process tree when job closes
  - JOB_OBJECT_LIMIT_JOB_MEMORY: caps total RAM committed by the process tree
"""
import ctypes
from ctypes import wintypes
import os
import subprocess
from typing import Optional

_IS_WINDOWS = os.name == "nt"

if _IS_WINDOWS:
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
    _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
    _JOB_OBJECT_LIMIT_JOB_MEMORY = 0x00000200

    class _IO_COUNTERS(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_uint64),
            ("WriteOperationCount", ctypes.c_uint64),
            ("OtherOperationCount", ctypes.c_uint64),
            ("ReadTransferCount", ctypes.c_uint64),
            ("WriteTransferCount", ctypes.c_uint64),
            ("OtherTransferCount", ctypes.c_uint64),
        ]

    class _JOBOBJECT_BASIC_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", ctypes.c_int64),
            ("PerJobUserTimeLimit", ctypes.c_int64),
            ("LimitFlags", wintypes.DWORD),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", wintypes.DWORD),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", wintypes.DWORD),
            ("SchedulingClass", wintypes.DWORD),
        ]

    class _JOBOBJECT_EXTENDED_LIMIT_INFORMATION(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", _JOBOBJECT_BASIC_LIMIT_INFORMATION),
            ("IoInfo", _IO_COUNTERS),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]


class Win32JobObject:
    """Context-managed Windows Job Object enforcing kill-on-close & optional RAM cap."""

    def __init__(self, max_ram_mb: Optional[int] = None):
        self.max_ram_mb = max_ram_mb
        self._handle = None
        if _IS_WINDOWS:
            handle = _kernel32.CreateJobObjectW(None, None)
            if handle:
                self._handle = handle
                info = _JOBOBJECT_EXTENDED_LIMIT_INFORMATION()
                flags = _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
                if max_ram_mb and max_ram_mb > 0:
                    flags |= _JOB_OBJECT_LIMIT_JOB_MEMORY
                    info.JobMemoryLimit = int(max_ram_mb) * 1024 * 1024
                info.BasicLimitInformation.LimitFlags = flags
                _kernel32.SetInformationJobObject(
                    self._handle,
                    _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
                    ctypes.byref(info),
                    ctypes.sizeof(info),
                )

    @property
    def active(self) -> bool:
        return bool(self._handle)

    def assign_process(self, pid: int) -> bool:
        if not _IS_WINDOWS or not self._handle:
            return False
        PROCESS_SET_QUOTA = 0x0100
        PROCESS_TERMINATE = 0x0001
        hproc = _kernel32.OpenProcess(PROCESS_SET_QUOTA | PROCESS_TERMINATE, False, int(pid))
        if not hproc:
            return False
        try:
            return bool(_kernel32.AssignProcessToJobObject(self._handle, hproc))
        finally:
            _kernel32.CloseHandle(hproc)

    def close(self) -> None:
        if _IS_WINDOWS and self._handle:
            _kernel32.CloseHandle(self._handle)
            self._handle = None

    def __enter__(self) -> "Win32JobObject":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()


def run_in_job(
    cmd: list[str],
    timeout_sec: int = 90,
    max_ram_mb: Optional[int] = 512,
    cwd: Optional[str] = None,
) -> tuple[int, str, str, bool]:
    """Run a subprocess inside a kill-on-close, RAM-capped Windows Job Object."""
    with Win32JobObject(max_ram_mb=max_ram_mb) as job:
        proc = subprocess.Popen(
            cmd,
            cwd=cwd,
            shell=False,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        job.assign_process(proc.pid)
        try:
            stdout, stderr = proc.communicate(timeout=timeout_sec)
            return proc.returncode, stdout or "", stderr or "", False
        except subprocess.TimeoutExpired:
            proc.kill()
            stdout, stderr = proc.communicate()
            return -1, stdout or "", stderr or "", True
