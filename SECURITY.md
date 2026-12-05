# Security

## What proofmesh actually does

proofmesh reads problem definitions and model output and checks them against
a fixed rule set. It does not execute model output. Specifically:

- Arithmetic in a claim is parsed with a hand-written shunting-yard evaluator
  (`proofmesh/proof/infer.py`). There is **no `eval`, no `exec`, no
  `compile` of untrusted text** anywhere in the package. If you find one,
  that is a security bug and we want the report.
- The HTTP surface (`proofmesh/serve`) binds to `127.0.0.1` by default,
  accepts only `GET` and a size-capped `POST` (`MAX_BODY = 64 KiB`), and has
  no authentication. It is a local inspection tool, not a service. Exposing
  it on a public interface is outside the supported configuration.
- The filesystem store writes under the directory you give it, using
  atomic replace. It does not follow symlinks out of that directory on
  write, and it skips files it cannot parse rather than failing the run.

## Supported configurations

| Configuration | Supported |
| --- | --- |
| Local CLI, single user | Yes |
| Local HTTP on loopback | Yes |
| Container with the shipped `deploy/Dockerfile` | Yes |
| Public HTTP endpoint | **No** — no auth, no rate limit, no TLS |
| Running as root | No — the image runs as uid 10001 on purpose |

## Reporting a vulnerability

Open a private security advisory on the repository rather than a public
issue. Include:

- the proofmesh version (`python -m proofmesh --version`),
- the smallest input that reproduces it,
- what you got and what you expected.

If the report involves the claim parser, include the exact claim text. A
claim string that causes code execution, unbounded memory growth, or a hang
is critical. A claim string that merely gets the wrong answer is a
correctness bug — still worth reporting, but please file it as a normal
issue so it gets the before/after bench treatment described in
`CONTRIBUTING.md`.

## Out of scope

- A backend that lies. `proofmesh` measures backends; a backend that reports
  fake costs or fake attempts produces a wrong report, and no code change in
  the harness can detect that in general. Write backends you trust.
- Denial of service against a deliberately misconfigured public deployment.
- Prompt injection in problem text. Problem authors are trusted by
  definition; problems are code, not user input.
