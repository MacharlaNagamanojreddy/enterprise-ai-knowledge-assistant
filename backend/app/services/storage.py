"""File storage abstraction.

Files are stored under server-generated keys (owner/document-id + extension); the
user-supplied filename is never used as a path. Swapping in S3/GCS later only means
another class with the same three methods.
"""

import logging
import os
import shutil
import tempfile
from pathlib import Path
from typing import BinaryIO, Protocol

logger = logging.getLogger(__name__)


class FileStorage(Protocol):
    def save(self, key: str, source: BinaryIO) -> None: ...
    def path_for(self, key: str) -> Path: ...
    def delete(self, key: str) -> None: ...


class LocalFileStorage:
    def __init__(self, base_dir: str | Path):
        self.base_dir = Path(base_dir).resolve()

    def path_for(self, key: str) -> Path:
        path = (self.base_dir / key).resolve()
        if not path.is_relative_to(self.base_dir):
            raise ValueError("Storage key escapes the storage directory")
        return path

    def save(self, key: str, source: BinaryIO) -> None:
        """Copy to a temp file in the target directory, then atomically rename."""
        target = self.path_for(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".upload-")
        try:
            with os.fdopen(fd, "wb") as out:
                source.seek(0)
                shutil.copyfileobj(source, out)
            os.replace(tmp, target)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def delete(self, key: str) -> None:
        """Best effort: a missing file is not an error, other failures are logged."""
        try:
            self.path_for(key).unlink(missing_ok=True)
        except OSError:
            logger.exception("Failed to delete stored file %s", key)
