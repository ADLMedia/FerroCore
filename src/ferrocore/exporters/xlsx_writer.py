"""Dependency-free ECMA-376 OpenXML (.xlsx) workbook writer using zipfile + xml."""

from __future__ import annotations

import math
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union
from xml.sax.saxutils import escape

CellValue = Union[str, int, float, None]


def col_letter(col_idx: int) -> str:
    """Convert 1-based column index to Excel column letters (1 -> A, 27 -> AA)."""
    if col_idx < 1:
        raise ValueError(f"Column index must be >= 1, got {col_idx}")
    letters: list[str] = []
    n = col_idx
    while n > 0:
        n, rem = divmod(n - 1, 26)
        letters.append(chr(65 + rem))
    return "".join(reversed(letters))


def cell_ref(row_idx: int, col_idx: int) -> str:
    """Convert 1-based (row, col) to Excel A1 address."""
    return f"{col_letter(col_idx)}{row_idx}"


def _xml_attr(val: str) -> str:
    return escape(val, {'"': "&quot;", "'": "&apos;"})


@dataclass
class _CellData:
    value: CellValue
    style: str = "txt"
    formula: Optional[str] = None


@dataclass
class _MergeRange:
    r1: int
    c1: int
    r2: int
    c2: int

    def to_ref(self) -> str:
        return f"{cell_ref(self.r1, self.c1)}:{cell_ref(self.r2, self.c2)}"


# Ordered style palette mapped 1-to-1 to xl/styles.xml cellXfs indices
STYLE_IDS: dict[str, int] = {
    "default": 0,
    "banner": 1,
    "section_hdr": 2,
    "info_lbl": 3,
    "info_val": 4,
    "kpi_lbl": 5,
    "kpi_val": 6,
    "kpi_num_1": 7,
    "head": 8,
    "txt": 9,
    "txt_alt": 10,
    "txt_bold": 11,
    "txt_bold_alt": 12,
    "txt_center": 13,
    "txt_center_alt": 14,
    "txt_muted": 15,
    "dash_center": 16,
    "dash_center_alt": 17,
    "num_1": 18,
    "num_1_alt": 19,
    "num_1_bold": 20,
    "num_1_bold_alt": 21,
    "num_2": 22,
    "num_2_alt": 23,
    "int": 24,
    "int_alt": 25,
    "int_center": 26,
    "int_center_alt": 27,
    "input_num_1": 28,
    "input_num_2": 29,
    "total_txt": 30,
    "total_num_1": 31,
    "total_num_2": 32,
    "total_int": 33,
    "total_int_center": 34,
    "badge_ok": 35,
    "subrow_txt": 36,
    "subrow_center": 37,
    "subrow_int": 38,
    "subrow_num_2": 39,
    "badge_warn": 40,
    "subtot_txt": 41,
    "subtot_center": 42,
    "subtot_int": 43,
    "subtot_num_1": 44,
}


