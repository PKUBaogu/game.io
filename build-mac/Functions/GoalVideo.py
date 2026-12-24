"""静音进球回放导出。优先输出 H.264 MP4，缺少编码器时直接封装 MJPEG AVI。"""
from datetime import datetime
from pathlib import Path
import os
import sys
import shutil
import struct
import subprocess
import tempfile


from Functions.GamePaths import REPLAYS, ROOT

REPLAY_FOLDER = REPLAYS.relative_to(ROOT).as_posix()


def _frames(clip):
    count = 0
    for jpeg in clip.frames():
        if jpeg[:2] != b"\xff\xd8" or jpeg[-2:] != b"\xff\xd9":
            raise OSError("Invalid replay frame")
        count += 1
        yield jpeg
    if count == 0:
        raise OSError("No replay frames")


def _mp4(clip, path, ffmpeg):
    # 只通过管道传递 JPEG，参数始终分开放置，支持带空格或中文的游戏路径。
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
           "-f", "mjpeg", "-framerate", str(clip.fps), "-i", "pipe:0",
           "-an", "-c:v", "libx264", "-threads", "2", "-preset", "veryfast",
           "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
           "-f", "mp4", str(path)]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
        try:
            with process.stdin:
                for jpeg in _frames(clip):
                    process.stdin.write(jpeg)
            if process.wait(timeout=90) != 0 or path.stat().st_size == 0:
                raise OSError("MP4 encoder failed")
        finally:
            if process.poll() is None:
                process.kill()


def _chunk(name, payload):
    return struct.pack("<4sI", name, len(payload)) + payload + bytes(len(payload) % 2)


def _avi_header(clip, count=0, peak=0, media=0, total=8):
    w, h = clip.size
    fps = int(clip.fps)
    main = struct.pack("<14I", round(1000000/fps), peak*fps, 0, 0x10, count, 0, 1,
                       peak, w, h, 0, 0, 0, 0)
    stream = struct.pack("<4s4sIHH8I4h", b"vids", b"MJPG", 0, 0, 0, 0, 1, fps, 0,
                         count, peak, 0xffffffff, 0, 0, 0, w, h)
    bitmap = struct.pack("<IiiHH4sIiiII", 40, w, h, 1, 24, b"MJPG", w*h*3, 0, 0, 0, 0)
    video = _chunk(b"LIST", b"strl" + _chunk(b"strh", stream) + _chunk(b"strf", bitmap))
    header = _chunk(b"LIST", b"hdrl" + _chunk(b"avih", main) + video)
    return (struct.pack("<4sI4s", b"RIFF", total-8, b"AVI ") + header
            + struct.pack("<4sI4s", b"LIST", media+4, b"movi"))


def _avi(clip, path):
    # 不重编码。每帧都是可独立跳转的关键帧，索引偏移从 movi 标识起算。
    index = bytearray()
    count = peak = 0
    with path.open("wb") as file:
        file.write(_avi_header(clip))
        start = file.tell()
        for jpeg in _frames(clip):
            size = len(jpeg)
            index.extend(struct.pack("<4sIII", b"00dc", 0x10, file.tell()-start+4, size))
            file.write(_chunk(b"00dc", jpeg))
            peak = max(peak, size)
            count += 1
        media = file.tell()-start
        file.write(_chunk(b"idx1", index))
        total = file.tell()
        file.seek(0)
        file.write(_avi_header(clip, count, peak, media, total))


def _encoder():
    if sys.platform == "darwin":
        exe_dir = Path(sys.executable).resolve().parent
        for folder in (Path(getattr(sys, "_MEIPASS", exe_dir)), exe_dir,
                       exe_dir.parent / "Frameworks", Path("/opt/homebrew/bin"), Path("/usr/local/bin")):
            candidate = folder / "ffmpeg"
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
    return shutil.which("ffmpeg")


def export(clip):
    """导出成功后才显示最终文件名，返回绝对路径。失败时抛出 OSError。"""
    folder = REPLAYS
    folder.mkdir(exist_ok=True)
    prefix = datetime.now().strftime("Goal_%Y%m%d_%H%M%S_%f_")
    with tempfile.NamedTemporaryFile(dir=folder, prefix=prefix, suffix=".tmp", delete=False) as tmp:
        path = Path(tmp.name)
    try:
        binary = _encoder()
        if binary:
            try:
                _mp4(clip, path, binary)
            except (OSError, subprocess.SubprocessError):
                pass
            else:
                return path.rename(path.with_suffix(".mp4"))
        _avi(clip, path)
        return path.rename(path.with_suffix(".avi"))
    except (struct.error, ValueError, OverflowError, ZeroDivisionError) as exc:
        raise OSError("Invalid replay data") from exc
    finally:
        path.unlink(missing_ok=True)
