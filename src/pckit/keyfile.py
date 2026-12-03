import errno
import hashlib
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

KEY_PATTERN = re.compile(r"^pcdk_[A-Za-z0-9_-]{43}$")
KEY_SEARCH_PATTERN = re.compile(r"pcdk_[A-Za-z0-9_-]{43}")

KEY_FILE_NAME = "device-key"
KEY_TEMP_PREFIX = ".device-key."
REDACTED = "[redacted]"

_KEY_SEARCH_BYTES = re.compile(KEY_SEARCH_PATTERN.pattern.encode("ascii"))
_KEY_LENGTH = len("pcdk_") + 43
READ_CHUNK_BYTES = 1 << 16
# Same check as `git grep -I`: a NUL byte near the start marks a binary file.
_BINARY_SNIFF_BYTES = 8000
# Inherited repository overrides would point git at a different repo than asked.
# A ceiling would hide a parent repository (such as a dotfiles repo in ~) from the
# check, while a later `git add -A` run there without it still commits the key.
_GIT_REPO_OVERRIDES = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_CEILING_DIRECTORIES",
)
_NOT_A_REPOSITORY = b"fatal: not a git repository"
_KEY_MODE = 0o600
# Any permission bit for the group or others makes the key readable or replaceable
# by another local user.
_SHARED_BITS = 0o077


class UnsafeLocation(Exception):
    pass


# The check could not finish, so the absence of a key is not proven. The message never
# carries git output or file names, which may contain the key itself. CLI exit code 4.
class KeyCheckFailed(Exception):
    pass


# git refused a repository whose .git entry is broken; the CLI names that entry, so
# the learner can repair or remove it.
class BrokenGitEntry(KeyCheckFailed):
    def __init__(self, path: Path) -> None:
        self.path = path
        super().__init__("git refused a broken .git entry")


# The key file is open to other local users and could not be made private: it is not
# used. A ValueError, so callers that treat a bad key file as missing keep doing so.
class KeyNotPrivate(ValueError):
    pass


class KeyExposed(Exception):
    def __init__(self, places: list[str]) -> None:
        self.places = list(places)
        super().__init__("device key found in: " + ", ".join(self.places))


