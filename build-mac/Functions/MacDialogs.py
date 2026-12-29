"""Keep Aqua Tk and SDL on separate main threads in two processes.

Only the game writes profiles. The editor returns proposed edits over a private
socket pair, so undo, previous selections and in-memory surfaces stay intact.
"""
import base64
import json
import os
import socket
import subprocess
import sys
import unicodedata
from multiprocessing.connection import Connection

from Functions import GamePaths, Language


def _send(pipe, data):
    pipe.send_bytes(json.dumps(data, ensure_ascii=False).encode())


def _receive(pipe):
    return json.loads(pipe.recv_bytes(3_000_000))


def _encode(surface, prior):
    import pygame
    if surface is None:
        return None
    if surface is prior:
        return "same"
    return base64.b64encode(pygame.image.tobytes(surface, "RGBA")).decode("ascii")


def _decode(value, prior, size):
    import pygame
    if value is None:
        return None
    if value == "same":
        return prior
    return pygame.image.frombytes(base64.b64decode(value, validate=True), size, "RGBA")


def _apply(item, outfit, data):
    from Functions import Character as ch, Wardrobe
    if data.get("delete"):
        return (ch.delete_outfit if outfit else ch.delete_player)(item)
    if outfit:
        image = _decode(data["image"], item and item.image, Wardrobe.SIZE)
        return ch.save_outfit(item, data["name"], image, zh_name=data["zh_name"],
                              nick=data["nick"], colors=data["colors"])
    before = item.sides[0] if item else [None]*3
    photos = [_decode(pic, old, ch.PORTRAIT_SIZE)
              for pic, old in zip(data["photos"], before, strict=True)]
    args = data["name"], data["nick"], tuple(data["color"]), photos
    if item is None:
        return ch.add_player(*args, zh_name=data["zh_name"])
    return ch.update_player(item, *args, zh_name=data["zh_name"])


class _Actions:
    def __init__(self, pipe):
        self.pipe = pipe

    def _submit(self, **edit):
        for field in ("name", "zh_name"):
            if field in edit:
                edit[field] = unicodedata.normalize("NFC", edit[field])
        _send(self.pipe, {"edit": edit})
        reply = _receive(self.pipe)
        if "error" in reply:
            raise ValueError(reply["error"])

    def delete_player(self, item):
        self._submit(delete=True)

    delete_outfit = delete_player

    def add_player(self, name, nick, color, photos, *, zh_name):
        self.update_player(None, name, nick, color, photos, zh_name=zh_name)

    def update_player(self, item, name, nick, color, photos, *, zh_name):
        before = item.sides[0] if item else [None]*3
        self._submit(name=name, nick=nick, color=color, zh_name=zh_name,
                     photos=[_encode(pic, old) for pic, old in zip(photos, before, strict=True)])

    def save_outfit(self, item, name, image, *, zh_name, nick, colors):
        self._submit(name=name, nick=nick, zh_name=zh_name, colors=colors,
                     image=_encode(image, item and item.image))


def child(fd):
    """Run before pygame.init. The game remains responsible for SDL events."""
    with Connection(fd) as pipe:
        options = _receive(pipe)
        Language.current = options["language"]
        kind = options["kind"]
        if kind == "probe":
            import tkinter
            from PIL import ImageTk
            result = tkinter.Tcl().eval("info patchlevel")
        elif kind == "file":
            from Functions.TournamentSlots import _file_dialog
            result = _file_dialog(options["slot"], options["exporting"])
        else:
            from Functions import Character as ch, PlayerEditor
            outfit = kind == "outfit"
            collection = ch.shirts if outfit else ch.characterlist
            key = options["key"]
            item = next(it for it in collection if it.key == key) if key else None
            result = PlayerEditor._editor(item, outfit, actions=_Actions(pipe))
        _send(pipe, {"result": result})


