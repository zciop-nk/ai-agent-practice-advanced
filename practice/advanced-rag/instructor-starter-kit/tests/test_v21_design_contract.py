from pathlib import Path
import re
ROOT=Path(__file__).resolve().parents[1]
def test_static_workspace_type_and_icon_contract():
    css=(ROOT/"workspace.css").read_text(encoding="utf-8")
    assert not re.search(r"(?<![\w-])font-size\s*:\s*\d+px\b",css)
    for path in ROOT.glob("*.jsx"):
        content=path.read_text(encoding="utf-8")
        for svg in re.findall(r"<svg\b[^>]*>",content):
            if 'aria-hidden="true"' in svg:
                assert "ui-icon" in svg and "strokeWidth=" not in svg,(path.name,svg)
        assert not re.search(r"style=\{\{\s*fontSize\s*:",content)
