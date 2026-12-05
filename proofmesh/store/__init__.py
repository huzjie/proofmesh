"""Persistence: runs, trajectories and reports, on disk or in memory.

The interface is deliberately tiny - ``put``, ``get``, ``list``, ``delete`` -
because the two implementations (a dict and a directory of JSON files) should
be obviously interchangeable.  Anything that needs a real database is out of
scope for a tool whose whole selling point is "no dependencies".
"""
from .base import Store, Record
from .memory import MemoryStore
from .filesystem import FileStore
from .factory import open_store

__all__ = ["Store", "Record", "MemoryStore", "FileStore", "open_store"]
