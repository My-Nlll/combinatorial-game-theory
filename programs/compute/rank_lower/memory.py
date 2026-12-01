from __future__ import annotations

import ctypes
import os
from ctypes import wintypes


class IoCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in (
        "ReadOperationCount",
        "WriteOperationCount",
        "OtherOperationCount",
        "ReadTransferCount",
        "WriteTransferCount",
        "OtherTransferCount",
    )]


class BasicLimitInformation(ctypes.Structure):
    _fields_ = [
        ("PerProcessUserTimeLimit", ctypes.c_longlong),
        ("PerJobUserTimeLimit", ctypes.c_longlong),
        ("LimitFlags", wintypes.DWORD),
        ("MinimumWorkingSetSize", ctypes.c_size_t),
        ("MaximumWorkingSetSize", ctypes.c_size_t),
        ("ActiveProcessLimit", wintypes.DWORD),
        ("Affinity", ctypes.c_size_t),
        ("PriorityClass", wintypes.DWORD),
        ("SchedulingClass", wintypes.DWORD),
    ]


class ExtendedLimitInformation(ctypes.Structure):
    _fields_ = [
        ("BasicLimitInformation", BasicLimitInformation),
        ("IoInfo", IoCounters),
        ("ProcessMemoryLimit", ctypes.c_size_t),
        ("JobMemoryLimit", ctypes.c_size_t),
        ("PeakProcessMemoryUsed", ctypes.c_size_t),
        ("PeakJobMemoryUsed", ctypes.c_size_t),
    ]


def kernel32() -> ctypes.WinDLL:
    library = ctypes.WinDLL("kernel32", use_last_error=True)
    library.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    library.CreateJobObjectW.restype = wintypes.HANDLE
    library.SetInformationJobObject.argtypes = [
        wintypes.HANDLE,
        ctypes.c_int,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    library.SetInformationJobObject.restype = wintypes.BOOL
    library.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    library.AssignProcessToJobObject.restype = wintypes.BOOL
    library.GetCurrentProcess.restype = wintypes.HANDLE
    library.CloseHandle.argtypes = [wintypes.HANDLE]
    library.CloseHandle.restype = wintypes.BOOL
    return library


def create_job(limit_flags: int, process_bytes: int = 0, job_bytes: int = 0) -> int:
    library = kernel32()
    handle = library.CreateJobObjectW(None, None)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    information = ExtendedLimitInformation()
    information.BasicLimitInformation.LimitFlags = limit_flags
    information.ProcessMemoryLimit = int(process_bytes)
    information.JobMemoryLimit = int(job_bytes)
    if not library.SetInformationJobObject(
        handle, 9, ctypes.byref(information), ctypes.sizeof(information)
    ):
        error = ctypes.WinError(ctypes.get_last_error())
        library.CloseHandle(handle)
        raise error
    return int(handle)


class BatchMemoryJob:
    """Kernel-enforced committed-memory ceiling for this batch process tree."""

    def __init__(self, limit_bytes: int):
        self.enforced = False
        self.error: str | None = None
        self._handle: int | None = None
        if os.name != "nt":
            self.error = "Windows Job Objects are unavailable"
            return
        try:
            self._handle = create_job(0x00000200, job_bytes=limit_bytes)
            library = kernel32()
            if not library.AssignProcessToJobObject(
                wintypes.HANDLE(self._handle), library.GetCurrentProcess()
            ):
                raise ctypes.WinError(ctypes.get_last_error())
            self.enforced = True
        except OSError as error:
            self.error = str(error)
            self.close()

    def close(self) -> None:
        if self._handle is None:
            return
        kernel32().CloseHandle(wintypes.HANDLE(self._handle))
        self._handle = None

    def __enter__(self) -> BatchMemoryJob:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
