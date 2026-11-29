"""Host-bound content-addressed storage for explicit local model inputs."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path, PurePosixPath
import secrets
import stat
import tempfile
from dataclasses import dataclass


class LocalModelContentStoreError(ValueError):
    """Raised with a redacted local-model content-store classification."""


@dataclass(frozen=True)
class LocalModelContentObject:
    """One stored file with path-free content identity."""

    filename: str
    sha256: str


class LocalModelContentStore:
    """Store explicit model files by digest and one persistent store identity."""

    def __init__(self, root: Path) -> None:
        if not isinstance(root, Path):
            raise LocalModelContentStoreError("local_store_unavailable")
        self.root = root
        self._objects = root / "objects"
        self._store_id_path = root / "store-id"
        try:
            if root.is_symlink():
                raise OSError
            root.mkdir(parents=True, exist_ok=True, mode=0o700)
            if self._store_id_path.is_symlink():
                raise OSError
            if self._store_id_path.exists():
                store_id = self._store_id_path.read_text(encoding="ascii").strip()
                if not _valid_digest(store_id, 32):
                    raise OSError
            else:
                store_id = secrets.token_hex(16)
                descriptor = os.open(
                    self._store_id_path,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                    0o600,
                )
                with os.fdopen(descriptor, "w", encoding="ascii") as stream:
                    stream.write(store_id + "\n")
            self._objects.mkdir(mode=0o700, exist_ok=True)
        except OSError as error:
            raise LocalModelContentStoreError("local_store_unavailable") from error
        self.store_id = store_id

    def add_path(self, source: Path) -> tuple[LocalModelContentObject, ...]:
        """Store exactly one explicit file or a regular-file directory tree."""

        entries = self.list_path(source)
        return self.add_selected_path(source, tuple(name for name, _ in entries))

    def list_path(self, source: Path) -> tuple[tuple[str, Path], ...]:
        """Validate and enumerate exactly one explicit path without copying it."""

        if not isinstance(source, Path) or source.is_symlink():
            raise LocalModelContentStoreError("local_source_invalid")
        try:
            mode = source.lstat().st_mode
            if stat.S_ISREG(mode):
                entries = ((source.name, source),)
            elif stat.S_ISDIR(mode):
                entries = tuple(self._directory_files(source))
            else:
                raise LocalModelContentStoreError("local_source_invalid")
            if not entries:
                raise LocalModelContentStoreError("local_source_invalid")
            return tuple(sorted(entries, key=lambda item: item[0]))
        except LocalModelContentStoreError:
            raise
        except OSError as error:
            raise LocalModelContentStoreError("local_source_invalid") from error

    def add_selected_path(
        self, source: Path, filenames: tuple[str, ...]
    ) -> tuple[LocalModelContentObject, ...]:
        """Store only selected regular files beneath an explicit source path."""

        entries = dict(self.list_path(source))
        if (
            not filenames
            or len(set(filenames)) != len(filenames)
            or any(filename not in entries for filename in filenames)
        ):
            raise LocalModelContentStoreError("local_source_invalid")
        return tuple(
            LocalModelContentObject(filename, self._store_file(entries[filename]))
            for filename in filenames
        )

    def resolve_file(self, *, store_id: str, sha256_digest: str) -> Path | None:
        """Return one verified host-local object without searching other roots."""

        if store_id != self.store_id:
            return None
        if not _valid_digest(sha256_digest, 64):
            raise LocalModelContentStoreError("material_integrity_failed")
        path = self._object_path(sha256_digest)
        try:
            if path.is_symlink():
                raise OSError
            if not path.exists():
                return None
            if not stat.S_ISREG(path.lstat().st_mode):
                raise OSError
            if _sha256_file(path) != sha256_digest:
                raise LocalModelContentStoreError("material_integrity_failed")
            return path
        except LocalModelContentStoreError:
            raise
        except OSError as error:
            raise LocalModelContentStoreError("material_integrity_failed") from error

    def read(self, *, store_id: str, sha256_digest: str) -> bytes | None:
        """Read one verified object for byte-oriented material admission."""

        path = self.resolve_file(store_id=store_id, sha256_digest=sha256_digest)
        return path.read_bytes() if path is not None else None

    def _directory_files(self, root: Path):
        def reject_walk_error(error: OSError) -> None:
            raise LocalModelContentStoreError("local_source_invalid") from error

        for directory, names, filenames in os.walk(
            root, followlinks=False, onerror=reject_walk_error
        ):
            directory_path = Path(directory)
            for name in tuple(names):
                child = directory_path / name
                try:
                    mode = child.lstat().st_mode
                except OSError as error:
                    raise LocalModelContentStoreError("local_source_invalid") from error
                if not stat.S_ISDIR(mode):
                    raise LocalModelContentStoreError("local_source_invalid")
            for name in filenames:
                child = directory_path / name
                try:
                    mode = child.lstat().st_mode
                except OSError as error:
                    raise LocalModelContentStoreError("local_source_invalid") from error
                if not stat.S_ISREG(mode):
                    raise LocalModelContentStoreError("local_source_invalid")
                relative = PurePosixPath(child.relative_to(root).as_posix())
                if not _safe_relative(relative.as_posix()):
                    raise LocalModelContentStoreError("local_source_invalid")
                yield relative.as_posix(), child

    def _store_file(self, source: Path) -> str:
        digest = hashlib.sha256()
        self._objects.mkdir(mode=0o700, exist_ok=True)
        temporary_path: Path | None = None
        try:
            descriptor = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
            with os.fdopen(descriptor, "rb") as source_stream:
                before = os.fstat(source_stream.fileno())
                if not stat.S_ISREG(before.st_mode):
                    raise LocalModelContentStoreError("local_source_invalid")
                with tempfile.NamedTemporaryFile(
                    mode="wb", dir=self._objects, prefix=".staging-", delete=False
                ) as target:
                    temporary_path = Path(target.name)
                    for chunk in iter(lambda: source_stream.read(1024 * 1024), b""):
                        digest.update(chunk)
                        target.write(chunk)
                    target.flush()
                    os.fsync(target.fileno())
                after = os.fstat(source_stream.fileno())
                if (before.st_size, before.st_mtime_ns) != (
                    after.st_size,
                    after.st_mtime_ns,
                ):
                    raise LocalModelContentStoreError("local_source_changed")
            value = digest.hexdigest()
            destination = self._object_path(value)
            if destination.exists():
                if destination.is_symlink() or _sha256_file(destination) != value:
                    raise LocalModelContentStoreError("material_integrity_failed")
                temporary_path.unlink()
            else:
                destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                os.replace(temporary_path, destination)
            temporary_path = None
            return value
        except LocalModelContentStoreError:
            raise
        except OSError as error:
            raise LocalModelContentStoreError("local_store_unavailable") from error
        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)

    def _object_path(self, digest: str) -> Path:
        return self._objects / digest[:2] / digest[2:]


def host_model_content_store(host_state_root: Path) -> LocalModelContentStore:
    """Open the DAR-owned model content store beneath one host state root."""

    if not isinstance(host_state_root, Path):
        raise LocalModelContentStoreError("local_store_unavailable")
    try:
        host_state_root.mkdir(parents=True, exist_ok=True, mode=0o700)
        mode = host_state_root.lstat().st_mode
        if stat.S_ISLNK(mode) or not stat.S_ISDIR(mode):
            raise OSError
        os.chmod(host_state_root, 0o700)
        return LocalModelContentStore(host_state_root / "model-content-store")
    except OSError as error:
        raise LocalModelContentStoreError("local_store_unavailable") from error


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _valid_digest(value: str, length: int) -> bool:
    return (
        isinstance(value, str)
        and len(value) == length
        and all(character in "0123456789abcdef" for character in value)
    )


def _safe_relative(value: str) -> bool:
    path = PurePosixPath(value)
    return (
        bool(value)
        and not value.startswith("/")
        and "\\" not in value
        and path.as_posix() == value
        and all(part not in {"", ".", ".."} for part in path.parts)
    )
