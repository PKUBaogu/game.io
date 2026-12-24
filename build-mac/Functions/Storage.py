"""球员与衣柜共用的资料写入、回收和顺序管理。"""
import json
import shutil
import tempfile
import unicodedata
from contextlib import contextmanager, suppress
from pathlib import Path

import pygame


class _PlayerChanges:
    """只记录本次进入球员页面后实际改过的文件，不复制整个存档或回收站。"""
    def __init__(self, root):
        self.root = root
        self.files = {}
        self.archived = {}
        self.new_dirs = set()

    @property
    def changed(self):
        return bool(self.files or self.archived)

    def restore(self):
        if not self.changed:
            return
        # 在原目录所在卷预写原始内容，确认可写后才开始切换。重命名可逆。
        stage = Path(tempfile.mkdtemp(dir=self.root))
        moves = []

        def move(source, dest):
            if dest.exists() or dest.is_symlink():
                raise FileExistsError(dest)
            source.rename(dest)
            moves.append((source, dest))

        try:
            replacements = []
            for i, (path, (original, saved)) in enumerate(self.files.items()):
                # 先编辑再删除时，最后一次保存的文件现在位于回收站。
                current = self.archived.get(path.parent, path.parent) / path.name
                if current.is_symlink() or current.read_bytes() != saved:
                    raise OSError("Player data changed outside Customs")
                prior = stage / f"prior-{i}"
                if original is not None:
                    prior.write_bytes(original)
                replacements.append((path, prior, stage / f"saved-{i}"))
            for folder, archived in self.archived.items():
                if not archived.is_dir() or archived.is_symlink():
                    raise OSError("Missing player archive")
                move(archived, folder)
            for path, prior, backup in replacements:
                move(path, backup)
                if prior.exists():
                    move(prior, path)
        except OSError:
            # 失败时仍可再次撤销。如果连回滚也失败，保留现场的备份文件。
            for src, dst in reversed(moves):
                dst.rename(src)
            shutil.rmtree(stage, ignore_errors=True)
            raise
        shutil.rmtree(stage, ignore_errors=True)
        # 只清理本次新建且仍为空的目录，保留先前已有的目录及其他文件。
        for folder in sorted(self.new_dirs, key=lambda p: len(p.parts), reverse=True):
            with suppress(OSError):
                folder.rmdir()
        self.files.clear()
        self.archived.clear()
        self.new_dirs.clear()


_changes = None


@contextmanager
def player_changes(root):
    """每次打开 Customs 都有独立的撤销范围，离开后释放原始图片。"""
    global _changes
    previous = _changes
    _changes = _PlayerChanges(root)
    try:
        yield _changes
    finally:
        _changes = previous


def _mkdir(path):
    if _changes and (path == _changes.root or path.parent == _changes.root) and not path.exists():
        if not _changes.root.exists():
            _changes.new_dirs.add(_changes.root)
        _changes.new_dirs.add(path)
    path.mkdir(parents=True, exist_ok=True)


@contextmanager
def _record_files(root, folder, files):
    """提交成功后才记录。重复保存保留首次写入前的字节和最新结果。"""
    if not _changes or root != _changes.root:
        yield
        return
    updates = {}
    for staged in files:
        target = folder / staged.name
        if target in _changes.files:
            original = _changes.files[target][0]
        else:
            original = target.read_bytes() if target.exists() else None
        updates[target] = original, staged.read_bytes()
    yield
    _changes.files.update(updates)


def ordered(items, root, filename="order.json"):
    # 按稳定的球员标识排序。忽略失效标识，新增球员按原顺序追加。
    try:
        keys = json.loads((root / filename).read_text("utf-8-sig"))
    except (OSError, ValueError):
        return items
    if not isinstance(keys, list):
        return items
    positions = {key: i for i, key in enumerate(keys) if isinstance(key, str)}
    return sorted(items, key=lambda player: positions.get(player.key, len(keys)))


def move(items, root, source, target, left, right):
    """先写入排序文件，再替换列表，保持两名玩家当前选择。"""
    if not (0 <= source < len(items) and 0 <= target < len(items)):
        raise IndexError("Invalid position")
    if source == target:
        return left, right
    updated = items.copy()
    updated.insert(target, updated.pop(source))
    return _save_order(items, root, updated, left, right)


def alphabetical(items):
    # 球衣按英文显示名排序，球员的 name 字段就是英文名。
    def key(item):
        name = getattr(item, "english_name", item.name).strip().casefold()
        # 英文索引中 Álvarez、Ødegaard 分别归于 A、O，显示名和存档原样保留。
        name = "".join(c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c))
        name = name.translate(str.maketrans({"ø": "o", "ł": "l", "æ": "ae", "œ": "oe"}))
        return not ("a" <= name[:1] <= "z"), name
    return sorted(items, key=key)


def alphabetize(items, root, left, right, subset=None):
    if subset is None:
        updated = alphabetical(items)
    else:
        # 衣柜分类排序只交换本组位置，保留其余分类的手动顺序。
        keys = {item.key for item in subset}
        ordered_group = iter(alphabetical(subset))
        updated = [next(ordered_group) if item.key in keys else item for item in items]
    return _save_order(items, root, updated, left, right)


def save_order(items, root, filename="order.json"):
    _mkdir(root)
    with tempfile.TemporaryDirectory(dir=root) as temp:
        path = Path(temp) / filename
        path.write_text(json.dumps([item.key for item in items], indent=2), "utf8")
        with _record_files(root, root, [path]):
            path.replace(root / filename)


def _save_order(items, root, updated, left, right):
    save_order(updated, root)
    indices = updated.index(items[left]), updated.index(items[right])
    items[:] = updated
    return indices


def archive(items, root, item, left, right):
    """只移动自定义资料，内置图片始终保留。"""
    index = items.index(item)
    folder = root / item.key
    trash = root / "Deleted"
    _mkdir(trash)
    archived = trash / item.key
    had_folder = folder.is_dir()
    if had_folder:
        folder.rename(archived)
    else:
        archived.mkdir()
    if _changes and _changes.root == root:
        _changes.archived[folder] = archived
        if not had_folder:
            _changes.new_dirs.add(folder)
    items.pop(index)

    def remaining(selected):
        if selected == index:
            return min(index, len(items) - 1)
        return selected - 1 if selected > index else selected

    return remaining(left), remaining(right)


def write_profile(folder, info, images):
    """先写好变更，再替换目标文件。出错时恢复已替换的文件。"""
    _mkdir(folder)
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        staging = Path(temp)
        files = []
        for filename, photo in images.items():
            path = staging / filename
            pygame.image.save(photo, str(path))
            files.append(path)
        profile = staging / "profile.json"
        profile.write_text(json.dumps(info, ensure_ascii=False, indent=2), "utf8")
        files.append(profile)
        installed = []
        try:
            with _record_files(folder.parent, folder, files):
                for path in files:
                    target = folder / path.name
                    backup = staging / (path.name + ".bak")
                    if target.exists():
                        shutil.copyfile(target, backup)
                    path.replace(target)
                    installed.append((target, backup))
        except OSError:
            for target, backup in reversed(installed):
                if backup.exists():
                    backup.replace(target)
                else:
                    target.unlink(missing_ok=True)
            raise
