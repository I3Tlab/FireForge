import pytest

from fireforge.nodelib.palette import add_to_pallete, clear_pallete_section


pytestmark = pytest.mark.core


def test_add_updates_labels_without_duplicates_and_preserves_other_sections():
    node = type("RenamedNode", (), {})
    palette = {"Custom": [{"label": "OldName", "u": "custom"}], "Other": []}
    assert add_to_pallete({"Custom": ["custom", "custom"]},
                          registry={"custom": node}, pallete=palette) is palette
    assert palette == {"Custom": [{"label": "RenamedNode", "u": "custom"}], "Other": []}


def test_add_validates_all_sections_before_mutating():
    palette = {"Existing": []}
    with pytest.raises(ValueError, match="unregistered node"):
        add_to_pallete({"Custom": ["valid"], "Other": ["missing"]},
                       registry={"valid": type("Valid", (), {})}, pallete=palette)
    assert palette == {"Existing": []}


def test_clear_preserves_section_order_and_other_entries():
    palette = {"First": [{"label": "Node", "u": "node"}], "Second": []}
    assert clear_pallete_section("First", pallete=palette) is palette
    assert list(palette) == ["First", "Second"]
    assert palette == {"First": [], "Second": []}
