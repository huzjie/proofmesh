"""Choosing a store from configuration.

``store.kind`` is either ``memory`` or ``filesystem``; the filesystem one needs
``store.root``.  Unknown values raise instead of silently degrading to memory,
because a silently-ephemeral store is the kind of bug that is discovered a week
later when someone asks where the runs went.
"""
import os

from ..core.errors import ConfigError
from .filesystem import FileStore
from .memory import MemoryStore


def open_store(kind="memory", root=None):
    kind = (kind or "memory").lower()
    if kind == "memory":
        return MemoryStore()
    if kind in ("filesystem", "file", "disk"):
        if not root:
            raise ConfigError("store.root is required for the filesystem store")
        return FileStore(os.path.expanduser(root))
    raise ConfigError("unknown store kind %r (have: memory, filesystem)" % (kind,))
