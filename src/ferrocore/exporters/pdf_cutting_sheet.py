"""Printer-friendly, minimal-ink 300-DPI A4 vector PDF Kesim Föyü generator."""

from __future__ import annotations

import math
from pathlib import Path

from PySide6.QtCore import QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontDatabase,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
    QPen,
)
from PySide6.QtWidgets import QApplication

from ferrocore.core.calculator import _natural_pos_key
from ferrocore.cad.cutting_drawing import compute_bevel_dims, draw_cutting_pair
from ferrocore.core.models import CompanyProfile, CuttingListResult, CuttingListRow, TeklaDataset
from ferrocore.core.profile_catalog import resolve_profile_geometry
from ferrocore.i18n import fmt_int, fmt_num, normalize_lang, t

_FONTS_LOADED = False


def _ensure_pdf_fonts() -> None:
    global _FONTS_LOADED
    if _FONTS_LOADED:
        return
    _FONTS_LOADED = True
    for fn in ("segoeui.ttf", "segoeuib.ttf", "segoeuisb.ttf", "calibri.ttf", "calibrib.ttf"):
        p = Path(r"C:\Windows\Fonts") / fn
        if p.exists():
            QFontDatabase.addApplicationFont(str(p))


def _fmt_num(val: float, decimals: int = 1) -> str:
    s = f"{val:,.{decimals}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def _fmt_int(val: float) -> str:
    return f"{int(round(val)):,}".replace(",", ".")


def _is_compound_cut(item: CuttingListRow) -> bool:
    """Return True if the part requires angled cuts in BOTH planes (90° rotation on the saw)."""
    has_y = abs(item.end1_angle_y) > 0.05 or abs(item.end2_angle_y) > 0.05
    has_z = abs(item.end1_angle_z) > 0.05 or abs(item.end2_angle_z) > 0.05
    return has_y and has_z


def _fmt_deltas(d1: int, d2: int) -> str:
    ds = [d for d in (d1, d2) if d > 0]
    if not ds:
        return ""
    if len(ds) == 2 and ds[0] != ds[1]:
        return f"{ds[0]}/{ds[1]}"
    return str(ds[0])


def _bevel_summary_for_row(item: CuttingListRow) -> tuple[str, str]:
    """Return (concise angle & Δ setback string, view label) for angled table & card footer."""
    geom = resolve_profile_geometry(item.profile)
    has_y = abs(item.end1_angle_y) > 0.05 or abs(item.end2_angle_y) > 0.05
    has_z = abs(item.end1_angle_z) > 0.05 or abs(item.end2_angle_z) > 0.05
    if has_z and has_y:
        dz1, dz2, *_ = compute_bevel_dims(item.length_mm, geom.h, item.end1_angle_z, item.end2_angle_z)
        dy1, dy2, *_ = compute_bevel_dims(item.length_mm, geom.b, item.end1_angle_y, item.end2_angle_y, top_view=True)
        dz_s = _fmt_deltas(dz1, dz2)
        dy_s = _fmt_deltas(dy1, dy2)
        full = f"ÇİFT AÇI  Y:{dz_s} / Ü:{dy_s}"
        return full, "ÇİFT EKSEN (YAN + ÜST — 90° ÇEVİR)"

    if has_z and not has_y:
        d1, d2, *_ = compute_bevel_dims(item.length_mm, geom.h, item.end1_angle_z, item.end2_angle_z)
        view = "YAN (Gövde)"
    else:
        d1, d2, *_ = compute_bevel_dims(item.length_mm, geom.b, item.end1_angle_y, item.end2_angle_y, top_view=True)
        view = "ÜST (Başlık)"

    d_s = _fmt_deltas(d1, d2)
    delta_txt = f"Δ={d_s} mm" if (d_s and "/" not in d_s) else (f"Δ={d_s}" if d_s else "")
    full = f"{item.angle_summary}  {delta_txt}" if delta_txt else item.angle_summary
    return full, view