def key_fingerprint(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def key_path(home: Path) -> Path:
    return home / KEY_FILE_NAME


# A symbolic link or a non-regular file in place of the key is refused, never read.
def read_key(home: Path) -> str | None:
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
    try:
        fd = os.open(key_path(home), flags)
    except FileNotFoundError:
        return None
    except OSError as error:
        if error.errno == errno.ELOOP:
            raise ValueError("device key file is a symbolic link") from error
        raise
    with os.fdopen(fd, "rb") as handle:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("device key file is not a regular file")
        if stat.S_IMODE(info.st_mode) & _SHARED_BITS:
            raise KeyNotPrivate("device key file is open to other users")
        payload = handle.read(_KEY_LENGTH + 2)
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ValueError("device key file has an invalid format") from error
    key = text.removesuffix("\n")
    if KEY_PATTERN.fullmatch(key) is None:
        raise ValueError("device key file has an invalid format")
    return key


# Returns True when the mode was changed. A missing file, a symbolic link or a
# non-regular file is left alone: read_key refuses those with its own error.
def make_key_private(home: Path) -> bool:
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK
    try:
        fd = os.open(key_path(home), flags)
    except FileNotFoundError:
        return False
    except OSError as error:
        if error.errno == errno.ELOOP:
            return False
        try:
            shared = stat.S_IMODE(key_path(home).lstat().st_mode) & _SHARED_BITS
        except OSError:
            shared = 0
        if shared:
            raise KeyNotPrivate("device key file could not be opened") from error
        return False
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            return False
        if stat.S_IMODE(info.st_mode) & _SHARED_BITS == 0:
            return False
        try:
            os.fchmod(fd, _KEY_MODE)
        except OSError as error:
            raise KeyNotPrivate("device key file could not be made private") from error
        return True
    finally:
        os.close(fd)


def write_key(home: Path, key: str) -> None:
    if KEY_PATTERN.fullmatch(key) is None:
        raise ValueError("device key has an invalid format")
    home.mkdir(mode=0o700, parents=True, exist_ok=True)
    descriptor, temp_name = tempfile.mkstemp(
        dir=home, prefix=KEY_TEMP_PREFIX, suffix=".tmp"
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(key + "\n")
            handle.flush()
            os.fsync(handle.fileno())
        temp_path.chmod(_KEY_MODE)
        temp_path.replace(key_path(home))
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise


def remove_key(home: Path) -> bool:
    try:
        key_path(home).unlink()
    except FileNotFoundError:
        return False
    return True


# record_link calls persist and restore under the state lock, so the previous key is
# read there and no other link can replace it in between. A damaged or unreadable key
# file cannot be put back as it was; without a readable key the state would not match
# it anyway, so restoring means removing the new one.
class KeySwap:
    def __init__(self, home: Path, key: str) -> None:
        self.home = home
        self.key = key
        self.previous: str | None = None
        self.restorable = True
        self.written = False
        self.restore_failed = False

    def persist(self) -> None:
        try:
            self.previous = read_key(self.home)
        except ValueError, OSError:
            self.previous = None
            self.restorable = False
        write_key(self.home, self.key)
        self.written = True

    def restore(self) -> None:
        try:
            if self.previous is None:
                remove_key(self.home)
            else:
                write_key(self.home, self.previous)
        except BaseException:
            self.restore_failed = True
            raise


def ensure_outside_kit(home: Path, kit_root: Path) -> None:
    if home.resolve().is_relative_to(kit_root.resolve()):
        raise UnsafeLocation("the settings directory must be outside the kit folder")


def redact(text: str) -> str:
    return KEY_SEARCH_PATTERN.sub(REDACTED, text)


def _run_git(cwd: Path, *args: str) -> subprocess.CompletedProcess[bytes] | None:
    git = shutil.which("git")
    if git is None or not cwd.is_dir():
        return None
    env = {
        name: value
        for name, value in os.environ.items()
        if name not in _GIT_REPO_OVERRIDES
    }
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_DISCOVERY_ACROSS_FILESYSTEM"] = "1"
    # Untranslated messages: "not a git repository" is told apart by its text.
    env["LC_ALL"] = "C"
    try:
        return subprocess.run(
            [git, "-C", str(cwd), "-c", "core.quotePath=false", *args],
            capture_output=True,
            env=env,
            check=False,
        )
    # A git found on PATH that cannot start (a missing interpreter in its shebang, no
    # execute permission) leaves the key unchecked: fail closed, not with a traceback.
    except OSError as error:
        raise KeyCheckFailed(f"git {args[0]} could not be started") from error


def _split_paths(output: bytes) -> list[str]:
    return [os.fsdecode(item) for item in output.split(b"\0") if item]


# git prints "not a git repository" also for a broken repository that may be repaired
# later (a damaged HEAD, a worktree file whose gitdir is gone), and a `git add -A` run
# after the repair would commit the key. So every .git entry in the folder or up the
# tree blocks the check, unless it is clearly not a repository: a folder (or gitdir
# target) without a HEAD file, such as an empty ~/.git left by an interrupted
# `git init`.
def _broken_git_entry(path: Path) -> Path | None:
    folder = path.resolve()
    for place in (folder, *folder.parents):
        entry = place / ".git"
        if os.path.lexists(entry) and _may_be_repository(entry):
            return entry
    return None


def _may_be_repository(entry: Path) -> bool:
    if entry.is_symlink() and not entry.exists():
        # A dangling link may point to a drive that is not mounted right now.
        return True
    if entry.is_dir():
        return _has_head(entry)
    if not entry.is_file():
        return True
    target = _gitdir_target(entry)
    return target is None or _has_head(target)


# An unreadable folder cannot prove that HEAD is missing.
def _has_head(git_dir: Path) -> bool:
    try:
        (git_dir / "HEAD").lstat()
    except FileNotFoundError, NotADirectoryError:
        return False
    except OSError:
        return True
    return True


# None for an unreadable .git file, one without a gitdir line or one whose gitdir is
# missing: such a file cannot point anywhere, so it is a broken worktree.
def _gitdir_target(entry: Path) -> Path | None:
    try:
        first_line = entry.read_text(encoding="utf-8").partition("\n")[0]
    except OSError, UnicodeDecodeError:
        return None
    prefix, separator, target = first_line.partition(":")
    if prefix.strip() != "gitdir" or not separator or not target.strip():
        return None
    resolved = entry.parent / target.strip()
    return resolved if resolved.is_dir() else None


# Only "not a git repository" with no broken .git entry means there is nothing to
# check. Any other failure, such as git refusing a repository with dubious ownership,
# leaves the key unchecked.
def _inside_work_tree(path: Path) -> bool:
    result = _run_git(path, "rev-parse", "--is-inside-work-tree")
    if result is None:
        return False
    if result.returncode == 0:
        return result.stdout.strip() == b"true"
    if result.stderr.lstrip().startswith(_NOT_A_REPOSITORY):
        broken = _broken_git_entry(path)
        if broken is None:
            return False
        raise BrokenGitEntry(broken)
    raise KeyCheckFailed(f"git rev-parse failed with exit code {result.returncode}")


def _git_in_repo(cwd: Path, *args: str) -> subprocess.CompletedProcess[bytes]:
    result = _run_git(cwd, *args)
    if result is None:
        raise KeyCheckFailed(f"git {args[0]} could not be started")
    return result


def _grep_tracked(kit_root: Path, *, cached: bool) -> list[str]:
    args = ["grep", "-I", "-l", "-z", "-E", KEY_SEARCH_PATTERN.pattern]
    if cached:
        args.insert(1, "--cached")
    result = _git_in_repo(kit_root, *args)
    # git grep exits with 1 when nothing matched; any other non-zero code is a failure.
    if result.returncode == 1:
        return []
    if result.returncode != 0:
        raise KeyCheckFailed(f"git grep failed with exit code {result.returncode}")
    return _split_paths(result.stdout)


def _list_files(kit_root: Path, *selection: str) -> list[str]:
    result = _git_in_repo(kit_root, "ls-files", "-z", *selection, "--exclude-standard")
    if result.returncode != 0:
        raise KeyCheckFailed(f"git ls-files failed with exit code {result.returncode}")
    return _split_paths(result.stdout)


def _stream_has_key(descriptor: int) -> bool:
    tail = b""
    sniffed = 0
    while chunk := os.read(descriptor, READ_CHUNK_BYTES):
        if sniffed < _BINARY_SNIFF_BYTES:
            if b"\0" in chunk[: _BINARY_SNIFF_BYTES - sniffed]:
                return False
            sniffed += len(chunk)
        window = tail + chunk
        if _KEY_SEARCH_BYTES.search(window) is not None:
            return True
        # The overlap keeps a key split across two reads whole in the next window.
        tail = window[-(_KEY_LENGTH - 1) :]
    return False


# Symlinks are never followed (their target text is checked instead) and only regular
# files are read, so a FIFO or device in the work tree cannot block or flood the check.
def _file_has_key(path: Path) -> bool:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    except OSError as error:
        raise KeyCheckFailed("an untracked file could not be inspected") from error
    if stat.S_ISLNK(info.st_mode):
        try:
            target = os.readlink(path)
        except OSError as error:
            raise KeyCheckFailed("an untracked link could not be read") from error
        return KEY_SEARCH_PATTERN.search(target) is not None
    if not stat.S_ISREG(info.st_mode):
        return False
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC
    try:
        descriptor = os.open(path, flags)
    except OSError as error:
        raise KeyCheckFailed("an untracked file could not be read") from error
    try:
        # The path may have been swapped between lstat and open.
        if not stat.S_ISREG(os.fstat(descriptor).st_mode):
            return False
        return _stream_has_key(descriptor)
    except OSError as error:
        raise KeyCheckFailed("an untracked file could not be read") from error
    finally:
        os.close(descriptor)


def _kit_places(kit_root: Path) -> list[str]:
    named = [
        name
        for name in _list_files(kit_root, "--cached", "--others")
        if KEY_SEARCH_PATTERN.search(name) is not None
    ]
    untracked = [
        name
        for name in _list_files(kit_root, "--others")
        if _file_has_key(kit_root / name)
    ]
    return [
        *named,
        *_grep_tracked(kit_root, cached=True),
        *_grep_tracked(kit_root, cached=False),
        *untracked,
    ]


# The settings folder may not exist yet (first link) while its path is still in the
# index of a parent repository, so git runs from the nearest folder that exists.
def _nearest_folder(home: Path) -> tuple[Path, Path]:
    current = home
    while not current.is_dir() and current.parent != current:
        current = current.parent
    return current, home.relative_to(current)


def _key_file_tracked(home: Path) -> bool:
    base, inner = _nearest_folder(home)
    if not _inside_work_tree(base):
        return False
    spec = ":(literal)" + (inner / KEY_FILE_NAME).as_posix()
    result = _git_in_repo(base, "ls-files", "--error-unmatch", "--", spec)
    if result.returncode == 0:
        return True
    if result.returncode == 1:
        return False
    raise KeyCheckFailed(f"git ls-files failed with exit code {result.returncode}")


# Returns redacted places only; raw key values never leave this function.
def find_key_exposure(kit_root: Path, home: Path) -> list[str]:
    places: list[str] = []
    if _key_file_tracked(home):
        places.append(KEY_FILE_NAME)
    if _inside_work_tree(kit_root):
        for name in _kit_places(kit_root):
            place = redact(name)
            if place not in places:
                places.append(place)
    return places


def _git_would_skip_key(home: Path) -> bool:
    top = _run_git(home, "rev-parse", "--show-toplevel")
    if top is None:
        return True
    if top.returncode != 0:
        return (
            top.stderr.lstrip().startswith(_NOT_A_REPOSITORY)
            and _broken_git_entry(home) is None
        )
    ignored = _run_git(home, "check-ignore", "-q", KEY_FILE_NAME)
    return ignored is not None and ignored.returncode == 0


# Fails closed like the kit-folder check: a git error counts as "not ignored" unless
# git said "not a git repository" and no .git entry up the tree may be a repository.
def key_ignore_warning(home: Path) -> str | None:
    try:
        if _git_would_skip_key(home):
            return None
    except KeyCheckFailed:
        pass
    return (
        "the device-key file is inside a git work tree and is not ignored by git; "
        "add it to .gitignore so that 'git add -A' never commits it"
    )
