"""Deterministic pseudo-randomness.

``random.Random`` is fine for statistics but its internal state is opaque
across Python versions in ways that make "the run reproduced on my machine"
a lie.  This module exposes two things:

* ``fnv1a`` - a 64-bit FNV-1a hash used to derive a seed from a *label*.
  Deriving ``seed("agent:prover:node:17:attempt:2")`` instead of drawing the
  next number from a global stream means the n-th attempt at node 17 is the
  same draw no matter what else ran first.  That is what makes an ablation
  table comparable: changing the frontier policy does not reshuffle every
  coin flip downstream.
* ``Rng`` - a thin wrapper with the handful of distributions this project
  needs, all seeded from labels.
"""
import math

_MASK64 = (1 << 64) - 1
_FNV_OFFSET = 0xCBF29CE484222325
_FNV_PRIME = 0x100000001B3


def fnv1a(text):
    h = _FNV_OFFSET
    for byte in str(text).encode("utf-8"):
        h ^= byte
        h = (h * _FNV_PRIME) & _MASK64
    return h


def _mix64(x):
    """SplitMix64 finaliser - cheap avalanche for a 64-bit word."""
    x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9 & _MASK64
    x = (x ^ (x >> 27)) * 0x94D049BB133111EB & _MASK64
    return x ^ (x >> 31)


def seed_from(*parts):
    """Fold a tuple of labels into a 63-bit seed.

    The labels are hashed one at a time rather than joined into one string and
    hashed once.  Joining is subtly broken for the way this project calls it:
    ``("prover", "forall(P)", 1)`` and ``("prover", "forall(P)", 2)`` differ in
    exactly one character at the very end of the string, and FNV-1a's last
    multiply leaves that difference concentrated in the low bits.  Feeding each
    part through a fresh round - and mixing the running value between parts -
    spreads a one-character change across the whole word, so the first draw of
    consecutive attempt indices is uncorrelated.  That correlation is not
    theoretical: it made five consecutive prover attempts on the same goal all
    miss a 70% gate.
    """
    h = _FNV_OFFSET
    for part in parts:
        text = str(part).encode("utf-8")
        h = fnv1a_bytes(text, h)
        # SplitMix-style finaliser between parts: without it the hash stays
        # linear in the last part, which is exactly what we are fixing.
        h = (h ^ (h >> 30)) * 0xBF58476D1CE4E5B9 & _MASK64
        h = (h ^ (h >> 27)) * 0x94D049BB133111EB & _MASK64
        h = h ^ (h >> 31)
    return h & ((1 << 63) - 1)


def fnv1a_bytes(data, h=_FNV_OFFSET):
    for byte in data:
        h = ((h ^ byte) * _FNV_PRIME) & _MASK64
    return h


class Rng(object):
    """A tiny xorshift128+ style generator, seeded by label.

    Using our own generator (instead of ``random``) keeps streams stable
    across CPython versions - the benchmark tables in ``reports/`` are
    regenerated in CI and would otherwise drift.
    """

    def __init__(self, seed=0):
        s = int(seed) & _MASK64
        if s == 0:
            s = 0x9E3779B97F4A7C15
        self._s0 = s
        # Two independent words from one seed: xorshift128+ needs 128 bits of
        # state, and deriving the second word by a single XOR leaves the pair
        # correlated.  Running both through a finaliser decorrelates them.
        self._s1 = (_mix64(s ^ 0xD1B54A32D192ED03)) & _MASK64
        # 16 warm-up rounds, not 8: with only 8 the first output of a
        # low-entropy seed still carries visible structure, and the very first
        # draw is what every ``bernoulli`` gate reads.
        for _ in range(16):
            self._next64()

    def _next64(self):
        s1, s0 = self._s1, self._s0
        self._s0 = s0
        s1 ^= (s1 << 23) & _MASK64
        self._s1 = s1 ^ s0 ^ (s1 >> 17) ^ (s0 >> 26)
        return (self._s1 + s0) & _MASK64

    def random(self):
        """Uniform float in [0, 1)."""
        return (self._next64() >> 11) / float(1 << 53)

    def randint(self, lo, hi):
        """Inclusive integer draw."""
        if hi < lo:
            raise ValueError("hi < lo")
        span = hi - lo + 1
        return lo + int(self.random() * span)

    def choice(self, items):
        items = list(items)
        if not items:
            raise ValueError("empty sequence")
        return items[self.randint(0, len(items) - 1)]

    def shuffle(self, items):
        """In-place Fisher-Yates."""
        for i in range(len(items) - 1, 0, -1):
            j = self.randint(0, i)
            items[i], items[j] = items[j], items[i]
        return items

    def uniform(self, lo, hi):
        return lo + (hi - lo) * self.random()

    def gauss(self, mu=0.0, sigma=1.0):
        """Box-Muller, guarded against log(0)."""
        u1 = max(self.random(), 1e-12)
        u2 = self.random()
        return mu + sigma * math.sqrt(-2.0 * math.log(u1)) * math.cos(2 * math.pi * u2)

    def bernoulli(self, p):
        return self.random() < p

    def sample(self, items, k):
        items = list(items)
        k = min(k, len(items))
        self.shuffle(items)
        return items[:k]


def rng_for(*parts):
    return Rng(seed_from(*parts))
