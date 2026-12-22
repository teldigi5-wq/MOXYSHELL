"""Windows elevation through ShellExecuteExW and standard UAC policy."""
import ctypes
import subprocess
from ctypes import wintypes
from pathlib import Path


class _ShellExecuteInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD), ("fMask", wintypes.ULONG),
        ("hwnd", wintypes.HWND), ("lpVerb", wintypes.LPCWSTR),
        ("lpFile", wintypes.LPCWSTR), ("lpParameters", wintypes.LPCWSTR),
        ("lpDirectory", wintypes.LPCWSTR), ("nShow", ctypes.c_int),
        ("hInstApp", wintypes.HINSTANCE), ("lpIDList", ctypes.c_void_p),
        ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HKEY),
        ("dwHotKey", wintypes.DWORD), ("hIcon", wintypes.HANDLE),
        ("hProcess", wintypes.HANDLE),
    ]


def _dll(name):
    # LOAD_LIBRARY_SEARCH_SYSTEM32: never load from the project's directory.
    return ctypes.WinDLL(name, use_last_error=True, winmode=0x00000800)


def system_directory():
    kernel = _dll("kernel32.dll")
    get_directory = kernel.GetSystemDirectoryW
    get_directory.argtypes = (wintypes.LPWSTR, wintypes.UINT)
    get_directory.restype = wintypes.UINT
    buffer = ctypes.create_unicode_buffer(32768)
    size = get_directory(buffer, len(buffer))
    if not 0 < size < len(buffer):
        raise OSError("Could not resolve Windows system directory")
    return buffer.value


def is_administrator():
    check = _dll("shell32.dll").IsUserAnAdmin
    check.argtypes = ()
    check.restype = wintypes.BOOL
    return bool(check())


def run_as_administrator(argv):
    from moxyshell.services.native_root import ElevationCancelled

    # Defense in depth: only the fixed system shell and fixed startup options.
    directory = Path(system_directory())
    expected = directory / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    if not directory.is_absolute() or tuple(argv) != (str(expected), "-NoLogo", "-NoProfile"):
        raise OSError("Unsupported administrator shell request")

    shell = _dll("shell32.dll")
    kernel = _dll("kernel32.dll")
    ole = _dll("ole32.dll")
    initialize = ole.CoInitializeEx
    initialize.argtypes = (ctypes.c_void_p, wintypes.DWORD)
    initialize.restype = ctypes.c_long
    uninitialize = ole.CoUninitialize
    uninitialize.argtypes = ()
    uninitialize.restype = None
    execute = shell.ShellExecuteExW
    execute.argtypes = (ctypes.POINTER(_ShellExecuteInfo),)
    execute.restype = wintypes.BOOL
    wait = kernel.WaitForSingleObject
    wait.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    wait.restype = wintypes.DWORD
    get_exit = kernel.GetExitCodeProcess
    get_exit.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
    get_exit.restype = wintypes.BOOL
    close = kernel.CloseHandle
    close.argtypes = (wintypes.HANDLE,)
    close.restype = wintypes.BOOL

    info = _ShellExecuteInfo()
    info.cbSize = ctypes.sizeof(info)
    # NOCLOSEPROCESS, NOASYNC, FLAG_NO_UI; UAC itself remains OS-controlled.
    info.fMask = 0x00000040 | 0x00000100 | 0x00000400
    info.lpVerb = "runas"
    info.lpFile = str(expected)
    info.lpParameters = subprocess.list2cmdline(list(argv[1:]))
    # Avoid a user-writable project directory as the elevated startup cwd.
    info.lpDirectory = str(directory)
    info.nShow = 1  # SW_SHOWNORMAL: a separate, visible interactive shell.

    if initialize(None, 0x2 | 0x4) not in (0, 1):
        raise OSError("Could not initialize Windows elevation services")
    try:
        if not execute(ctypes.byref(info)):
            if ctypes.get_last_error() == 1223:  # ERROR_CANCELLED
                raise ElevationCancelled("Administrator elevation cancelled")
            raise OSError("Windows refused administrator elevation")
        if not info.hProcess:
            raise OSError("Windows did not return the elevated process handle")
        try:
            while True:
                try:
                    status = wait(info.hProcess, 200)
                except KeyboardInterrupt:
                    # Do not terminate a separate elevated interactive session.
                    continue
                if status == 0:  # WAIT_OBJECT_0
                    break
                if status != 258:  # WAIT_TIMEOUT
                    raise OSError("Could not wait for the administrator shell")
            code = wintypes.DWORD()
            if not get_exit(info.hProcess, ctypes.byref(code)):
                raise OSError("Could not read administrator shell exit status")
            return code.value
        finally:
            close(info.hProcess)
    finally:
        uninitialize()
