"""A tiny HTTP surface over the same operations the CLI exposes.

Standard library only - ``http.server`` and ``json``.  That is not laziness:
the project's contract is "clone it, run it, no installs", and a web framework
would break that contract for a service whose entire job is to answer four
endpoints for a single user on localhost.
"""
from .server import Handler, serve_forever, make_server

__all__ = ["Handler", "serve_forever", "make_server"]