class WorksheetWriter:
    """Represents a single worksheet inside an OpenXML workbook."""

    def __init__(self, name: str) -> None:
        self.name = self._sanitize_sheet_name(name)
        self.rows: dict[int, dict[int, _CellData]] = {}
        self.row_heights: dict[int, float] = {}
        self.col_widths: dict[int, float] = {}
        self.merges: list[_MergeRange] = []
        self.freeze_row: int = 0
        self.freeze_col: int = 0
        self.auto_filter_ref: Optional[str] = None
        self.landscape: bool = True
        self.fit_to_width: int = 1
        self.fit_to_height: int = 0

    @staticmethod
    def _sanitize_sheet_name(name: str) -> str:
        cleaned = name.strip()
        for ch in ("\\", "/", "?", "*", "[", "]", ":"):
            cleaned = cleaned.replace(ch, "_")
        return (cleaned or "Sheet")[:31]

    def set_cell(
        self,
        row: int,
        col: int,
        value: CellValue = None,
        style: str = "txt",
        formula: Optional[str] = None,
    ) -> None:
        """Write a value (and optional cached formula without leading '=') at (row, col)."""
        if style not in STYLE_IDS:
            raise ValueError(f"Unknown style '{style}'")
        clean_formula = None
        if formula:
            clean_formula = formula[1:] if formula.startswith("=") else formula
        row_map = self.rows.setdefault(row, {})
        row_map[col] = _CellData(value=value, style=style, formula=clean_formula)

    def fill_range_style(self, r1: int, c1: int, r2: int, c2: int, style: str) -> None:
        """Apply a style to empty cells in a merged range so borders/fills draw cleanly."""
        for r in range(r1, r2 + 1):
            row_map = self.rows.setdefault(r, {})
            for c in range(c1, c2 + 1):
                if c not in row_map:
                    row_map[c] = _CellData(value=None, style=style, formula=None)

    def set_row_height(self, row: int, height: float) -> None:
        self.row_heights[row] = float(height)

    def set_col_width(self, col: int, width: float, *, force: bool = False) -> None:
        prev = self.col_widths.get(col, 0.0)
        clamped = min(65.0, max(5.0, float(width)))
        if force or clamped > prev:
            self.col_widths[col] = clamped

    def auto_fit_columns(self, min_width: float = 8.0, padding: float = 3.0) -> None:
        """Compute sensible column widths from stored non-merged cell contents."""
        merged_multi_col: set[tuple[int, int]] = set()
        for m in self.merges:
            if m.c2 > m.c1:
                for r in range(m.r1, m.r2 + 1):
                    for c in range(m.c1, m.c2 + 1):
                        merged_multi_col.add((r, c))

        for r_idx, cols in self.rows.items():
            for c_idx, cell in cols.items():
                if (r_idx, c_idx) in merged_multi_col:
                    continue
                txt = ""
                if isinstance(cell.value, str):
                    txt = cell.value
                elif isinstance(cell.value, (int, float)):
                    txt = f"{cell.value:,.2f}"
                if not txt:
                    continue
                max_line = max((len(line) for line in txt.splitlines()), default=0)
                est = max(min_width, max_line + padding)
                self.set_col_width(c_idx, est)

    def merge_cells(self, r1: int, c1: int, r2: int, c2: int) -> None:
        if r2 < r1 or c2 < c1 or (r1 == r2 and c1 == c2):
            return
        self.merges.append(_MergeRange(r1, c1, r2, c2))

    def set_freeze_panes(self, row: int = 0, col: int = 0) -> None:
        self.freeze_row = max(0, row)
        self.freeze_col = max(0, col)

    def set_auto_filter(self, r1: int, c1: int, r2: int, c2: int) -> None:
        self.auto_filter_ref = f"{cell_ref(r1, c1)}:{cell_ref(r2, c2)}"

    def to_xml(self, shared_strings: _SharedStringTable) -> str:
        """Serialize worksheet into strictly ordered ECMA-376 worksheet XML."""
        parts: list[str] = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">',
        ]

        # 1. sheetPr (MUST precede sheetViews per ECMA-376)
        parts.append('<sheetPr><pageSetUpPr fitToPage="1"/></sheetPr>')

        # 2. sheetViews
        if self.freeze_row > 0 or self.freeze_col > 0:
            x_attr = f' xSplit="{self.freeze_col}"' if self.freeze_col > 0 else ""
            y_attr = f' ySplit="{self.freeze_row}"' if self.freeze_row > 0 else ""
            top_left = cell_ref(self.freeze_row + 1, self.freeze_col + 1)
            if self.freeze_row > 0 and self.freeze_col > 0:
                pane_name = "bottomRight"
            elif self.freeze_row > 0:
                pane_name = "bottomLeft"
            else:
                pane_name = "topRight"
            parts.append(
                '<sheetViews><sheetView workbookViewId="0">'
                f'<pane{x_attr}{y_attr} topLeftCell="{top_left}" '
                f'activePane="{pane_name}" state="frozen"/>'
                "</sheetView></sheetViews>"
            )
        else:
            parts.append('<sheetViews><sheetView workbookViewId="0"/></sheetViews>')

        # 3. sheetFormatPr
        parts.append('<sheetFormatPr defaultRowHeight="21"/>')

        # 4. cols
        if self.col_widths:
            parts.append("<cols>")
            for c_idx in sorted(self.col_widths.keys()):
                w = self.col_widths[c_idx]
                parts.append(
                    f'<col min="{c_idx}" max="{c_idx}" width="{w:.2f}" customWidth="1"/>'
                )
            parts.append("</cols>")

        # 5. sheetData
        parts.append("<sheetData>")
        for r_idx in sorted(self.rows.keys()):
            cols = self.rows[r_idx]
            ht = self.row_heights.get(r_idx)
            ht_attr = f' ht="{ht:.1f}" customHeight="1"' if ht is not None else ""
            parts.append(f'<row r="{r_idx}"{ht_attr}>')
            for c_idx in sorted(cols.keys()):
                cell = cols[c_idx]
                addr = cell_ref(r_idx, c_idx)
                s_id = STYLE_IDS[cell.style]
                if cell.formula is not None:
                    f_xml = escape(cell.formula)
                    if isinstance(cell.value, (int, float)) and math.isfinite(float(cell.value)):
                        parts.append(
                            f'<c r="{addr}" s="{s_id}"><f>{f_xml}</f><v>{cell.value}</v></c>'
                        )
                    else:
                        parts.append(f'<c r="{addr}" s="{s_id}"><f>{f_xml}</f></c>')
                elif isinstance(cell.value, str):
                    sst_idx = shared_strings.add(cell.value)
                    parts.append(f'<c r="{addr}" s="{s_id}" t="s"><v>{sst_idx}</v></c>')
                elif isinstance(cell.value, bool):
                    parts.append(
                        f'<c r="{addr}" s="{s_id}" t="b"><v>{1 if cell.value else 0}</v></c>'
                    )
                elif isinstance(cell.value, (int, float)) and math.isfinite(float(cell.value)):
                    parts.append(f'<c r="{addr}" s="{s_id}"><v>{cell.value}</v></c>')
                else:
                    parts.append(f'<c r="{addr}" s="{s_id}"/>')
            parts.append("</row>")
        parts.append("</sheetData>")

        # 6. autoFilter (MUST precede mergeCells)
        if self.auto_filter_ref:
            parts.append(f'<autoFilter ref="{_xml_attr(self.auto_filter_ref)}"/>')

        # 7. mergeCells
        if self.merges:
            parts.append(f'<mergeCells count="{len(self.merges)}">')
            for m in self.merges:
                parts.append(f'<mergeCell ref="{m.to_ref()}"/>')
            parts.append("</mergeCells>")

        # 8. pageMargins & pageSetup
        parts.append(
            '<pageMargins left="0.35" right="0.35" top="0.45" bottom="0.45" header="0.25" footer="0.25"/>'
        )
        orient = "landscape" if self.landscape else "portrait"
        parts.append(
            f'<pageSetup paperSize="9" orientation="{orient}" '
            f'fitToWidth="{self.fit_to_width}" fitToHeight="{self.fit_to_height}"/>'
        )
        parts.append("</worksheet>")
        return "".join(parts)


