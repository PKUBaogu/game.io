"""把拼音候选框定位在正在编辑的 Tk 输入框旁，不改变系统输入法或中英文状态。"""
import ctypes as ct
from ctypes import wintypes as wt


class _CandidateForm(ct.Structure):
    _fields_ = [("index", wt.DWORD), ("style", wt.DWORD),
                ("point", wt.POINT), ("area", wt.RECT)]


_user = ct.WinDLL("user32")
_imm = ct.WinDLL("imm32")
_user.GetFocus.restype = wt.HWND
_user.GetAncestor.argtypes = (wt.HWND, wt.UINT)
_user.GetAncestor.restype = wt.HWND
_user.ScreenToClient.argtypes = (wt.HWND, ct.POINTER(wt.POINT))
_imm.ImmGetContext.argtypes = (wt.HWND,)
_imm.ImmGetContext.restype = wt.HANDLE
_imm.ImmAssociateContextEx.argtypes = (wt.HWND, wt.HANDLE, wt.DWORD)
_imm.ImmSetCandidateWindow.argtypes = (wt.HANDLE, ct.POINTER(_CandidateForm))
_imm.ImmReleaseContext.argtypes = (wt.HWND, wt.HANDLE)
GA_ROOT = 2
IACE_DEFAULT = 0x10
CFS_EXCLUDE = 0x80


def position_candidates(entry, x, y, height):
    # Tk 的键盘焦点可能由顶层窗口代理。只操作本编辑器的窗口。
    field = entry.winfo_id()
    hwnd = _user.GetFocus()
    if not hwnd or _user.GetAncestor(hwnd, GA_ROOT) != _user.GetAncestor(field, GA_ROOT):
        return
    pt = wt.POINT(entry.winfo_rootx() + x, entry.winfo_rooty() + y)
    if not _user.ScreenToClient(hwnd, ct.byref(pt)):
        return
    context = _imm.ImmGetContext(hwnd)
    if not context:
        _imm.ImmAssociateContextEx(hwnd, None, IACE_DEFAULT)
        context = _imm.ImmGetContext(hwnd)
    if context:
        try:
            area = wt.RECT(pt.x, pt.y, pt.x + 2, pt.y + height + 3)
            form = _CandidateForm(0, CFS_EXCLUDE, pt, area)
            _imm.ImmSetCandidateWindow(context, ct.byref(form))
        finally:
            _imm.ImmReleaseContext(hwnd, context)
