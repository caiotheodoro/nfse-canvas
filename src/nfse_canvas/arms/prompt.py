"""Prompt shared by every model arm: instruction, field glossary, one synthetic exemplar.

The exemplar is synthetic (seed EXEMPLAR_SEED, generic layout) so no real note
appears in any prompt and the prompt is identical across folds (PREREG A7).
"""
from __future__ import annotations

from nfse_canvas.canvas import FIELDS, KIND
from nfse_canvas.oracle import FEDERAL

EXEMPLAR_SEED = 999
EXEMPLAR_PNG = __import__('pathlib').Path(__file__).with_name('exemplar.png')

GLOSSARY = {
    "prestador_doc": "CNPJ/CPF do prestador do serviço",
    "tomador_doc": "CNPJ/CPF do tomador do serviço",
    "valor_bruto": "valor total/bruto dos serviços",
    "itens_total": "soma dos totais dos itens de serviço",
    "deducoes": "valor total das deduções",
    "desconto_incondicionado": "desconto incondicionado",
    "desconto_condicionado": "desconto condicionado",
    "base_calculo": "base de cálculo do ISS",
    "aliquota_iss": "alíquota do ISS em %",
    "valor_iss": "valor do ISS",
    "iss_retido": "o ISS foi retido pelo tomador? sim/nao",
    **{f"rate_{t}": f"alíquota de retenção de {t.upper()} em %" for t in FEDERAL},
    **{f"ret_{t}": f"valor retido de {t.upper()}" for t in FEDERAL},
    "outras_retencoes": "outras retenções",
    "valor_liquido": "valor líquido da nota (a pagar)",
}

INSTRUCTION = (
    "Extraia os campos desta NFS-e (nota fiscal de serviço eletrônica) a partir da imagem.\n"
    "Responda uma linha por campo, exatamente no formato `campo: valor`, na ordem abaixo.\n"
    "Valores monetários e percentuais como aparecem na nota (ex.: 1.234,56). "
    "CNPJ/CPF com todos os dígitos. Se o campo não aparecer na nota, escreva null.\n"
    "Campos:\n" + "\n".join(f"- {name}: {GLOSSARY[name]}" for name, _, _ in FIELDS)
)


def _br(num: str) -> str:
    return num.replace(",", "X").replace(".", ",").replace("X", ".")


def answer_lines(values: dict) -> str:
    def fmt(name, v):
        if v is None:
            return "null"
        if KIND[name] == "bool":
            return "sim" if v else "nao"
        if KIND[name] == "doc":
            return v
        return _br(f"{v:,.2f}") if KIND[name] == "money" else _br(str(v))
    return "\n".join(f"{name}: {fmt(name, values.get(name))}" for name, _, _ in FIELDS)


def exemplar():
    """(PIL image, answer text) for the synthetic few-shot exemplar."""
    from nfse_canvas.synth import generate

    s = generate(seed=EXEMPLAR_SEED)
    n = s.note
    vals = {
        "prestador_doc": n.prestador_doc, "tomador_doc": n.tomador_doc, "valor_bruto": n.valor_bruto,
        "itens_total": sum((i.total for i in n.items), n.valor_bruto * 0), "deducoes": n.deducoes,
        "desconto_incondicionado": n.desconto_incondicionado, "desconto_condicionado": n.desconto_condicionado,
        "base_calculo": n.base_calculo, "aliquota_iss": n.aliquota_iss, "valor_iss": n.valor_iss,
        "iss_retido": n.iss_retido, **{f"rate_{t}": n.rates[t] for t in FEDERAL},
        **{f"ret_{t}": n.retencoes[t] for t in FEDERAL}, "outras_retencoes": n.outras_retencoes,
        "valor_liquido": n.valor_liquido,
    }
    from PIL import Image

    # Rendered once on the author's machine and shipped, so every arm sees identical pixels
    # (a container without the macOS font would otherwise render a different image).
    return Image.open(EXEMPLAR_PNG).convert("RGB"), answer_lines(vals)


def messages(target_image, with_exemplar: bool = True) -> list[dict]:
    msgs = []
    if with_exemplar:
        ex_img, ex_ans = exemplar()
        msgs += [{"role": "user", "content": [{"type": "image", "image": ex_img},
                                               {"type": "text", "text": INSTRUCTION}]},
                 {"role": "assistant", "content": [{"type": "text", "text": ex_ans}]}]
    msgs.append({"role": "user", "content": [{"type": "image", "image": target_image},
                                             {"type": "text", "text": INSTRUCTION}]})
    return msgs