def _dialog(kind, item=None, **options):
    import pygame
    from Functions import Display
    cmd = [sys.executable]
    if not GamePaths.FROZEN:
        cmd += ["-B", str(GamePaths.ROOT / "Main.py")]
    active = pygame.display.get_init() and pygame.display.get_surface() is not None
    restore = active and Display.fullscreen and pygame.display.get_driver() == "cocoa"
    if restore:
        Display.toggle()
    committed = False
    try:
        parent, remote = socket.socketpair()
        with parent, remote, Connection(parent.detach()) as pipe:
            cmd += ["--mac-dialog", str(remote.fileno())]
            env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
            with subprocess.Popen(cmd, pass_fds=(remote.fileno(),), env=env) as process:
                remote.close()
                try:
                    _send(pipe, dict(options, kind=kind, language=Language.current, key=item and item.key))
                    while True:
                        if active:
                            pygame.event.pump()
                        if not pipe.poll(0.04):
                            continue
                        message = _receive(pipe)
                        if "result" in message:
                            return message["result"]
                        if kind not in ("player", "outfit") or committed:
                            raise OSError("Unexpected editor request")
                        try:
                            _apply(item, kind == "outfit", message["edit"])
                        except ValueError as exc:
                            _send(pipe, {"error": str(exc)})
                        except (OSError, pygame.error):
                            _send(pipe, {"error": Language.tr("Check the game folder's write permissions and available space.")})
                        else:
                            committed = True
                            _send(pipe, {})
                finally:
                    if process.poll() is None:
                        try:
                            process.wait(timeout=2)
                        except subprocess.TimeoutExpired:
                            process.terminate()
    except (EOFError, OSError, subprocess.SubprocessError) as exc:
        if kind not in ("player", "outfit"):
            raise OSError("Could not open macOS dialog") from exc
        return committed
    finally:
        if active:
            pygame.event.clear([pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.KEYDOWN, pygame.KEYUP])
        if restore:
            Display.toggle()


def edit(item, outfit):
    return _dialog("outfit" if outfit else "player", item)


def file_dialog(slot, exporting):
    return _dialog("file", slot=slot, exporting=exporting)


def editor_button(tk):
    """Aqua push buttons ignore background colours used for team colour samples."""
    class Button(tk.Label):
        def __init__(self, master, *, command=None, **kwargs):
            self.command = command
            super().__init__(master, takefocus=True, highlightthickness=1,
                             highlightbackground="#20334b", highlightcolor="#97eaff",
                             padx=4, pady=4, **kwargs)
            self.bind("<ButtonRelease-1>", self._activate)
            self.bind("<space>", self._activate)
            self.bind("<Return>", self._activate)

        def configure(self, cnf=None, **kwargs):
            if "command" in kwargs:
                self.command = kwargs.pop("command")
                if cnf is None and not kwargs:
                    return
            return super().configure(cnf, **kwargs)

        def _activate(self, event):
            if event.type == tk.EventType.ButtonRelease:
                if not (0 <= event.x < self.winfo_width() and 0 <= event.y < self.winfo_height()):
                    return
            if self.command and self["state"] != tk.DISABLED:
                self.command()
            return "break"

    return Button


def smoke_test():
    """Headless check for packaged binaries. Never use a real save slot."""
    import tempfile
    from pathlib import Path
    import pygame
    from Functions import Button, Display, MatchKeys
    assert GamePaths.MAC_APP, "Launch the bundled macOS executable"
    root = Path.home() / "Library/Application Support/BigHeadV7.2"
    assert Path.cwd().samefile(root)
    assert GamePaths.RESOURCES == root / "Resources"
    assert (GamePaths.RESOURCES / "Character/Characterlist.txt").is_file()
    for folder in (GamePaths.SETTINGS, GamePaths.SAVES, GamePaths.REPLAYS):
        assert folder.parent == GamePaths.RESOURCES
        with tempfile.TemporaryDirectory(dir=folder) as test:
            file = Path(test) / "正常·Álvarez.txt"
            file.write_text("fixture", "utf-8")
            GamePaths.prepare()
            assert file.read_text("utf-8") == "fixture"
    print("Tcl version", _dialog("probe"))
    pygame.display.init()
    pygame.font.init()
    assert Button.GameFont(None, 28).render("大头足球", True, "white").get_width() > 0
    assert all(Button.FONTS.values())
    Display.open_page((1050, 750))
    for key, scan, _ in MatchKeys._BINDINGS:
        event = pygame.event.Event(pygame.KEYDOWN, key=key, scancode=scan, mod=0)
        assert MatchKeys.keydown(event) == key
    original = Display.fullscreen
    for key, mod in [(pygame.K_F11, 0), (pygame.K_f, pygame.KMOD_GUI)]:
        pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=key, mod=mod))
        list(Display.events())
        assert Display.fullscreen != original
        original = Display.fullscreen
    # Verify the active roster using the game's own loader, separate from world stars.
    from Functions import Character as ch
    players = ch.personal_players() if hasattr(ch, "personal_players") else ch.characterlist
    expected = json.loads((GamePaths.RESOURCES/"Character/Custom/order.json").read_text("utf-8"))
    assert [p.key for p in players] == expected and len(players) == 19
    assert not list(GamePaths.SAVES.glob("*.json"))
    print("Roster: 19, tournament saves: 0")
    print("macOS bootstrap, dialogs, fonts and controls OK")

