import pytest

pytest.importorskip("PySide6")
from benbird.pet.audio import looks_like_headphones, should_play  # noqa: E402


@pytest.mark.parametrize(
    ("form_factor", "name", "expected"),
    [(3, "Realtek", True), (5, "USB", True), (1, "Speakers (Realtek(R) Audio)", False),
     (None, "耳機 (AirPods Pro)", True), (1, "Galaxy Buds2", True), (None, "", False)],
)
def test_looks_like_headphones(form_factor, name, expected):
    assert looks_like_headphones(form_factor, name) is expected


@pytest.mark.parametrize(
    ("mode", "headphones", "expected"),
    [("headphones", True, True), ("headphones", False, False), ("always", False, True), ("off", True, False)],
)
def test_should_play(mode, headphones, expected):
    assert should_play(mode, headphones) is expected
