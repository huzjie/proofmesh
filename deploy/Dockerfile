# Minimal runtime image.  The project has no dependencies, so the image needs no
# package install step - only the source and a Python interpreter.
#
# The base is pinned to a minor version rather than `:latest`: an image tag that
# moves under you is a reproducibility bug in the one place reproducibility
# matters most.

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PM_RUN_MODE=verified

WORKDIR /app

# Copy only what the runtime needs.  Copying the repository wholesale drags in
# the generator scripts and the test fixtures, which is both larger and a wider
# surface than necessary.
COPY proofmesh/ ./proofmesh/
COPY configs/ ./configs/
COPY pyproject.toml README.md ./

# Non-root by default.  A benchmark harness that writes JSON should not be able
# to write anywhere else.
RUN useradd --create-home --uid 10001 proofmesh
USER proofmesh

ENTRYPOINT ["python", "-m", "proofmesh"]
CMD ["doctor", "--config", "configs/default.yaml"]
