"""DOCX converter tests — lists (numPr) and track changes (w:ins/w:del).

Regression tests for issue #8: list content losing bullets/numbering and
review-mode documents losing inserted text.
"""

import zipfile

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from app.models.file_item import FileItem, FileType
from app.converters.docx import DocxConverter


def _convert(path) -> str:
    item = FileItem(str(path), FileType.DOCX)
    result = DocxConverter().convert(item)
    assert not result.content.startswith("[Błąd konwersji"), result.content
    return result.content


def _inject_multilevel_numbering(path):
    """Add multi-level numbering (numId 100 bullet, 101 decimal) to saved docx.

    The python-docx default template numbering only defines ilvl 0, so real
    Word multi-level structure (same numId, ilvl 1+) needs its own levels.
    """
    extra = """
    <w:abstractNum w:abstractNumId="100">
      <w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="&#61623;"/></w:lvl>
      <w:lvl w:ilvl="1"><w:start w:val="1"/><w:numFmt w:val="bullet"/><w:lvlText w:val="o"/></w:lvl>
    </w:abstractNum>
    <w:abstractNum w:abstractNumId="101">
      <w:lvl w:ilvl="0"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/></w:lvl>
      <w:lvl w:ilvl="1"><w:start w:val="1"/><w:numFmt w:val="decimal"/><w:lvlText w:val="%2."/></w:lvl>
    </w:abstractNum>
    <w:num w:numId="100"><w:abstractNumId w:val="100"/></w:num>
    <w:num w:numId="101"><w:abstractNumId w:val="101"/></w:num>
    """
    with zipfile.ZipFile(path, "r") as zin:
        entries = {name: zin.read(name) for name in zin.namelist()}
    numbering = entries["word/numbering.xml"].decode("utf-8")
    assert "</w:numbering>" in numbering
    numbering = numbering.replace("</w:numbering>", extra + "</w:numbering>")
    entries["word/numbering.xml"] = numbering.encode("utf-8")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zout:
        for name, data in entries.items():
            zout.writestr(name, data)


def _set_num_pr(paragraph, num_id: int, ilvl: int):
    """Direct paragraph-level numPr (what Word writes for real list items)."""
    p_pr = paragraph._p.get_or_add_pPr()
    num_pr = OxmlElement("w:numPr")
    ilvl_el = OxmlElement("w:ilvl")
    ilvl_el.set(qn("w:val"), str(ilvl))
    num_id_el = OxmlElement("w:numId")
    num_id_el.set(qn("w:val"), str(num_id))
    num_pr.append(ilvl_el)
    num_pr.append(num_id_el)
    p_pr.append(num_pr)


def _track_change_paragraph(doc, parts):
    """Build paragraph from list of ('text'|'ins'|'del', string) parts."""
    p = doc.add_paragraph()
    for i, (kind, text) in enumerate(parts):
        if kind == "text":
            p.add_run(text)
        elif kind == "ins":
            ins = OxmlElement("w:ins")
            ins.set(qn("w:id"), str(i))
            ins.set(qn("w:author"), "tester")
            ins.set(qn("w:date"), "2026-01-01T00:00:00Z")
            r = OxmlElement("w:r")
            t = OxmlElement("w:t")
            t.text = text
            r.append(t)
            ins.append(r)
            p._p.append(ins)
        elif kind == "del":
            d = OxmlElement("w:del")
            d.set(qn("w:id"), str(i))
            d.set(qn("w:author"), "tester")
            d.set(qn("w:date"), "2026-01-01T00:00:00Z")
            r = OxmlElement("w:r")
            t = OxmlElement("w:delText")
            t.text = text
            r.append(t)
            d.append(r)
            p._p.append(d)
    return p


class TestDocxLists:
    def test_bullets_and_numbers(self, tmp_path):
        doc = Document()
        doc.add_paragraph("first", style="List Bullet")
        doc.add_paragraph("second", style="List Bullet")
        doc.add_paragraph("one", style="List Number")
        doc.add_paragraph("two", style="List Number")
        path = tmp_path / "lists.docx"
        doc.save(str(path))

        content = _convert(path)
        assert "- first" in content
        assert "- second" in content
        assert "1. one" in content
        assert "2. two" in content

    def test_multilevel_indent(self, tmp_path):
        # same numId, ilvl 0/1 — Word's real multi-level structure
        doc = Document()
        parent = doc.add_paragraph("parent")
        _set_num_pr(parent, 100, 0)
        child = doc.add_paragraph("child")
        _set_num_pr(child, 100, 1)
        path = tmp_path / "multilevel.docx"
        doc.save(str(path))
        _inject_multilevel_numbering(path)

        content = _convert(path)
        assert "- parent" in content
        assert "  - child" in content

    def test_numbering_restarts_after_top_level_item(self, tmp_path):
        doc = Document()
        one = doc.add_paragraph("one")
        _set_num_pr(one, 101, 0)
        sub = doc.add_paragraph("sub")
        _set_num_pr(sub, 101, 1)
        two = doc.add_paragraph("two")
        _set_num_pr(two, 101, 0)
        sub2 = doc.add_paragraph("sub2")
        _set_num_pr(sub2, 101, 1)
        path = tmp_path / "restart.docx"
        doc.save(str(path))
        _inject_multilevel_numbering(path)

        content = _convert(path)
        assert "1. one" in content
        assert "2. two" in content
        # sub-items number independently and restart after a new top item
        assert "  1. sub\n" in content
        assert "  1. sub2" in content
        assert "  2. sub2" not in content


class TestDocxTrackChanges:
    def test_inserted_text_included_deleted_excluded(self, tmp_path):
        doc = Document()
        _track_change_paragraph(doc, [("text", "widoczne "), ("ins", "wstawione ")])
        _track_change_paragraph(doc, [("text", "zostaje "), ("del", "usunięte")])
        _track_change_paragraph(doc, [("ins", "całość wstawiona")])
        _track_change_paragraph(doc, [("del", "całość usunięta")])
        path = tmp_path / "review.docx"
        doc.save(str(path))

        content = _convert(path)
        assert "widoczne wstawione" in content
        assert "zostaje" in content
        assert "usunięte" not in content
        assert "całość wstawiona" in content
        assert "całość usunięta" not in content

    def test_hyperlink_text_included(self, tmp_path):
        doc = Document()
        p = doc.add_paragraph()
        p.add_run("link: ")
        h = OxmlElement("w:hyperlink")
        r = OxmlElement("w:r")
        t = OxmlElement("w:t")
        t.text = "przykład"
        r.append(t)
        h.append(r)
        p._p.append(h)
        path = tmp_path / "hyperlink.docx"
        doc.save(str(path))

        content = _convert(path)
        assert "link: przykład" in content
