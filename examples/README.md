# Examples

Nine runnable scripts, each answering one question.  Run any of them from the
repository root:

```
python examples/01_hello_proof.py
```

None of them needs the network, an API key, or a package that is not in the
standard library.  All of them print their own output so you can read the result
without opening a JSON file.

| script | question it answers |
|---|---|
| `01_hello_proof.py` | what does one proof look like, start to finish |
| `02_custom_problem.py` | how do I add my own problem |
| `03_trace_a_run.py` | why did this run stop where it did |
| `04_skill_sweep.py` | what does the skill knob actually control |
| `05_ablation.py` | which component earns its keep |
| `06_own_backend.py` | how do I plug in a real model |
| `07_render_report.py` | how do I get these numbers into a document |
| `08_http_client.py` | how do I call this from another process |
| `09_persistence.py` | how do I keep runs around |
