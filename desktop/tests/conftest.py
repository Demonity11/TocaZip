import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "fake"))          # fake yt_dlp (no network)
sys.path.insert(0, os.path.dirname(AQUI))               # desktop/

import pytest  # noqa: E402

import i18n  # noqa: E402


@pytest.fixture(autouse=True)
def idioma_portugues():
    """Most assertions below are written against the Portuguese texts."""
    i18n.set_language("pt")
    yield
    i18n.set_language("pt")
