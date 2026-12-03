"""Windows support for gracefully closing processes with top-level windows."""

import ctypes
from ctypes import wintypes


class WindowsProcessStopError(RuntimeError):
    """Raised when a Windows process cannot receive a graceful close request."""


def request_windows_graceful_stop(pid: int) -> None:
    try:
        load_library = getattr(ctypes, "WinDLL")
        callback_factory = getattr(ctypes, "WINFUNCTYPE")
    except AttributeError as error:
        raise WindowsProcessStopError(
            "Windows graceful process controls are unavailable on this platform"
        ) from error

    try:
        user32 = load_library("user32", use_last_error=True)
    except OSError as error:
        raise WindowsProcessStopError(
            "Unable to access the Windows window manager"
        ) from error

    callback_type = callback_factory(
        wintypes.BOOL,
        wintypes.HWND,
        wintypes.LPARAM,
    )
    enum_windows = user32.EnumWindows
    enum_windows.argtypes = (callback_type, wintypes.LPARAM)
    enum_windows.restype = wintypes.BOOL
    get_window_thread_process_id = user32.GetWindowThreadProcessId
    get_window_thread_process_id.argtypes = (
        wintypes.HWND,
        ctypes.POINTER(wintypes.DWORD),
    )
    get_window_thread_process_id.restype = wintypes.DWORD
    post_message = user32.PostMessageW
    post_message.argtypes = (
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
    )
    post_message.restype = wintypes.BOOL

    matching_windows: list[int] = []

    @callback_type
    def close_matching_window(window: int, _: int) -> bool:
        window_pid = wintypes.DWORD()
        get_window_thread_process_id(window, ctypes.byref(window_pid))
        if window_pid.value == pid and post_message(window, 0x0010, 0, 0):
            matching_windows.append(window)
        return True

    if not enum_windows(close_matching_window, 0):
        error_code = ctypes.get_last_error()
        raise WindowsProcessStopError(
            f"Unable to enumerate process windows (Windows error {error_code})"
        )
    if not matching_windows:
        raise WindowsProcessStopError(
            "This process has no closeable window; a graceful stop is unavailable"
        )
