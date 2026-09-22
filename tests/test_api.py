from PIL import Image

from nfse_canvas.arms.api import build_payload, run_one


def test_payload_has_exemplar_and_target_images():
    p = build_payload("m", Image.new("RGB", (10, 10), "white"))
    roles = [m["role"] for m in p["messages"]]
    assert roles == ["user", "assistant", "user"]
    imgs = [c for m in p["messages"] if isinstance(m["content"], list) for c in m["content"] if c["type"] == "image_url"]
    assert len(imgs) == 2 and imgs[1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert p["temperature"] == 0


def test_run_one_parses_response_and_usage():
    def fake_post(payload):
        return {"choices": [{"message": {"content": "valor_bruto: 230,00\nvalor_iss: 4,60"}}],
                "usage": {"prompt_tokens": 1000, "completion_tokens": 50}}
    rec = run_one("m", Image.new("RGB", (10, 10)), post=fake_post)
    assert rec["text"].startswith("valor_bruto") and rec["prompt_tokens"] == 1000 and rec["completion_tokens"] == 50
