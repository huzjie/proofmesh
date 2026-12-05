# Prompts

Editable copies of the templates the engine renders.  The originals live in
`proofmesh/agents/prompts.py`; the copies here are for reading, reviewing and
diffing - they are what you show a colleague when the question is "what exactly
are you asking the model".

Regenerate them after changing a template:

```
python -m proofmesh prompts          # print to stdout
python -c "from proofmesh.agents import prompts; prompts.dump_all('prompts')"
```

Each template has the same four sections, and the order is not cosmetic:

1. **Role** - who the model is and what it may do.  Without this, a model
   defaults to answering the question instead of advancing the proof.
2. **State** - the goal, the available claims, the attempt number.  Attempt
   number matters because it tells the model whether it has already failed here.
3. **Contract** - the exact output shape.  Parsing is where real systems break,
   so the contract is stated as a schema, not as prose.
4. **Refusal** - an explicit, *allowed* way to decline.  A model with no
   sanctioned exit invents one, and the invented one looks like a proof.
