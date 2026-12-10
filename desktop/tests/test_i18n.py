import os
import re

import i18n

DESKTOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_all_languages_have_the_same_keys():
    base = set(i18n.TEXTS["en"])
    for lang, texts in i18n.TEXTS.items():
        assert set(texts) == base, f"{lang}: missing {base - set(texts)}, extra {set(texts) - base}"


def test_every_key_used_in_the_code_exists():
    usadas = set()
    for nome in ("nucleo.py", "tocazip.py"):
        codigo = open(os.path.join(DESKTOP, nome), encoding="utf-8").read()
        usadas |= set(re.findall(r'\bt\(\s*["\']([a-z0-9_.]+)["\']', codigo))
    # keys built dynamically
    usadas |= {f"q.{q}" for q in ("320", "256", "192", "128")}
    for modo in ("playlist", "single", "links"):
        usadas |= {f"mode.{modo}", *(f"mode.{modo}.{c}" for c in ("url", "hint", "button", "status"))}
    faltando = usadas - set(i18n.TEXTS["en"])
    assert not faltando, f"keys used but not defined: {sorted(faltando)}"


def test_placeholders_match_between_languages():
    campos = re.compile(r"\{(\w+)\}")
    for chave, texto_en in i18n.TEXTS["en"].items():
        for lang, texts in i18n.TEXTS.items():
            assert set(campos.findall(texts[chave])) == set(campos.findall(texto_en)), (lang, chave)


def test_language_switch_and_fallback():
    i18n.set_language("en")
    assert i18n.t("form.paste") == "Paste"
    i18n.set_language("pt")
    assert i18n.t("form.paste") == "Colar"
    i18n.set_language("xx")  # unknown -> English
    assert i18n.get_language() == "en"
    assert i18n.t("no.such.key") == "no.such.key"
