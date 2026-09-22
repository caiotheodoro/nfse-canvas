"""Skeleton-constrained decoding for an autoregressive model (the AR arm of H2).

Same skeleton as the diffusion arm: key text is forced; a value slot is free
until the model emits the slot's terminator (the first token of the next pinned
segment, normally a newline) or reaches the slot width, after which the
terminator is forced. After the last segment, EOS is forced.
"""
from __future__ import annotations

Segment = tuple[str, object]  # ("pin", list[int]) | ("slot", int)


class ARSkeletonProcessor:
    def __init__(self, segments: list[Segment], prompt_len: int, eos: int):
        self.segments = segments
        self.prompt_len = prompt_len
        self.eos = eos

    def _next_forced(self, gen: list[int]) -> int | None:
        """Token that must come next, or None if the model is free (inside a slot)."""
        i = 0
        for k, (kind, arg) in enumerate(self.segments):
            if kind == "pin":
                for t in arg:
                    if i >= len(gen):
                        return t
                    i += 1
                continue
            stop = next((a[0] for kd, a in self.segments[k + 1:] if kd == "pin"), self.eos)
            count = 0
            while i < len(gen) and count < arg and gen[i] != stop:
                i += 1
                count += 1
            if i >= len(gen) and count < arg:
                return None
        return self.eos

    def __call__(self, input_ids, scores):
        forced = self._next_forced(input_ids[0, self.prompt_len:].tolist())
        if forced is None:
            return scores
        scores = scores.clone()
        scores[:] = float("-inf")
        scores[:, forced] = 0.0
        return scores


def skeleton_segments(fields: list[tuple[str, int]], encode) -> list[Segment]:
    segs: list[Segment] = []
    for name, width in fields:
        segs += [("pin", encode(f"{name}: ")), ("slot", width), ("pin", encode("\n"))]
    return segs
