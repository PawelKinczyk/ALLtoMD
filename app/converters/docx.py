"""DOCX converter — paragraphs, headings, tables to Markdown.

Handles Word track changes (w:ins/w:del) and numbered/bulleted lists
(numPr resolved against numbering.xml), including multi-level lists.
"""

from __future__ import annotations

import re

from app.models.file_item import FileItem
from app.converters.base import BaseConverter, ConvertResult

WPML = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def _to_roman(n: int) -> str:
    values = [(1000, 'M'), (900, 'CM'), (500, 'D'), (400, 'CD'), (100, 'C'),
              (90, 'XC'), (50, 'L'), (40, 'XL'), (10, 'X'), (9, 'IX'),
              (5, 'V'), (4, 'IV'), (1, 'I')]
    out = []
    for val, sym in values:
        while n >= val:
            out.append(sym)
            n -= val
    return ''.join(out)


class DocxConverter(BaseConverter):
    """Convert .docx files to Markdown."""

    def convert(self, item: FileItem) -> ConvertResult:
        try:
            from docx import Document
            from docx.oxml.table import CT_Tbl
            from docx.oxml.text.paragraph import CT_P
            from docx.table import Table
            from docx.text.paragraph import Paragraph

            doc = Document(str(item.source_path))
            lines: list[str] = []
            page_num = 1
            img_idx = 0
            self._num_state = self._parse_numbering(doc)

            for child in doc.element.body:
                if isinstance(child, CT_P):
                    para = Paragraph(child, doc)
                    for br in child.iter():
                        tag = br.tag.split('}')[-1] if '}' in br.tag else br.tag
                        if tag == 'br' and br.get(
                            '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}type'
                        ) == 'page':
                            page_num += 1
                            lines.append(f"\n---\n\n## Strona {page_num}\n")
                            break
                    md_line = self._para_to_md(para)

                    # Check if this paragraph contains an inline drawing (image)
                    has_drawing = any(
                        el.tag == f'{{{WPML}}}drawing' for el in child.iter()
                    )
                    if has_drawing:
                        placeholder = f"[IMG_IDX:{img_idx}]"
                        img_idx += 1
                        if md_line:
                            md_line = f"{md_line}\n\n{placeholder}"
                        else:
                            md_line = placeholder

                    if md_line:
                        lines.append(md_line)
                elif isinstance(child, CT_Tbl):
                    table = Table(child, doc)
                    lines.append(self._table_to_md(table))

            content = "\n\n".join(l for l in lines if l)
            return ConvertResult(content=content, ocr_used=False, pages=1)
        except Exception as e:
            return ConvertResult(
                content=f"[Błąd konwersji DOCX: {e}]", ocr_used=False, pages=1
            )

    # ------------------------------------------------------------------ #
    #  Text extraction
    # ------------------------------------------------------------------ #

    @staticmethod
    def _para_text(para) -> str:
        """Final (track-changes-resolved) text of a paragraph.

        python-docx's ``paragraph.text`` only sees ``w:r`` elements that are
        direct children of ``w:p``. Word wraps inserted runs in ``w:ins``
        (and hyperlinks in ``w:hyperlink``), so those are invisible there.
        Gather every ``w:r`` in the paragraph subtree instead, skipping
        deleted/moved-out text (``w:del``, ``w:moveFrom``, ``w:delText``).
        """
        from docx.text.run import Run

        p = para._p
        parts: list[str] = []
        for el in p.iter():
            if el.tag != f'{{{WPML}}}r':
                continue
            if el.find(f'{{{WPML}}}delText') is not None:
                continue
            anc = el.getparent()
            while anc is not None and anc is not p:
                if anc.tag in (f'{{{WPML}}}del', f'{{{WPML}}}moveFrom'):
                    break
                anc = anc.getparent()
            else:
                parts.append(Run(el, para).text)
        return ''.join(parts)

    # ------------------------------------------------------------------ #
    #  Numbering (lists)
    # ------------------------------------------------------------------ #

    @staticmethod
    def _parse_numbering(doc) -> dict | None:
        """Build {numId -> abstractNumId} and {abstractNumId -> {ilvl: lvl}}."""
        try:
            numbering = doc.part.numbering_part
        except (AttributeError, KeyError, NotImplementedError):
            return None
        if numbering is None:
            return None

        nums: dict[str, str] = {}
        abstracts: dict[str, dict[int, dict]] = {}
        el = numbering.element
        for num in el.findall(f'{{{WPML}}}num'):
            num_id = num.get(f'{{{WPML}}}numId')
            abstract = num.find(f'{{{WPML}}}abstractNumId')
            if num_id is not None and abstract is not None:
                abstracts_ref = abstract.get(f'{{{WPML}}}val')
                if abstracts_ref is not None:
                    nums[num_id] = abstracts_ref
        for abstract in el.findall(f'{{{WPML}}}abstractNum'):
            abstract_id = abstract.get(f'{{{WPML}}}abstractNumId')
            levels: dict[int, dict] = {}
            for lvl in abstract.findall(f'{{{WPML}}}lvl'):
                ilvl = int(lvl.get(f'{{{WPML}}}ilvl', '0'))
                fmt = lvl.find(f'{{{WPML}}}numFmt')
                text = lvl.find(f'{{{WPML}}}lvlText')
                start = lvl.find(f'{{{WPML}}}start')
                levels[ilvl] = {
                    'fmt': fmt.get(f'{{{WPML}}}val') if fmt is not None else 'decimal',
                    'text': text.get(f'{{{WPML}}}val') if text is not None else '',
                    'start': int(start.get(f'{{{WPML}}}val', '1')) if start is not None else 1,
                }
            if levels:
                abstracts[abstract_id] = levels
        return {'nums': nums, 'abstracts': abstracts, 'counters': {}}

    @staticmethod
    def _render_number(fmt: str, n: int) -> str:
        if fmt == 'decimal':
            return str(n)
        if fmt == 'lowerLetter':
            return chr(96 + (n - 1) % 26 + 1)
        if fmt == 'upperLetter':
            return chr(64 + (n - 1) % 26 + 1)
        if fmt == 'lowerRoman':
            return _to_roman(n).lower()
        if fmt == 'upperRoman':
            return _to_roman(n)
        if fmt == 'bullet':
            return '-'
        return str(n)

    @staticmethod
    def _find_num_pr(para):
        """numPr from paragraph pPr, or inherited from style/basedOn chain."""
        p_pr = para._p.pPr
        if p_pr is not None:
            num_pr = p_pr.find(f'{{{WPML}}}numPr')
            if num_pr is not None:
                return num_pr
        style = para.style
        while style is not None:
            s_pr = style._element.pPr
            if s_pr is not None:
                num_pr = s_pr.find(f'{{{WPML}}}numPr')
                if num_pr is not None:
                    return num_pr
            style = style.base_style
        return None

    def _list_prefix(self, para) -> tuple[str, int]:
        """Return (markdown prefix, ilvl) for a list paragraph, or ("", 0)."""
        state = self._num_state
        if not state:
            return "", 0
        num_pr = self._find_num_pr(para)
        if num_pr is None:
            return "", 0
        ilvl_el = num_pr.find(f'{{{WPML}}}ilvl')
        numid_el = num_pr.find(f'{{{WPML}}}numId')
        if numid_el is None:
            return "", 0
        num_id = numid_el.get(f'{{{WPML}}}val')
        if num_id is None:
            return "", 0
        ilvl = int(ilvl_el.get(f'{{{WPML}}}val', '0')) if ilvl_el is not None else 0

        abstract_id = state['nums'].get(num_id)
        levels = state['abstracts'].get(abstract_id) if abstract_id else None
        if not levels or ilvl not in levels:
            return "", 0

        lvl = levels[ilvl]
        counters = state['counters']
        counter = counters.get((num_id, ilvl))
        if counter is None:
            counter = lvl['start']
        # any item at this level restarts all deeper levels of this list
        for key in [k for k in counters if k[0] == num_id and k[1] > ilvl]:
            del counters[key]
        counters[(num_id, ilvl)] = counter + 1

        def current(idx: int) -> int:
            stored = counters.get((num_id, idx))
            if stored is not None:
                return stored - 1
            sub = levels.get(idx)
            return sub['start'] if sub else 1

        fmt = lvl['fmt']
        tpl = lvl['text']
        if fmt == 'bullet':
            marker = '-'
        elif '%' in tpl:
            def repl(m: re.Match) -> str:
                idx = int(m.group(1)) - 1
                if idx not in levels:
                    return m.group(0)
                return self._render_number(levels[idx]['fmt'], current(idx))
            marker = re.sub(r'%(\d)', repl, tpl).strip() or str(counter)
        else:
            suffix = '.' if fmt in ('decimal', 'lowerRoman', 'upperRoman') else ')'
            marker = f"{self._render_number(fmt, counter)}{suffix}"

        return f"{'  ' * ilvl}{marker} ", ilvl

    # ------------------------------------------------------------------ #
    #  DOCX-specific helpers
    # ------------------------------------------------------------------ #

    def _para_to_md(self, para) -> str:
        text = self._para_text(para).strip()
        if not text:
            return ""
        style = para.style.name.lower() if para.style else ""
        if "heading 1" in style:
            return f"# {text}"
        if "heading 2" in style:
            return f"## {text}"
        if "heading 3" in style:
            return f"### {text}"
        if "heading 4" in style:
            return f"#### {text}"
        prefix, _ = self._list_prefix(para)
        return f"{prefix}{text}"

    @staticmethod
    def _table_to_md(table) -> str:
        rows: list[str] = []
        for i, row in enumerate(table.rows):
            cells = [c.text.strip().replace("|", "\\|").replace("\n", " ") for c in row.cells]
            rows.append("| " + " | ".join(cells) + " |")
            if i == 0:
                rows.append("| " + " | ".join(["---"] * len(cells)) + " |")
        return "\n".join(rows)