class _SharedStringTable:
    """Deduplicating shared strings table for xl/sharedStrings.xml."""

    def __init__(self) -> None:
        self._items: list[str] = []
        self._index: dict[str, int] = {}
        self.total_refs: int = 0

    def add(self, text: str) -> int:
        self.total_refs += 1
        idx = self._index.get(text)
        if idx is None:
            idx = len(self._items)
            self._items.append(text)
            self._index[text] = idx
        return idx

    def to_xml(self) -> str:
        parts = [
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
            f'<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            f'count="{self.total_refs}" uniqueCount="{len(self._items)}">',
        ]
        for s in self._items:
            escaped = escape(s)
            if s != s.strip() or "\n" in s:
                parts.append(f'<si><t xml:space="preserve">{escaped}</t></si>')
            else:
                parts.append(f"<si><t>{escaped}</t></si>")
        parts.append("</sst>")
        return "".join(parts)


class WorkbookWriter:
    """Multi-sheet OpenXML .xlsx generator with executive steel-proposal styles."""

    def __init__(self) -> None:
        self.sheets: list[WorksheetWriter] = []

    def add_sheet(self, name: str) -> WorksheetWriter:
        ws = WorksheetWriter(name)
        self.sheets.append(ws)
        return ws

    def save(self, path: str | Path) -> Path:
        if not self.sheets:
            raise ValueError("Workbook must contain at least one worksheet")
        out_path = Path(path)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        sst = _SharedStringTable()

        sheet_xmls = [ws.to_xml(sst) for ws in self.sheets]

        with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("[Content_Types].xml", self._content_types_xml())
            zf.writestr("_rels/.rels", self._root_rels_xml())
            zf.writestr("xl/workbook.xml", self._workbook_xml())
            zf.writestr("xl/_rels/workbook.xml.rels", self._workbook_rels_xml())
            zf.writestr("xl/styles.xml", self._styles_xml())
            zf.writestr("xl/sharedStrings.xml", sst.to_xml())
            for idx, xml_txt in enumerate(sheet_xmls, start=1):
                zf.writestr(f"xl/worksheets/sheet{idx}.xml", xml_txt)
        return out_path

    def _content_types_xml(self) -> str:
        overrides = [
            '<Override PartName="/xl/workbook.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
            '<Override PartName="/xl/styles.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
            '<Override PartName="/xl/sharedStrings.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>',
        ]
        for idx in range(1, len(self.sheets) + 1):
            overrides.append(
                f'<Override PartName="/xl/worksheets/sheet{idx}.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            )
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            + "".join(overrides)
            + "</Types>"
        )

    @staticmethod
    def _root_rels_xml() -> str:
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
            'Target="xl/workbook.xml"/>'
            "</Relationships>"
        )

    def _workbook_xml(self) -> str:
        sheet_tags = "".join(
            f'<sheet name="{_xml_attr(ws.name)}" sheetId="{idx}" r:id="rId{idx}"/>'
            for idx, ws in enumerate(self.sheets, start=1)
        )
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            f"<sheets>{sheet_tags}</sheets>"
            '<calcPr calcId="191029" fullCalcOnLoad="1"/>'
            "</workbook>"
        )

    def _workbook_rels_xml(self) -> str:
        rels = []
        n = len(self.sheets)
        for idx in range(1, n + 1):
            rels.append(
                f'<Relationship Id="rId{idx}" '
                'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
                f'Target="worksheets/sheet{idx}.xml"/>'
            )
        rels.append(
            f'<Relationship Id="rId{n + 1}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
            'Target="styles.xml"/>'
        )
        rels.append(
            f'<Relationship Id="rId{n + 2}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" '
            'Target="sharedStrings.xml"/>'
        )
        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(rels)
            + "</Relationships>"
        )

    @staticmethod
    def _styles_xml() -> str:
        # Strict child order: numFmts -> fonts -> fills -> borders -> cellStyleXfs -> cellXfs -> cellStyles
        num_fmts = (
            '<numFmts count="3">'
            '<numFmt numFmtId="164" formatCode="#,##0.0"/>'
            '<numFmt numFmtId="165" formatCode="#,##0.00"/>'
            '<numFmt numFmtId="166" formatCode="#,##0"/>'
            "</numFmts>"
        )
        fonts = (
            '<fonts count="10">'
            '<font><sz val="10"/><color rgb="FF1E293B"/><name val="Calibri"/></font>'         # 0: regular slate-dark
            '<font><b/><sz val="14"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'      # 1: banner white bold
            '<font><b/><sz val="11"/><color rgb="FF1B365D"/><name val="Calibri"/></font>'      # 2: section header navy
            '<font><b/><sz val="9"/><color rgb="FF475569"/><name val="Calibri"/></font>'       # 3: kpi/info label muted bold
            '<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>'      # 4: table header white bold
            '<font><b/><sz val="10"/><color rgb="FF0F172A"/><name val="Calibri"/></font>'      # 5: bold dark
            '<font><b/><sz val="12"/><color rgb="FF0F172A"/><name val="Calibri"/></font>'      # 6: kpi value large bold
            '<font><sz val="9"/><color rgb="FF64748B"/><name val="Calibri"/></font>'           # 7: muted gray
            '<font><b/><sz val="10"/><color rgb="FF1B365D"/><name val="Calibri"/></font>'      # 8: navy bold (totals)
            '<font><sz val="9"/><color rgb="FF94A3B8"/><name val="Calibri"/></font>'           # 9: soft dash gray
            "</fonts>"
        )
        fills = (
            '<fills count="10">'
            '<fill><patternFill patternType="none"/></fill>'                                   # 0
            '<fill><patternFill patternType="gray125"/></fill>'                                # 1
            '<fill><patternFill patternType="solid"><fgColor rgb="FF1B365D"/></patternFill></fill>'  # 2: deep executive navy
            '<fill><patternFill patternType="solid"><fgColor rgb="FFFFFFFF"/></patternFill></fill>'  # 3: crisp white
            '<fill><patternFill patternType="solid"><fgColor rgb="FFF8FAFC"/></patternFill></fill>'  # 4: subtle zebra tint
            '<fill><patternFill patternType="solid"><fgColor rgb="FFF1F5F9"/></patternFill></fill>'  # 5: soft cool gray (info/kpi lbl)
            '<fill><patternFill patternType="solid"><fgColor rgb="FFE2E8F0"/></patternFill></fill>'  # 6: total row slate
            '<fill><patternFill patternType="solid"><fgColor rgb="FFFEF9E7"/></patternFill></fill>'  # 7: soft editable amber
            '<fill><patternFill patternType="solid"><fgColor rgb="FFE6F4EA"/></patternFill></fill>'  # 8: soft emerald badge
            '<fill><patternFill patternType="solid"><fgColor rgb="FFEDF2F7"/></patternFill></fill>'  # 9: subrow subtle gray
            "</fills>"
        )
        borders = (
            '<borders count="7">'
            "<border><left/><right/><top/><bottom/><diagonal/></border>"                       # 0: none
            '<border>'                                                                         # 1: crisp thin neutral grid
            '<left style="thin"><color rgb="FFCBD5E1"/></left>'
            '<right style="thin"><color rgb="FFCBD5E1"/></right>'
            '<top style="thin"><color rgb="FFCBD5E1"/></top>'
            '<bottom style="thin"><color rgb="FFCBD5E1"/></bottom>'
            "<diagonal/></border>"
            '<border>'                                                                         # 2: table header border
            '<left style="thin"><color rgb="FF1B365D"/></left>'
            '<right style="thin"><color rgb="FF1B365D"/></right>'
            '<top style="medium"><color rgb="FF1B365D"/></top>'
            '<bottom style="medium"><color rgb="FF1B365D"/></bottom>'
            "<diagonal/></border>"
            '<border>'                                                                         # 3: total row double-weight accent
            '<left style="thin"><color rgb="FFCBD5E1"/></left>'
            '<right style="thin"><color rgb="FFCBD5E1"/></right>'
            '<top style="medium"><color rgb="FF1B365D"/></top>'
            '<bottom style="medium"><color rgb="FF1B365D"/></bottom>'
            "<diagonal/></border>"
            '<border><left/><right/><top/><bottom style="medium"><color rgb="FF1B365D"/></bottom><diagonal/></border>'  # 4: section bottom line
            '<border>'                                                                         # 5: editable input amber border
            '<left style="thin"><color rgb="FFD9B85B"/></left>'
            '<right style="thin"><color rgb="FFD9B85B"/></right>'
            '<top style="thin"><color rgb="FFD9B85B"/></top>'
            '<bottom style="thin"><color rgb="FFD9B85B"/></bottom>'
            "<diagonal/></border>"
            '<border>'                                                                         # 6: kpi card box
            '<left style="thin"><color rgb="FF94A3B8"/></left>'
            '<right style="thin"><color rgb="FF94A3B8"/></right>'
            '<top style="thin"><color rgb="FF94A3B8"/></top>'
            '<bottom style="thin"><color rgb="FF94A3B8"/></bottom>'
            "<diagonal/></border>"
            "</borders>"
        )

        def xf(
            num_fmt: int = 0,
            font: int = 0,
            fill: int = 0,
            border: int = 0,
            h_align: Optional[str] = None,
            v_align: str = "center",
            wrap: bool = False,
            indent: int = 0,
        ) -> str:
            attrs = [
                f'numFmtId="{num_fmt}"',
                f'fontId="{font}"',
                f'fillId="{fill}"',
                f'borderId="{border}"',
                'xfId="0"',
            ]
            if num_fmt:
                attrs.append('applyNumberFormat="1"')
            if font:
                attrs.append('applyFont="1"')
            if fill:
                attrs.append('applyFill="1"')
            if border:
                attrs.append('applyBorder="1"')
            attrs.append('applyAlignment="1"')
            align_parts = [f'vertical="{v_align}"']
            if h_align:
                align_parts.append(f'horizontal="{h_align}"')
            if wrap:
                align_parts.append('wrapText="1"')
            if indent > 0:
                align_parts.append(f'indent="{indent}"')
            return f"<xf {' '.join(attrs)}><alignment {' '.join(align_parts)}/></xf>"

        # Indices MUST stay 1-to-1 with STYLE_IDS!
        cell_xfs_list = [
            xf(0, 0, 0, 0),                                   # 0: default
            xf(0, 1, 2, 0, "left", indent=1),                 # 1: banner
            xf(0, 2, 0, 4, "left"),                           # 2: section_hdr
            xf(0, 3, 5, 1, "left", indent=1),                 # 3: info_lbl
            xf(0, 5, 3, 1, "left", indent=1),                 # 4: info_val
            xf(0, 3, 5, 6, "center", wrap=True),              # 5: kpi_lbl
            xf(0, 6, 3, 6, "center"),                         # 6: kpi_val
            xf(164, 6, 3, 6, "center"),                       # 7: kpi_num_1
            xf(0, 4, 2, 2, "center", wrap=True),              # 8: head
            xf(0, 0, 3, 1, "left", indent=1),                 # 9: txt
            xf(0, 0, 4, 1, "left", indent=1),                 # 10: txt_alt
            xf(0, 5, 3, 1, "left", indent=1),                 # 11: txt_bold
            xf(0, 5, 4, 1, "left", indent=1),                 # 12: txt_bold_alt
            xf(0, 0, 3, 1, "center"),                         # 13: txt_center
            xf(0, 0, 4, 1, "center"),                         # 14: txt_center_alt
            xf(0, 7, 3, 1, "left", indent=1),                 # 15: txt_muted
            xf(0, 9, 3, 1, "center"),                         # 16: dash_center
            xf(0, 9, 4, 1, "center"),                         # 17: dash_center_alt
            xf(164, 0, 3, 1, "right"),                        # 18: num_1
            xf(164, 0, 4, 1, "right"),                        # 19: num_1_alt
            xf(164, 5, 3, 1, "right"),                        # 20: num_1_bold
            xf(164, 5, 4, 1, "right"),                        # 21: num_1_bold_alt
            xf(165, 0, 3, 1, "right"),                        # 22: num_2
            xf(165, 0, 4, 1, "right"),                        # 23: num_2_alt
            xf(166, 0, 3, 1, "right"),                        # 24: int
            xf(166, 0, 4, 1, "right"),                        # 25: int_alt
            xf(166, 0, 3, 1, "center"),                       # 26: int_center
            xf(166, 0, 4, 1, "center"),                       # 27: int_center_alt
            xf(164, 5, 7, 5, "right"),                        # 28: input_num_1
            xf(165, 5, 7, 5, "right"),                        # 29: input_num_2
            xf(0, 8, 6, 3, "left", indent=1),                 # 30: total_txt
            xf(164, 8, 6, 3, "right"),                        # 31: total_num_1
            xf(165, 8, 6, 3, "right"),                        # 32: total_num_2
            xf(166, 8, 6, 3, "right"),                        # 33: total_int
            xf(166, 8, 6, 3, "center"),                       # 34: total_int_center
            xf(0, 8, 8, 1, "center"),                         # 35: badge_ok
            xf(0, 7, 9, 1, "left", indent=2),                 # 36: subrow_txt
            xf(0, 7, 9, 1, "center"),                         # 37: subrow_center
            xf(166, 7, 9, 1, "right"),                        # 38: subrow_int
            xf(165, 7, 9, 1, "right"),                        # 39: subrow_num_2
            xf(0, 5, 7, 5, "center"),                         # 40: badge_warn (angled cut highlight)
            xf(0, 8, 5, 1, "left", indent=1),                 # 41: subtot_txt
            xf(0, 8, 5, 1, "center"),                         # 42: subtot_center
            xf(166, 8, 5, 1, "right"),                        # 43: subtot_int
            xf(164, 8, 5, 1, "right"),                        # 44: subtot_num_1
        ]

        return (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            + num_fmts
            + fonts
            + fills
            + borders
            + '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            + f'<cellXfs count="{len(cell_xfs_list)}">'
            + "".join(cell_xfs_list)
            + "</cellXfs>"
            + '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
            + '<dxfs count="0"/>'
            + '<tableStyles count="0" defaultTableStyle="TableStyleMedium2" defaultPivotStyle="PivotStyleLight16"/>'
            + "</styleSheet>"
        )
