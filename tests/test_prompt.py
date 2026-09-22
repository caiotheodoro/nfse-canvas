from nfse_canvas.arms.prompt import exemplar, messages
from nfse_canvas.canvas import FIELDS, parse_free
from nfse_canvas.synth import generate


def test_exemplar_answer_roundtrips_through_parser():
    _, ans = exemplar()
    got = parse_free(ans)
    n = generate(seed=999).note
    assert set(got) == {f for f, _, _ in FIELDS}
    assert got["valor_bruto"] == n.valor_bruto and got["valor_liquido"] == n.valor_liquido
    assert got["prestador_doc"] == n.prestador_doc and got["iss_retido"] is n.iss_retido


def test_messages_shape_few_shot():
    msgs = messages(target_image=None)
    assert [m["role"] for m in msgs] == ["user", "assistant", "user"]


def test_exemplar_image_is_the_shipped_render():
    from nfse_canvas.synth import generate, render
    img, _ = exemplar()
    assert list(img.getdata()) == list(render(generate(seed=999)).getdata())
