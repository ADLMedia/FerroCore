"""Printable A4 cutting plan for the saw operator (remnants welded to the next bar)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen, QPolygonF
from PySide6.QtWidgets import QApplication

from ferrocore.core.cut_plan import CutPlan, Face, MaterialRow, PlacedPart, ProfilePlan, face_label
from ferrocore.core.models import CompanyProfile, TeklaDataset
from ferrocore.exporters.pdf_cutting_sheet import _ensure_pdf_fonts
from ferrocore.i18n import fmt_int, fmt_num, normalize_lang, t

DPI = 300
MM = DPI / 25.4

INK = QColor("#111827")
MUTED = QColor("#475569")
SOFT = QColor("#CBD5E1")
CARRY = QColor("#E2E8F0")
RED = QColor("#B91C1C")

LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
RIGHT = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
CENTER = Qt.AlignmentFlag.AlignCenter

MARGIN, TOP, BOTTOM = 12.0, 11.0, 286.0
WIDTH = 210.0 - 2 * MARGIN
LABEL_W, INFO_W, GUTTER = 17.0, 21.0, 5.0
STRIP_H, ROW_H, LIST_H = 6.4, 11.6, 3.8
GROUP_H = 9.0
SLANT_H = STRIP_H * 0.24


@dataclass
class _Run:
    """Neighbouring identical parts drawn under one label."""

    parts: list[PlacedPart]


def _runs(row: MaterialRow) -> list[_Run]:
    out: list[_Run] = []
    for p in row.parts:
        if out and out[-1].parts[0].row.key == p.row.key:
            out[-1].parts.append(p)
        else:
            out.append(_Run([p]))
    return out


def _slant(face: Face) -> float:
    """Shift of the upper edge of a cut plane: -1..1, seen from the side (or from above)."""
    ay, az = face
    if abs(az) > 0.05:
        val = -math.tan(math.radians(max(-70.0, min(70.0, az))))
    elif abs(ay) > 0.05:
        val = math.tan(math.radians(max(-70.0, min(70.0, ay))))
    else:
        return 0.0
    return math.copysign(max(0.35, min(1.0, abs(val))), val)


class _Sheet:
    def __init__(self, device, dataset: TeklaDataset, plan: CutPlan, company: CompanyProfile | None, lang: str, pages: int) -> None:
        self.w = QPdfWriter(device)
        self.w.setResolution(DPI)
        self.w.setPageLayout(QPageLayout(
            QPageSize(QPageSize.PageSizeId.A4), QPageLayout.Orientation.Portrait,
            QMarginsF(0, 0, 0, 0), QPageLayout.Unit.Millimeter,
        ))
        self.lang, self.plan, self.pages = lang, plan, pages
        self.w.setTitle(f"{t('plan_title', lang)} - FerroCore")
        meta = dataset.metadata
        self.project = meta.title2 or meta.project_name or "-"
        self.stage = meta.title1 or meta.scope or "-"
        self.date = meta.report_date or "-"
        self.company = company.company_name.strip() if company else ""
        self.page, self.y = 0, 0.0
        self.p = QPainter(self.w)
        self.p.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    # ------------------------------------------------------------------ helpers (all in mm)
    def font(self, size: float, bold: bool = False) -> QFont:
        f = QFont("Segoe UI")
        f.setPointSizeF(size)
        f.setBold(bold)
        return f

    def text_w(self, text: str, size: float, bold: bool = False) -> float:
        return QFontMetricsF(self.font(size, bold), self.w).horizontalAdvance(text) / MM

    def text(self, x: float, y: float, w: float, h: float, text: str, size: float = 8.3,
             bold: bool = False, align=LEFT, color: QColor = INK) -> None:
        while size > 5.0 and self.text_w(text, size, bold) > w:
            size -= 0.3
        self.p.setFont(self.font(size, bold))
        self.p.setPen(QPen(color))
        self.p.drawText(QRectF(x * MM, y * MM, w * MM, h * MM), align, text)

    def line(self, x1: float, y1: float, x2: float, y2: float, width: float = 0.2, color: QColor = INK) -> None:
        self.p.setPen(QPen(color, width * MM, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap))
        self.p.drawLine(QPointF(x1 * MM, y1 * MM), QPointF(x2 * MM, y2 * MM))

    def mm(self, val: float) -> str:
        return fmt_int(val, self.lang)

    def new_page(self) -> None:
        if self.page:
            self.w.newPage()
        self.page += 1
        title = t("plan_title", self.lang)
        self.text(MARGIN, TOP, WIDTH * 0.7, 7, f"{self.company} — {title}" if self.company else title, 12.2, True)
        self.text(MARGIN + WIDTH * 0.6, TOP, WIDTH * 0.4, 7,
                  f"{t('pdf_date', self.lang)}: {self.date}   |   {t('pdf_page', self.lang)} {self.page} / {self.pages}",
                  8.5, True, RIGHT, MUTED)
        self.text(MARGIN, TOP + 7.5, WIDTH * 0.54, 6, f"{t('pdf_project', self.lang)}: {self.project}", 8.5, True)
        self.text(MARGIN + WIDTH * 0.54, TOP + 7.5, WIDTH * 0.46, 6,
                  f"{t('pdf_stage', self.lang)}: {self.stage}", 8.5, True, RIGHT, MUTED)
        self.line(MARGIN, TOP + 14.5, MARGIN + WIDTH, TOP + 14.5, 0.35)
        self.y = TOP + 18.0

    # ------------------------------------------------------------------ summary page
    def table(self, widths: list[float], header: list[str], rows: list[list[str]], aligns: list) -> None:
        def head() -> None:
            self.line(MARGIN, self.y, MARGIN + WIDTH, self.y, 0.3)
            x = MARGIN
            for w, txt, al in zip(widths, header, aligns):
                self.text(x + 1.2, self.y, w - 2.4, 7.4, txt, 8.0, True, al)
                x += w
            self.y += 7.4
            self.line(MARGIN, self.y, MARGIN + WIDTH, self.y, 0.3)

        head()
        for row in rows:
            if self.y + 7 > BOTTOM:
                self.new_page()
                head()
            x = MARGIN
            for i, (w, txt, al) in enumerate(zip(widths, row, aligns)):
                self.text(x + 1.2, self.y, w - 2.4, 6.8, txt, 8.6, i in (0, 3), al)
                x += w
            self.y += 6.8
            self.line(MARGIN, self.y, MARGIN + WIDTH, self.y, 0.12, SOFT)

    def summary(self) -> None:
        lc = self.lang
        self.new_page()
        self.text(MARGIN, self.y, WIDTH, 6, t("plan_bars_needed", lc), 10.0, True)
        self.y += 7.5
        rows = [
            [
                g.profile, g.material, f"{fmt_num(g.bar_mm / 1000, 1, lc)} m", str(g.bar_count), str(g.part_count),
                str(g.splice_count), str(g.saw_turns), self.mm(g.scrap_mm), self.mm(g.final_remnant_mm), "☐",
            ]
            for g in self.plan.groups
        ]
        header = [t(k, lc) for k in (
            "pdf_col_profile", "plan_col_grade", "plan_col_bar", "plan_col_bars", "plan_col_parts",
            "plan_col_splices", "plan_col_turns", "plan_col_scrap", "plan_col_left",
        )] + ["✓"]
        self.table([33, 22, 17, 19, 17, 15, 20, 18, 18, 7], header, rows, [LEFT, LEFT] + [RIGHT] * 7 + [CENTER])

        notes = [
            t("plan_note_row", lc),
            t("plan_note_splice", lc),
            t("plan_note_angle", lc),
            t("plan_note_measure", lc),
            t("plan_note_params", lc, kerf=fmt_num(self.plan.kerf_mm, 1, lc), min=self.mm(self.plan.min_splice_mm)),
        ]
        if self.plan.skipped:
            qty: dict[str, int] = {}
            for r in self.plan.skipped:
                qty[r.profile] = qty.get(r.profile, 0) + r.qty
            notes.append(t("plan_note_skipped", lc) + " " + ", ".join(f"{k} ({v})" for k, v in qty.items()))
        self.y += 5
        for note in notes:
            f = self.font(8.6)
            rect = QRectF((MARGIN + 4) * MM, 0, (WIDTH - 4) * MM, 1000 * MM)
            flags = Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
            h = QFontMetricsF(f, self.w).boundingRect(rect, flags, note).height() / MM
            if self.y + h > BOTTOM:
                self.new_page()
            self.text(MARGIN, self.y, 4, 4.2, "•", 8.6, True)
            self.p.setFont(f)
            self.p.setPen(QPen(INK))
            self.p.drawText(QRectF((MARGIN + 4) * MM, self.y * MM, (WIDTH - 4) * MM, (h + 2) * MM), flags, note)
            self.y += h + 1.8

    # ------------------------------------------------------------------ material rows
    def label_for(self, run: _Run, width: float) -> tuple[str, float] | None:
        """Longest label that fits: position, length and end angles, or None."""
        item = run.parts[0].row
        pos = (f"{len(run.parts)}× " if len(run.parts) > 1 else "") + (item.part_pos or "-")
        base = f"{pos}  {self.mm(item.length_mm)}"
        ends = [face_label(f, self.lang) for f in (run.parts[0].left, run.parts[0].right)]
        options = [base]
        if any(ends):
            options.insert(0, f"{base}  ({' – '.join(e or '90°' for e in ends)})")
        for size in (8.4, 7.4, 6.4):
            for txt in options:
                if self.text_w(txt, size, True) <= width - 0.8:
                    return txt, size
        return None

    def run_width(self, run: _Run, scale: float) -> float:
        """Room for a label, clear of the slanted ends."""
        slants = abs(_slant(run.parts[0].left)) + abs(_slant(run.parts[-1].right))
        return (run.parts[-1].end - run.parts[0].start) * scale - slants * SLANT_H

    def fits(self, g: ProfilePlan, scale: float) -> bool:
        return all(self.label_for(r, self.run_width(r, scale)) for row in g.rows for r in _runs(row))

    def draw_row(self, x: float, y: float, draw_w: float, row: MaterialRow, scale: float) -> None:
        lc = self.lang
        multi = row.last_bar > row.first_bar
        name = f"{row.first_bar}–{row.last_bar}" if multi else str(row.first_bar)
        self.text(x, y + 3.2, LABEL_W - 1, 4.2, name, 9.6, True)
        if row.repeat > 1:
            self.text(x, y + 7.0, LABEL_W - 1, 3.4, t("plan_repeat", lc, n=row.repeat), 6.6, True, LEFT, RED)

        x0, top, bot = x + LABEL_W, y + 3.4, y + 3.4 + STRIP_H
        amp = SLANT_H

        def edge(pos: float, face: Face) -> tuple[QPointF, QPointF]:
            s, px = _slant(face) * amp, x0 + pos * scale
            return QPointF((px + s) * MM, top * MM), QPointF((px - s) * MM, bot * MM)

        def poly(a: tuple[QPointF, QPointF], b: tuple[QPointF, QPointF], fill, pen) -> None:
            self.p.setBrush(fill)
            self.p.setPen(pen)
            self.p.drawPolygon(QPolygonF([a[0], b[0], b[1], a[1]]))

        # Whole material, grey where it is the remnant of the previous bar
        thin = QPen(MUTED, 0.15 * MM, Qt.PenStyle.DashLine)
        poly(edge(0, row.front), edge(row.total, (0.0, 0.0)), Qt.BrushStyle.NoBrush, thin)
        solid = QPen(INK, 0.3 * MM, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap, Qt.PenJoinStyle.MiterJoin)
        if row.carry_mm > 0 and row.splices:
            poly(edge(0, row.front), edge(row.splices[0].pos, row.splices[0].face), CARRY, Qt.PenStyle.NoPen)
        for part in row.parts:
            poly(edge(part.start, part.left), edge(part.end, part.right), Qt.BrushStyle.NoBrush, solid)

        red = QPen(RED, 0.65 * MM, Qt.PenStyle.SolidLine, Qt.PenCapStyle.FlatCap)
        for sp in row.splices:
            a, b = edge(sp.pos, sp.face)
            self.p.setPen(red)
            self.p.drawLine(a, b)

        missing = False
        labels: list[_Run] = []
        for run in _runs(row):
            # One label per part where it fits, else one for the whole run
            singles = [_Run([p]) for p in run.parts]
            labels += singles if all(self.label_for(s, self.run_width(s, scale)) for s in singles) else [run]
        for run in labels:
            w = self.run_width(run, scale)
            a = x0 + run.parts[0].start * scale + abs(_slant(run.parts[0].left)) * SLANT_H
            found = self.label_for(run, w)
            if not found:
                missing = True
                continue
            txt, size = found
            tw = self.text_w(txt, size, True)
            cx = a + w / 2.0
            # Keep the text off the weld line
            for sp in row.splices:
                sx = x0 + sp.pos * scale
                if abs(sx - cx) < tw / 2 + 1.4:
                    room_l, room_r = sx - a, a + w - sx
                    if max(room_l, room_r) >= tw + 3.4:
                        cx = sx - 1.7 - tw / 2 if room_l > room_r else sx + 1.7 + tw / 2
            self.p.fillRect(QRectF((cx - tw / 2 - 0.4) * MM, (top + 1.2) * MM, (tw + 0.8) * MM, (STRIP_H - 2.4) * MM),
                            QColor("#FFFFFF"))
            self.text(cx - tw / 2 - 1, top, tw + 2, STRIP_H, txt, size, True, CENTER)

        # Above the strip: remnant length and weld angle
        cap_end = x0
        notes = []
        if row.trim_mm > 0:
            notes.append(t("plan_trim", lc, mm=self.mm(row.trim_mm)))
        for i, sp in enumerate(row.splices):
            ang = face_label(sp.face, lc)
            txt = t("plan_splice", lc) + (f" {ang}" if ang else "")
            if i == 0 and row.carry_mm > 0:
                txt = t("plan_carry", lc, mm=self.mm(row.carry_mm - row.trim_mm)) + f" + {txt}"
            if i == 0 and notes:
                txt = f"{notes[0]}, {txt}"
            tw = self.text_w(txt, 6.8, True) + 1
            sx = x0 + sp.pos * scale
            lx = max(cap_end, min(sx - tw / 2, x0 + draw_w - tw))
            self.text(lx, y - 0.1, tw + 0.5, 3.4, txt, 6.8, True, LEFT, RED)
            cap_end = lx + tw + 1.5

        # Right: what is left of the bar
        ix = x0 + draw_w + 1.5
        if row.remnant_mm >= 1:
            self.text(ix, y + 2.7, INFO_W - 1.5, 4.0, self.mm(row.remnant_mm), 8.6, True)
            key = "plan_to_next" if row.remnant_used else (
                "plan_left_over" if row.remnant_mm >= self.plan.min_splice_mm else "plan_scrap")
            self.text(ix, y + 6.4, INFO_W - 1.5, 3.4, t(key, lc), 6.6, False, LEFT, MUTED)
        if missing:
            seq = "  →  ".join(
                (f"{len(r.parts)}× " if len(r.parts) > 1 else "")
                + f"{r.parts[0].row.part_pos} ({self.mm(r.parts[0].row.length_mm)})"
                for r in _runs(row)
            )
            self.text(x0, bot + 0.3, draw_w + INFO_W, LIST_H, seq, 7.4)

    def group(self, g: ProfilePlan) -> None:
        lc = self.lang
        longest = max(r.total for r in g.rows)
        col_w = (WIDTH - GUTTER) / 2
        two = len(g.rows) > 3 and self.fits(g, (col_w - LABEL_W - INFO_W) / longest)
        cols = 2 if two else 1
        row_w = col_w if two else WIDTH
        draw_w = row_w - LABEL_W - INFO_W
        scale = draw_w / longest
        heights = [
            ROW_H + (0.0 if all(self.label_for(r, self.run_width(r, scale)) for r in _runs(row)) else LIST_H)
            for row in g.rows
        ]

        def head(cont: bool) -> None:
            self.p.fillRect(QRectF(MARGIN * MM, self.y * MM, WIDTH * MM, 6.6 * MM), QColor("#F1F5F9"))
            self.line(MARGIN, self.y + 6.6, MARGIN + WIDTH, self.y + 6.6, 0.3)
            name = f"{g.profile}   {g.material}" + (f"   ({t('plan_cont', lc)})" if cont else "")
            self.text(MARGIN + 1.5, self.y, WIDTH * 0.45, 6.6, name, 10.4, True)
            self.text(MARGIN + WIDTH * 0.45, self.y, WIDTH * 0.55 - 1.5, 6.6,
                      t("plan_group", lc, bars=g.bar_count, m=fmt_num(g.bar_mm / 1000, 1, lc),
                        parts=g.part_count, splices=g.splice_count), 8.6, True, RIGHT)
            self.y += GROUP_H

        if self.y + GROUP_H + heights[0] * min(2, len(g.rows)) > BOTTOM:
            self.new_page()
        head(False)
        i = 0
        while i < len(g.rows):
            # Fill the left column down the page first, then the right one
            room, n, used = BOTTOM - self.y, 0, 0.0
            while i + n < len(g.rows) and used + heights[i + n] <= room:
                used += heights[i + n]
                n += 1
            if two:
                n = min(n, math.ceil((len(g.rows) - i) / 2))
            top, tallest = self.y, 0.0
            for c in range(cols):
                y = top
                for row, h in zip(g.rows[i:i + n], heights[i:i + n]):
                    x = MARGIN + c * (col_w + GUTTER)
                    self.draw_row(x, y, draw_w, row, scale)
                    y += h
                    self.line(x, y - 0.5, x + row_w, y - 0.5, 0.1, SOFT)
                tallest = max(tallest, y - top)
                i += n
            self.y = top + tallest
            if i < len(g.rows):
                self.new_page()
                head(True)
        self.y += 5.0

    def render(self) -> int:
        self.summary()
        if self.plan.groups:
            self.new_page()
        for g in self.plan.groups:
            self.group(g)
        self.p.end()
        return self.page


def export_cut_plan_to_pdf(
    dataset: TeklaDataset,
    plan: CutPlan,
    out_path: str | Path,
    *,
    company: CompanyProfile | None = None,
    lang: str = "tr",
) -> Path:
    """Write the cutting plan: bar summary first, then one strip per bar in sawing order."""
    _app = QApplication.instance() or QApplication([])
    _ensure_pdf_fonts()
    lc = normalize_lang(lang)
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # First pass only counts the pages for "page x / y"
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    pages = _Sheet(buf, dataset, plan, company, lc, 0).render()
    _Sheet(str(path), dataset, plan, company, lc, pages).render()
    if not path.exists() or path.stat().st_size == 0:
        raise OSError(f"PDF could not be written: {path}")
    return path
