"""Command line interface.

Nine subcommands, each of which does one thing and prints what it did:

``doctor``   validate the environment before blaming the code
``plan``     show which open subgoals the frontier would pick
``run``      solve one problem and print the trajectory
``bench``    solve a bundle and print the four metrics
``sweep``    one knob across many values, to see a curve
``ablate``   remove one component at a time, to see what it was for
``report``   re-render a stored run in another format
``rules``    list the rule set the engine will accept
``prompts``  print the prompt templates, so they can be edited
``serve``    expose the same operations over HTTP

The split between ``run`` and ``bench`` is deliberate: ``run`` is for the
problem you are currently arguing with, ``bench`` is for the number you are
about to quote.  They print different things because they answer different
questions.
"""
from .main import main, COMMANDS

__all__ = ["main", "COMMANDS"]
