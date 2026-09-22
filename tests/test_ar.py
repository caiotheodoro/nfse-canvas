import torch

from nfse_canvas.arms.ar import ARSkeletonProcessor

NL, EOS = 10, 1
# segments: pin "k1:" -> [5,6], slot width 3, pin "\n", pin "k2:" -> [7], slot width 2, pin "\n"
SEGS = [("pin", [5, 6]), ("slot", 3), ("pin", [NL]), ("pin", [7]), ("slot", 2), ("pin", [NL])]


def run(free_choices, prompt_len=4, vocab=20, steps=20):
    proc = ARSkeletonProcessor(SEGS, prompt_len=prompt_len, eos=EOS)
    ids = torch.full((1, prompt_len), 2)
    it = iter(free_choices)
    for _ in range(steps):
        scores = torch.zeros(1, vocab)
        scores[0, next(it, 3)] = 5.0  # the "model" prefers this token
        out = proc(ids, scores)
        tok = int(out.argmax())
        ids = torch.cat([ids, torch.tensor([[tok]])], dim=1)
        if tok == EOS:
            break
    return ids[0, prompt_len:].tolist()


def test_pins_forced_and_slot_ends_on_newline():
    # model emits 3 then newline inside slot 1 -> newline taken as the pinned "\n"
    gen = run([0, 0, 12, NL, 0, 13, 14, 15])
    assert gen[:2] == [5, 6]
    assert gen[2:4] == [12, NL]
    assert gen[4] == 7
    assert gen[5:7] == [13, 14] and gen[7] == NL  # slot 2 full at width 2 -> newline forced
    assert gen[-1] == EOS


def test_slot_cannot_exceed_width():
    gen = run([0, 0, 11, 11, 11, 11, 11])
    assert gen[:2] == [5, 6] and gen[2:5] == [11, 11, 11] and gen[5] == NL
