from decimal import Decimal as D

import pytest

from nfse_canvas.canvas import (FIELDS, PinProcessor, Skeleton, fields_to_note, parse_free,
                                parse_value)

ENC = lambda s: [ord(c) % 250 + 3 for c in s]  # toy tokenizer: one token per char


def test_skeleton_layout_and_slots():
    sk = Skeleton.build([("a", 3), ("bb", 2)], ENC, eos=1, pad=0, canvas_length=32)
    # "a: " + 3 slot + "\n" + "bb: " + 2 slot + "\n" + eos, padded to one canvas
    assert len(sk.tokens) == 32
    assert sk.slots == {"a": [3, 4, 5], "bb": [11, 12]}
    assert sk.tokens[3] == -1 and sk.tokens[6] == ENC("\n")[0]
    assert sk.tokens[14] == 1 and set(sk.tokens[15:]) == {0}


def test_pinned_positions_exclude_slots():
    sk = Skeleton.build([("a", 3)], ENC, eos=1, pad=0, canvas_length=16)
    pos, tok = sk.pinned(canvas_idx=0)
    assert 3 not in pos.tolist() and 0 in pos.tolist()
    assert len(pos) == 16 - 3


@pytest.fixture(scope="module")
def tiny():
    import torch
    from transformers import DiffusionGemmaConfig, DiffusionGemmaForBlockDiffusion, Gemma4VisionConfig
    from transformers.models.diffusion_gemma.configuration_diffusion_gemma import DiffusionGemmaTextConfig
    tc = DiffusionGemmaTextConfig(vocab_size=512, hidden_size=64, intermediate_size=128, num_hidden_layers=2,
                                  num_attention_heads=2, num_key_value_heads=1, head_dim=32, sliding_window=64,
                                  num_experts=4, top_k_experts=2, moe_intermediate_size=32,
                                  max_position_embeddings=2048)
    vc = Gemma4VisionConfig(hidden_size=32, intermediate_size=64, num_hidden_layers=1,
                            num_attention_heads=2, num_key_value_heads=1, head_dim=16)
    torch.manual_seed(0)
    return DiffusionGemmaForBlockDiffusion(DiffusionGemmaConfig(text_config=tc, vision_config=vc,
                                                                canvas_length=32)).eval()


def test_pinned_tokens_survive_real_sampler_across_canvases(tiny):
    from transformers import LogitsProcessorList
    import torch
    sk = Skeleton.build([("valor", 6), ("iss", 5), ("doc", 20)], ENC, eos=1, pad=0, canvas_length=32)
    assert len(sk.tokens) == 64  # spans two canvases
    prompt = torch.randint(3, 400, (1, 10))
    proc = PinProcessor(sk, prompt_len=10)
    out = tiny.generate(input_ids=prompt, max_new_tokens=len(sk.tokens), max_denoising_steps=6,
                        logits_processor=LogitsProcessorList([proc]), decoder_input_ids=sk.initial_canvas(512),
                        return_dict_in_generate=True)
    gen = out.sequences[0, 10:].tolist()
    for i, t in enumerate(sk.tokens[:len(gen)]):
        if t != -1:
            assert gen[i] == t, (i, gen[i], t)
    assert set(proc.entropy) == {0, 1}
    ent = torch.cat([proc.entropy[0], proc.entropy[1]])
    pinned = torch.tensor([t != -1 for t in sk.tokens])
    assert torch.all(ent[pinned] < 1e-4) and torch.all(ent[~pinned] > 0)


@pytest.mark.parametrize("raw,kind,want", [
    (" R$ 1.234,56   ", "money", D("1234.56")), ("230.00 ", "money", D("230.00")),
    ("2,0000%", "rate", D("2.0000")), ("null", "money", None), (" 11.222.333/0001-81", "doc", "11222333000181"),
    ("Sim", "bool", True), ("não ", "bool", False), ("garbage", "money", None)])
def test_parse_value(raw, kind, want):
    assert parse_value(raw, kind) == want


def test_parse_free_reads_key_value_lines():
    text = "valor_bruto: 230,00\nvalor_iss: 4,60\nlixo\niss_retido: nao\n"
    got = parse_free(text)
    assert got["valor_bruto"] == D("230.00") and got["valor_iss"] == D("4.60") and got["iss_retido"] is False


def test_fields_to_note_builds_oracle_note():
    vals = {f: None for f, _, _ in FIELDS}
    vals.update(valor_bruto=D("230.00"), itens_total=D("230.00"), rate_pis=D("0.65"), ret_pis=D("1.50"))
    n = fields_to_note(vals)
    assert n.valor_bruto == D("230.00") and n.items[0].total == D("230.00")
    assert n.rates == {"pis": D("0.65")} and n.retencoes == {"pis": D("1.50")}
