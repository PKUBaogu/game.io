"""所有页面共享固定逻辑画布，窗口尺寸与物理坐标互相独立。"""
import sys
import pygame
from Functions import Config as f, MenuAudio

# 在初始化显示之前声明高 DPI 支持，只影响游戏进程。
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes
    _user = ctypes.WinDLL("user32", use_last_error=True)
    try:
        _user.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # Per Monitor V2
    except AttributeError:
        _user.SetProcessDPIAware()

    class _MonitorInfo(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("monitor", wintypes.RECT),
                    ("work", wintypes.RECT), ("flags", wintypes.DWORD)]

    _user.MonitorFromWindow.argtypes = (wintypes.HWND, wintypes.DWORD)
    _user.MonitorFromWindow.restype = wintypes.HANDLE
    _user.GetMonitorInfoW.argtypes = (wintypes.HANDLE, ctypes.POINTER(_MonitorInfo))
    _user.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, wintypes.UINT)


def _desktop():
    """取游戏所在显示器的物理边界，首次打开使用主屏。"""
    if pygame.display.get_driver() == "windows" and sys.platform == "win32":
        hwnd = pygame.display.get_wm_info().get("window") if pygame.display.get_surface() else None
        monitor = _user.MonitorFromWindow(hwnd, 2 if hwnd else 1)
        info = _MonitorInfo()
        info.cbSize = ctypes.sizeof(info)
        if monitor and _user.GetMonitorInfoW(monitor, ctypes.byref(info)):
            r = info.monitor
            return pygame.Rect(r.left, r.top, r.right-r.left, r.bottom-r.top)
    return pygame.Rect((0, 0), pygame.display.get_desktop_sizes()[0])


def _place_window(bounds, full):
    if sys.platform != "win32" or pygame.display.get_driver() != "windows":
        return
    hwnd = pygame.display.get_wm_info().get("window")
    if not hwnd:
        return
    x, y, w, h = bounds
    flags = 0x0004 | 0x0010  # 不改变窗口层级和焦点
    if not full:
        width, height = pygame.display.get_window_size()
        x += max(0, (w-width)//2)
        y += max(0, (h-height)//2)
        flags |= 0x0001  # 带标题栏的窗口只调整位置
    _user.SetWindowPos(wintypes.HWND(hwnd), None, x, y, w, h, flags)

fullscreen = f.DEFAULTS.fullscreen
resizable = f.DEFAULTS.resizable
_window = _canvas = _scaled = _viewport = None
_window_size = None
_output_size = None


def fit(logical, output):
    width, height = logical
    sw, sh = output
    scale = min(sw / width, sh / height)
    size = max(1, round(width * scale)), max(1, round(height * scale))
    return pygame.Rect((sw - size[0]) // 2, (sh - size[1]) // 2, *size)


def _sync_size():
    """Pygame 2 会自动调整显示表面。拖动时只更新视口，不重建窗口。"""
    global _output_size, _viewport, _scaled, _window_size
    size = _window.get_size()
    if size == _output_size or min(size) <= 0:
        return
    _output_size = size
    if not fullscreen:
        _window_size = size
    logical = _canvas.get_size()
    _viewport = fit(logical, size)
    _scaled = None
    if _viewport.size != logical:
        _scaled = pygame.Surface(_viewport.size, 0, _canvas)
    _window.fill('black')


def _configure(full):
    global _window, fullscreen, _output_size
    bounds = _desktop()
    cocoa = sys.platform == "darwin" and pygame.display.get_driver() == "cocoa"
    if full and cocoa:
        # Keep the current desktop resolution. SDL handles the menu bar, Dock and Spaces.
        try:
            _window = pygame.display.set_mode(bounds.size, pygame.FULLSCREEN)
        except pygame.error:
            full = False
        else:
            fullscreen = True
            _output_size = None
            _sync_size()
            return
    if full:
        try:
            # 使用普通无边框窗口，绝不请求独占显示模式或分辨率切换。
            _window = pygame.display.set_mode(bounds.size, pygame.NOFRAME)
        except pygame.error:
            full = False
    if not full:
        flags = pygame.RESIZABLE if resizable else 0
        target = _window_size or _canvas.get_size()
        if cocoa:
            area = max(1, bounds.width - 40), max(1, bounds.height - 100)
            if target[0] > area[0] or target[1] > area[1]:
                target = fit(target, area).size
        _window = pygame.display.set_mode(target, flags)
        if _window.get_size() != target:
            _window = pygame.display.set_mode(target, flags)
    # 有的 SDL 驱动复用窗口时会忽略边框变更。仅在属性不匹配时重建。
    expected = pygame.NOFRAME if full else flags
    if (_window.get_flags() & (pygame.NOFRAME | pygame.RESIZABLE)) != expected:
        caption = pygame.display.get_caption()
        pygame.display.quit()
        pygame.display.init()
        _window = pygame.display.set_mode(bounds.size if full else target, expected)
        if caption:
            pygame.display.set_caption(*caption)
    _place_window(bounds, full)
    fullscreen = full
    _output_size = None
    _sync_size()


def open_page(size):
    global _canvas
    if _canvas is None or _canvas.get_size() != size or pygame.display.get_surface() is None:
        _canvas = pygame.Surface(size, depth=32)
        _configure(fullscreen)
    _canvas.fill('black')
    return _canvas


def toggle():
    _sync_size()
    _configure(not fullscreen)


def toggle_resize():
    global resizable
    resizable = not resizable
    if not fullscreen:
        _sync_size()
        _configure(False)


def events():
    MenuAudio.update()
    for event in pygame.event.get():
        command = (sys.platform == "darwin" and event.type == pygame.KEYDOWN
                   and getattr(event, "mod", 0) & pygame.KMOD_GUI)
        if command and event.key == pygame.K_q:
            yield pygame.event.Event(pygame.QUIT)
            continue
        if event.type == pygame.KEYDOWN and (event.key == pygame.K_F11 or (command and event.key == pygame.K_f)):
            if not getattr(event, "repeat", False):
                toggle()
            continue
        if event.type in (pygame.VIDEORESIZE, pygame.WINDOWSIZECHANGED,
                          pygame.WINDOWMAXIMIZED, pygame.WINDOWRESTORED):
            _sync_size()
        yield event


def canvas_pos(pos):
    """将事件发生时的窗口坐标映射到逻辑画布，保留拖动的起点和终点。"""
    _sync_size()
    x, y = pos
    return ((x - _viewport.x) * _canvas.get_width() // _viewport.width,
            (y - _viewport.y) * _canvas.get_height() // _viewport.height)


def mouse_pos():
    return canvas_pos(pygame.mouse.get_pos())


def present():
    _sync_size()
    image = _canvas
    if _scaled is not None:
        pygame.transform.smoothscale(_canvas, _viewport.size, _scaled)
        image = _scaled
    _window.blit(image, _viewport.topleft)
    pygame.display.update()

