"""A still of a video (or the first page of a PDF) made by Windows itself, the same one the Explorer shows. Reads only; nothing to install.
Windows may keep it in ITS own thumbnail cache, never next to the file."""
from __future__ import annotations

import ctypes
import os
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

if os.name == "nt":
    from ctypes import wintypes as w

    class GUID(ctypes.Structure):
        _fields_ = [("a", w.DWORD), ("b", w.WORD), ("c", w.WORD), ("d", ctypes.c_ubyte * 8)]

    class BITMAP(ctypes.Structure):
        _fields_ = [("type", w.LONG), ("w", w.LONG), ("h", w.LONG), ("wb", w.LONG), ("planes", w.WORD), ("bpp", w.WORD), ("bits", ctypes.c_void_p)]

    class HEAD(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("w", w.LONG), ("h", w.LONG), ("planes", w.WORD), ("bpp", w.WORD), ("comp", w.DWORD), ("img", w.DWORD),
                    ("x", w.LONG), ("y", w.LONG), ("used", w.DWORD), ("imp", w.DWORD)]

    FACTORY = GUID(0xBCC18B79, 0xBA16, 0x442F, (ctypes.c_ubyte * 8)(0x80, 0xC4, 0x8A, 0x59, 0xC3, 0x0C, 0x46, 0x3B))
    shell, ole, gdi, user = ctypes.WinDLL("shell32"), ctypes.WinDLL("ole32"), ctypes.WinDLL("gdi32"), ctypes.WinDLL("user32")
    shell.SHCreateItemFromParsingName.argtypes = [w.LPCWSTR, ctypes.c_void_p, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)]
    gdi.GetObjectW.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p]
    gdi.GetDIBits.argtypes = [w.HDC, w.HBITMAP, w.UINT, w.UINT, ctypes.c_void_p, ctypes.c_void_p, w.UINT]
    gdi.DeleteObject.argtypes = [w.HANDLE]
    user.GetDC.argtypes, user.GetDC.restype, user.ReleaseDC.argtypes = [w.HWND], w.HDC, [w.HWND, w.HDC]
    THUMB_ONLY = 0x8

    def _still(path: str, side: int) -> Image.Image | None:
        item, bmp = ctypes.c_void_p(), w.HBITMAP()
        if shell.SHCreateItemFromParsingName(path, None, ctypes.byref(FACTORY), ctypes.byref(item)) != 0 or not item:
            return None
        table = ctypes.cast(ctypes.cast(item, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
        try:
            get = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, w.SIZE, ctypes.c_int, ctypes.POINTER(w.HBITMAP))(table[3])
            if get(item, w.SIZE(side, side), THUMB_ONLY, ctypes.byref(bmp)) != 0 or not bmp:
                return None
            b = BITMAP()
            gdi.GetObjectW(bmp, ctypes.sizeof(b), ctypes.byref(b))
            head = HEAD(ctypes.sizeof(HEAD), b.w, -abs(b.h), 1, 32, 0, 0, 0, 0, 0, 0)
            buf = ctypes.create_string_buffer(b.w * abs(b.h) * 4)
            dc = user.GetDC(None)
            ok = gdi.GetDIBits(dc, bmp, 0, abs(b.h), buf, ctypes.byref(head), 0)
            user.ReleaseDC(None, dc)
            return Image.frombuffer("RGB", (b.w, abs(b.h)), buf.raw, "raw", "BGRX", 0, 1).copy() if ok else None
        finally:
            if bmp:
                gdi.DeleteObject(bmp)
            ctypes.WINFUNCTYPE(w.ULONG, ctypes.c_void_p)(table[2])(item)

    shell.ILCreateFromPathW.argtypes, shell.ILCreateFromPathW.restype, shell.ILFree.argtypes = [w.LPCWSTR], ctypes.c_void_p, [ctypes.c_void_p]
    shell.ILFindLastID.argtypes, shell.ILFindLastID.restype = [ctypes.c_void_p], ctypes.c_void_p
    shell.SHOpenFolderAndSelectItems.argtypes = [ctypes.c_void_p, w.UINT, ctypes.c_void_p, w.DWORD]
    short = ctypes.WinDLL("kernel32").GetShortPathNameW
    short.argtypes = [w.LPCWSTR, w.LPWSTR, w.DWORD]

    def free(path: str) -> list[int]:
        """[bytes free, size of the disk] where this folder is."""
        a, b = ctypes.c_ulonglong(), ctypes.c_ulonglong()
        ok = ctypes.WinDLL("kernel32").GetDiskFreeSpaceExW(ctypes.c_wchar_p(path), ctypes.byref(a), ctypes.byref(b), None)
        return [a.value, b.value] if ok else [0, 0]

    class BIN(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("bytes", ctypes.c_longlong), ("items", ctypes.c_longlong)]

    def trash(path: str) -> list[int]:
        """[bytes, how many] in the Recycle Bin of this disk. Only asks."""
        b = BIN(ctypes.sizeof(BIN))
        root = os.path.splitdrive(os.path.abspath(path))[0] + "\\"
        return [b.bytes, b.items] if shell.SHQueryRecycleBinW(ctypes.c_wchar_p(root), ctypes.byref(b)) == 0 else [0, 0]

    def _brief(path: str) -> str:
        """More than 260 letters: the Explorer only understands the short name."""
        if len(path) < 250:
            return path
        b = ctypes.create_unicode_buffer(32768)
        return b.value.removeprefix("\\\\?\\") if short("\\\\?\\" + path, b, 32768) else path

    def _reveal(paths: list[str]) -> bool:
        folder = _brief(os.path.dirname(paths[0]))
        where, items = shell.ILCreateFromPathW(folder), []
        try:
            for p in paths:
                p = os.path.join(folder, os.path.basename(p))
                item = shell.ILCreateFromPathW(p if len(p) < 260 else _brief(p))
                if item:
                    items.append(item)
            if not where or not items:
                return False
            some = (ctypes.c_void_p * len(items))(*(shell.ILFindLastID(i) for i in items))
            return shell.SHOpenFolderAndSelectItems(where, len(items), some, 0) == 0
        finally:
            for i in (where, *items):
                shell.ILFree(i)

    def reveal(paths: list[str]) -> bool:
        """Opens the folder of these files (all in the same one) in the Explorer, with all of them selected. If it is already open, uses that window."""
        try:
            return _one.submit(_reveal, [os.path.abspath(p) for p in paths]).result(timeout=60)
        except Exception:                                                    # noqa: BLE001
            return False

    _one = ThreadPoolExecutor(1, initializer=lambda: ole.CoInitializeEx(None, 2))            # Explorer's thumbnailers want one fixed thread

    def still(path: str, side: int = 256) -> Image.Image | None:
        try:
            return _one.submit(_still, os.path.abspath(path), side).result(timeout=20)
        except Exception:                                                                    # noqa: BLE001 - no thumbnail is not a failure
            return None
else:
    def trash(path: str) -> list[int]:
        return [0, 0]

    def free(path: str) -> list[int]:
        s = os.statvfs(path)
        return [s.f_bavail * s.f_frsize, s.f_blocks * s.f_frsize]

    def reveal(paths: list[str]) -> bool:
        return False

    def still(path: str, side: int = 256) -> Image.Image | None:
        return None