def export_cutting_sheet_to_pdf(
    dataset: TeklaDataset,
    cut_result: CuttingListResult,
    out_path: str | Path,
    *,
    company: CompanyProfile | None = None,
    lang: str = "tr",
) -> Path:
    """Export minimal-ink printer-friendly A4 PDF:
    - Page 1+: ONE unified Cutting List table (Düz + Açılı together, bold larger black subtotals, NO Kalite)
    - Next page(s) (ONLY if angled parts exist): Spacious 2D CAD cutting cards STRICTLY for angled parts!
    """
    _app = QApplication.instance()
    if _app is None:
        _app = QApplication([])
    _ensure_pdf_fonts()
    lc = normalize_lang(lang)

    pdf_path = Path(out_path)
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    dpi = 300
    mm_px = dpi / 25.4
    scale_pt = dpi / 96.0

    def mm(val: float) -> float:
        return val * mm_px

    writer = QPdfWriter(str(pdf_path))
    writer.setResolution(dpi)
    layout = QPageLayout(
        QPageSize(QPageSize.PageSizeId.A4),
        QPageLayout.Orientation.Portrait,
        QMarginsF(0, 0, 0, 0),
        QPageLayout.Unit.Millimeter,
    )
    writer.setPageLayout(layout)
    writer.setTitle("Kesim Listesi - FerroCore")

    page_w = mm(210.0)
    page_h = mm(297.0)
    margin_x = mm(12.0)
    margin_top = mm(11.0)
    margin_bot = mm(11.0)
    content_w = page_w - 2.0 * margin_x

    meta = dataset.metadata
    proj_lbl = meta.title2 or meta.project_name or "Tekla Projesi"
    stage_lbl = meta.title1 or meta.scope or "-"
    date_lbl = meta.report_date or "-"
    company_name_only = (company.company_name.strip() if company else "")

    # Single unified table entries (Düz + Açılı together in profile groups!)
    visible_rows: list[CuttingListRow] = []
    list_items: list[tuple[str, object]] = []
    for grp in cut_result.groups:
        for item in grp.rows:
            visible_rows.append(item)
            list_items.append(("ROW", item))
        list_items.append(("SUB", grp))
    if list_items:
        list_items.append(("GRAND", None))

    angled_visible = sorted(
        [r for r in visible_rows if r.is_angled],
        key=lambda r: (_natural_pos_key(r.part_pos), r.profile.upper()),
    )
    straight_visible = [r for r in visible_rows if not r.is_angled]

    # Minimal-ink printer palette (pure white background, crisp pure black ink, high-contrast color accents)
    col_black = QColor("#000000")
    col_ink = QColor("#111827")
    col_muted = QColor("#475569")
    col_line = QColor("#64748B")
    col_line_soft = QColor("#CBD5E1")
    col_accent = QColor("#B91C1C")
    col_len_blue = QColor("#0B4F8A")
    col_qty_green = QColor("#0F6B3A")

    row_h_mm = 7.0
    sub_h_mm = 8.4
    sub_gap_mm = 5.0
    grand_h_mm = 16.0
    single_card_h_mm = 78.0
    compound_card_h_mm = 124.0
    card_gap_mm = 4.5
    card_top_mm = 11.0 + 18.0
    card_max_y_mm = 297.0 - 11.0

    # Dry-run exact page count for Section 1 (Table) + Section 2 (Dynamic Single/Compound Cards)
    sim_pages = 1
    sim_y = 11.0 + 18.0 + 16.5 + 8.0  # header + KPI strip + table header on page 1
    max_y_mm = 297.0 - 11.0 - 4.0
    for kind, _ in list_items:
        need_mm = sub_h_mm if kind == "SUB" else (grand_h_mm if kind == "GRAND" else row_h_mm)
        if sim_y + need_mm > max_y_mm:
            sim_pages += 1
            sim_y = 11.0 + 18.0 + 8.0
        sim_y += need_mm + (sub_gap_mm if kind == "SUB" else 0.0)

    card_pages = 0
    if angled_visible:
        card_pages = 1
        c_y = card_top_mm
        for item in angled_visible:
            ch_mm = compound_card_h_mm if _is_compound_cut(item) else single_card_h_mm
            if c_y > card_top_mm + 0.1 and c_y + ch_mm > card_max_y_mm:
                card_pages += 1
                c_y = card_top_mm
            c_y += ch_mm + card_gap_mm
    total_pages = sim_pages + card_pages

    painter = QPainter(writer)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

    def draw_page_header(page_num: int, subtitle: str = "") -> float:
        y = margin_top
        f_title = QFont("Segoe UI", 12.2)
        f_title.setBold(True)
        painter.setFont(f_title)
        painter.setPen(QPen(col_black))
        base_title = t("pdf_cutting_title", lc)
        hdr_title = (
            f"{company_name_only} — {base_title}"
            if company_name_only
            else base_title
        )
        painter.drawText(
            QRectF(margin_x, y, content_w * 0.72, mm(7.0)),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            hdr_title,
        )

        f_pg = QFont("Segoe UI", 8.5)
        f_pg.setBold(True)
        painter.setFont(f_pg)
        painter.setPen(QPen(col_muted))
        painter.drawText(
            QRectF(margin_x, y, content_w, mm(7.0)),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            f"{t('pdf_date', lc)}: {date_lbl}   |   {t('pdf_page', lc)} {page_num} / {total_pages}",
        )
        y += mm(7.5)

        f_meta = QFont("Segoe UI", 8.5)
        f_meta.setBold(True)
        painter.setFont(f_meta)
        painter.setPen(QPen(col_black))
        painter.drawText(
            QRectF(margin_x, y, content_w * 0.54, mm(6.0)),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"{t('pdf_project', lc)}: {proj_lbl}",
        )
        painter.setPen(QPen(col_muted))
        painter.drawText(
            QRectF(margin_x + content_w * 0.54, y, content_w * 0.46, mm(6.0)),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            f"{t('pdf_stage', lc)}: {stage_lbl}",
        )
        y += mm(7.0)

        painter.setPen(QPen(col_black, 1.4 * scale_pt))
        painter.drawLine(QPointF(margin_x, y), QPointF(margin_x + content_w, y))
        return y + mm(3.5)

    # Unified 7 columns summing to 186 mm — matching reference -- KesimListesi.rpt order (NO Kalite!)
    col_ws = [mm(20), mm(16), mm(36), mm(29), mm(45), mm(26), mm(14)]
    col_hdrs = [
        t("pdf_col_pos", lc),
        t("pdf_col_qty", lc),
        t("pdf_col_profile", lc),
        t("pdf_col_len", lc),
        t("pdf_col_angle", lc),
        t("pdf_col_wt", lc),
        "✓",
    ]

    def draw_table_header(y: float) -> float:
        th = mm(7.8)
        painter.setPen(QPen(col_black, 1.1 * scale_pt))
        painter.drawLine(QPointF(margin_x, y), QPointF(margin_x + content_w, y))
        painter.drawLine(QPointF(margin_x, y + th), QPointF(margin_x + content_w, y + th))

        f_h = QFont("Segoe UI", 8.5)
        f_h.setBold(True)
        painter.setFont(f_h)
        painter.setPen(QPen(col_black))
        x = margin_x
        for w_c, h_txt in zip(col_ws, col_hdrs):
            painter.drawText(QRectF(x, y, w_c, th), Qt.AlignmentFlag.AlignCenter, h_txt)
            x += w_c
        return y + th

    # =========================================================================
    # SECTION 1: ONE Unified Cutting List Table (Düz + Açılı Together!)
    # =========================================================================
    page_num = 1
    y = draw_page_header(page_num, "KESİM LİSTESİ")

    # Minimal-ink outlined 4-box KPI strip
    kpi_h = mm(12.5)
    gap = mm(3.0)
    kpi_w = (content_w - 3.0 * gap) / 4.0
    s_qty = sum(r.qty for r in straight_visible)
    a_qty = sum(r.qty for r in angled_visible)
    t_qty = s_qty + a_qty
    t_wt = sum(r.total_weight_kg for r in visible_rows)
    t_len = sum(r.length_mm * r.qty for r in visible_rows)

    for i, (lbl, val, v_col) in enumerate(
        [
            (t("pdf_kpi_total_pcs", lc), f"{t_qty} {t('pdf_pcs', lc)}", col_black),
            (t("pdf_kpi_straight", lc), f"{s_qty} {t('pdf_pcs', lc)}", col_black),
            (t("pdf_kpi_angled", lc), f"{a_qty} {t('pdf_pcs', lc)}", col_accent if a_qty > 0 else col_black),
            (t("pdf_kpi_total_wt", lc), f"{fmt_num(t_wt, 1, lc)} kg", col_black),
        ]
    ):
        kx = margin_x + i * (kpi_w + gap)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(col_line, 0.8 * scale_pt))
        painter.drawRoundedRect(QRectF(kx, y, kpi_w, kpi_h), mm(1.2), mm(1.2))

        f_kl = QFont("Segoe UI", 6.8)
        f_kl.setBold(True)
        painter.setFont(f_kl)
        painter.setPen(QPen(col_muted))
        painter.drawText(QRectF(kx, y + mm(1.2), kpi_w, mm(4.2)), Qt.AlignmentFlag.AlignCenter, lbl)

        f_kv = QFont("Segoe UI", 10.2)
        f_kv.setBold(True)
        painter.setFont(f_kv)
        painter.setPen(QPen(v_col))
        painter.drawText(QRectF(kx, y + mm(5.3), kpi_w, mm(6.5)), Qt.AlignmentFlag.AlignCenter, val)

    y += kpi_h + mm(4.0)
    y = draw_table_header(y)

    rh = mm(row_h_mm)
    sh = mm(sub_h_mm)
    max_y = page_h - margin_bot - mm(4)

    for kind, obj in list_items:
        need = sh if kind == "SUB" else (mm(grand_h_mm) if kind == "GRAND" else rh)
        if y + need > max_y:
            writer.newPage()
            page_num += 1
            y = draw_page_header(page_num, "KESİM LİSTESİ (DEVAM)")
            y = draw_table_header(y)

        x = margin_x
        if kind == "ROW":
            assert isinstance(obj, CuttingListRow)
            painter.setPen(QPen(col_line_soft, 0.45 * scale_pt))
            painter.drawLine(QPointF(margin_x, y + rh), QPointF(margin_x + content_w, y + rh))
            if obj.is_angled:
                cut_txt, _v = _bevel_summary_for_row(obj)
                cut_col = col_accent
                cut_bold = True
            else:
                cut_txt = t("pdf_straight", lc).upper()
                cut_col = col_muted
                cut_bold = False

            vals = [
                (obj.part_pos or "-", Qt.AlignmentFlag.AlignCenter, True, col_ink),
                (str(obj.qty), Qt.AlignmentFlag.AlignCenter, True, col_ink),
                (obj.profile, Qt.AlignmentFlag.AlignLeft, False, col_ink),
                (fmt_int(obj.length_mm, lc), Qt.AlignmentFlag.AlignRight, True, col_ink),
                (cut_txt, Qt.AlignmentFlag.AlignCenter, cut_bold, cut_col),
                (fmt_num(obj.total_weight_kg, 1, lc), Qt.AlignmentFlag.AlignRight, False, col_ink),
                ("☐", Qt.AlignmentFlag.AlignCenter, False, col_ink),
            ]
            for w_c, (txt, align, is_b, f_col) in zip(col_ws, vals):
                f_c = QFont("Segoe UI", 8.3)
                f_c.setBold(is_b)
                painter.setFont(f_c)
                painter.setPen(QPen(f_col))
                painter.drawText(QRectF(x + mm(1.5), y, w_c - mm(3.0), rh), align | Qt.AlignmentFlag.AlignVCenter, txt)
                x += w_c
            y += rh

        elif kind == "SUB":
            # Bold, 1.5pt LARGER, PURE BLACK profile subtotal row aligned to reference -- KesimListesi.rpt!
            grp = obj
            painter.setPen(QPen(col_black, 1.0 * scale_pt))
            painter.drawLine(QPointF(margin_x, y + sh), QPointF(margin_x + content_w, y + sh))

            f_s = QFont("Segoe UI", 9.8)
            f_s.setBold(True)
            painter.setFont(f_s)
            painter.setPen(QPen(col_black))
            split_txt = (
                f"{grp.angled_qty} {t('pdf_angled', lc)} / {grp.straight_qty} {t('pdf_straight', lc)}"
                if grp.angled_qty > 0
                else f"{grp.straight_qty} {t('pdf_straight', lc)}"
            )
            sub_vals = [
                (t("pdf_total", lc), Qt.AlignmentFlag.AlignCenter),
                (str(grp.total_qty), Qt.AlignmentFlag.AlignCenter),
                (grp.profile, Qt.AlignmentFlag.AlignLeft),
                (f"{fmt_int(grp.total_length_mm, lc)} mm", Qt.AlignmentFlag.AlignRight),
                (split_txt, Qt.AlignmentFlag.AlignCenter),
                (f"{fmt_num(grp.total_weight_kg, 1, lc)} kg", Qt.AlignmentFlag.AlignRight),
                ("", Qt.AlignmentFlag.AlignCenter),
            ]
            for w_c, (txt, align) in zip(col_ws, sub_vals):
                painter.drawText(QRectF(x + mm(1.5), y, w_c - mm(3.0), sh), align | Qt.AlignmentFlag.AlignVCenter, txt)
                x += w_c
            y += sh + mm(sub_gap_mm)

        elif kind == "GRAND":
            y += mm(2.5)
            gh = mm(13.0)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(col_black, 1.4 * scale_pt))
            painter.drawRect(QRectF(margin_x, y, content_w, gh))
            f_g = QFont("Segoe UI", 9.5)
            f_g.setBold(True)
            painter.setFont(f_g)
            painter.setPen(QPen(col_black))
            line_h = gh / 2.0
            painter.drawText(
                QRectF(margin_x + mm(3.5), y + mm(0.4), content_w - mm(7.0), line_h),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                f"{t('pdf_grand_total', lc)}:  {fmt_int(t_qty, lc)} {t('pdf_pcs', lc)}  ({fmt_int(s_qty, lc)} {t('pdf_straight', lc)}  +  {fmt_int(a_qty, lc)} {t('pdf_angled', lc)})",
            )
            painter.drawText(
                QRectF(margin_x + mm(3.5), y + line_h - mm(0.4), content_w - mm(7.0), line_h),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                f"{t('pdf_full_len', lc)}:  {fmt_int(t_len, lc)} mm     •     {t('pdf_col_wt', lc)}:  {fmt_num(t_wt, 1, lc)} kg",
            )
            y += gh

    # =========================================================================
    # SECTION 2: 2D CAD Cutting Cards — STRICTLY FOR ANGLED (AÇILI) PARTS ONLY!
    # Single-axis parts get 78 mm cards; dual-axis (90° rotate) parts get 146 mm double cards!
    # =========================================================================
    card_gap = mm(card_gap_mm)
    card_max_y = page_h - margin_bot
    cy = 0.0
    y_cards_start = 0.0

    for idx, item in enumerate(angled_visible):
        is_comp = _is_compound_cut(item)
        card_h = mm(compound_card_h_mm if is_comp else single_card_h_mm)
        if idx == 0 or (cy > y_cards_start + 1.0 and cy + card_h > card_max_y):
            writer.newPage()
            page_num += 1
            y_cards_start = draw_page_header(page_num, "AÇILI PARÇA KESİM ÇİZİMLERİ")
            cy = y_cards_start

        card_r = QRectF(margin_x, cy, content_w, card_h)

        painter.setBrush(QBrush(QColor("#FFFFFF")))
        painter.setPen(QPen(col_black, 1.15 * scale_pt))
        painter.drawRoundedRect(card_r, mm(1.5), mm(1.5))

        bar_h = mm(10.0)
        bar_r = QRectF(card_r.left(), card_r.top(), card_r.width(), bar_h)
        painter.setPen(QPen(col_black, 0.95 * scale_pt))
        painter.drawLine(QPointF(bar_r.left(), bar_r.bottom()), QPointF(bar_r.right(), bar_r.bottom()))

        # 1. Profile & Position (Pure Black)
        f_prof = QFont("Segoe UI", 10.6)
        f_prof.setBold(True)
        painter.setFont(f_prof)
        painter.setPen(QPen(col_black))
        painter.drawText(
            QRectF(bar_r.left() + mm(3.2), bar_r.top(), mm(64.0), bar_h),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"{item.profile}   |   POZ: {item.part_pos or '-'}",
        )

        # 2. Angle Badge (Deep Crimson Red — explicit "ÇİFT AÇI (90° ÇEVİR)" for dual-axis cuts!)
        badge_w = mm(38.0)
        badge_h = mm(6.2)
        badge_r = QRectF(
            bar_r.left() + mm(68.0),
            bar_r.top() + (bar_h - badge_h) / 2.0,
            badge_w,
            badge_h,
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(col_accent, 1.0 * scale_pt))
        painter.drawRoundedRect(badge_r, mm(1.0), mm(1.0))
        f_bdg = QFont("Segoe UI", 8.0 if is_comp else 8.4)
        f_bdg.setBold(True)
        painter.setFont(f_bdg)
        painter.setPen(QPen(col_accent))
        painter.drawText(badge_r, Qt.AlignmentFlag.AlignCenter, t("pdf_dual_cut", lc) if is_comp else item.angle_summary)

        # 3. TAM BOY (Deep Cobalt Blue — high-contrast & printer-friendly!)
        f_len = QFont("Segoe UI", 10.2)
        f_len.setBold(True)
        painter.setFont(f_len)
        painter.setPen(QPen(col_len_blue))
        painter.drawText(
            QRectF(bar_r.left() + mm(108.0), bar_r.top(), mm(47.0), bar_h),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            f"{t('pdf_full_len', lc)}: {fmt_int(item.length_mm, lc)} mm",
        )

        # 4. ADET Pill (Deep Forest Green + crisp outline — distinguishable in color AND B&W print!)
        qty_w = mm(25.5)
        qty_h = mm(6.4)
        qty_r = QRectF(
            bar_r.right() - qty_w - mm(3.0),
            bar_r.top() + (bar_h - qty_h) / 2.0,
            qty_w,
            qty_h,
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(col_qty_green, 1.1 * scale_pt))
        painter.drawRoundedRect(qty_r, mm(1.0), mm(1.0))
        f_qty = QFont("Segoe UI", 9.6)
        f_qty.setBold(True)
        painter.setFont(f_qty)
        painter.setPen(QPen(col_qty_green))
        painter.drawText(qty_r, Qt.AlignmentFlag.AlignCenter, f"{item.qty} {t('pdf_pcs_upper', lc)}")

        foot_h = mm(7.0)
        body_r = QRectF(card_r.left(), bar_r.bottom(), card_r.width(), card_h - bar_h - foot_h)
        sec_w = body_r.width() * 0.30
        sec_r = QRectF(body_r.left() + mm(1.5), body_r.top() + mm(1.2), sec_w - mm(3.0), body_r.height() - mm(2.4))
        elev_r = QRectF(body_r.left() + sec_w + mm(1.5), body_r.top() + mm(1.2), body_r.width() - sec_w - mm(3.0), body_r.height() - mm(2.4))

        painter.setPen(QPen(col_line_soft, 0.7 * scale_pt))
        painter.drawLine(QPointF(body_r.left() + sec_w, body_r.top() + mm(2)), QPointF(body_r.left() + sec_w, body_r.bottom() - mm(2)))

        geom = resolve_profile_geometry(item.profile)
        draw_cutting_pair(
            painter,
            sec_r,
            elev_r,
            geom,
            item.length_mm,
            item.end1_angle_y,
            item.end1_angle_z,
            item.end2_angle_y,
            item.end2_angle_z,
            dark=False,
            scale_pt=scale_pt * 0.90,
            print_mode=True,
            lang=lc,
        )

        foot_r = QRectF(card_r.left(), body_r.bottom(), card_r.width(), foot_h)
        painter.setPen(QPen(col_line_soft, 0.65 * scale_pt))
        painter.drawLine(QPointF(foot_r.left() + mm(2), foot_r.top()), QPointF(foot_r.right() - mm(2), foot_r.top()))

        bevel_txt, view_lbl = _bevel_summary_for_row(item)
        f_ft = QFont("Segoe UI", 7.8)
        painter.setFont(f_ft)
        painter.setPen(QPen(col_muted))
        painter.drawText(
            QRectF(foot_r.left() + mm(3.5), foot_r.top(), foot_r.width() * 0.80, foot_h),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"{t('pdf_unit_wt', lc)}: {fmt_num(item.unit_weight_kg, 1, lc)} kg  •  {t('pdf_total', lc)}: {fmt_num(item.total_weight_kg, 1, lc)} kg   |   {t('pdf_view_lbl', lc)}: {view_lbl}   |   {bevel_txt}",
        )
        painter.setPen(QPen(col_black))
        painter.drawText(
            QRectF(foot_r.left(), foot_r.top(), foot_r.width() - mm(3.5), foot_h),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            t("pdf_cut_done", lc),
        )
        cy += card_h + card_gap

    painter.end()
    return pdf_path
