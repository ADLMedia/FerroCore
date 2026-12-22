"""Minimalist, printer-friendly 300-DPI A4 vector PDF Panel List exporter."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QMarginsF, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontDatabase,
    QImage,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
    QPen,
)
from PySide6.QtWidgets import QApplication

from ferrocore.core.models import (
    CompanyProfile,
    PanelLengthRow,
    PanelListResult,
    PanelTypeGroup,
    TeklaDataset,
)
from ferrocore.i18n import fmt_int, normalize_lang, t

_FONTS_LOADED = False


def _ensure_fonts() -> None:
    global _FONTS_LOADED
    if _FONTS_LOADED:
        return
    _FONTS_LOADED = True
    for fn in ("segoeui.ttf", "segoeuib.ttf", "segoeuisb.ttf", "calibri.ttf", "calibrib.ttf"):
        p = Path(r"C:\Windows\Fonts") / fn
        if p.exists():
            QFontDatabase.addApplicationFont(str(p))


def _fmt_num(val: float, decimals: int = 2) -> str:
    s = f"{val:,.{decimals}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def _fmt_int(val: float) -> str:
    return f"{int(round(val)):,}".replace(",", ".")


def _load_image(path_str: str) -> Optional[QImage]:
    p_str = (path_str or "").strip()
    if not p_str:
        return None
    p = Path(p_str)
    if not p.exists() or not p.is_file():
        return None
    img = QImage(str(p))
    return None if img.isNull() else img


def export_panel_list_to_pdf(
    dataset: TeklaDataset,
    panel_result: PanelListResult,
    out_path: str | Path,
    *,
    company: Optional[CompanyProfile] = None,
    lang: str = "tr",
) -> Path:
    """Export a clean, no-fluff A4 Panel Order List PDF grouped by renamed PNL* profiles."""
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    _ensure_fonts()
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
    writer.setTitle("Panel Listesi - FerroCore")

    page_w = mm(210.0)
    page_h = mm(297.0)
    margin_x = mm(14.0)
    margin_top = mm(13.0)
    margin_bot = mm(13.0)
    content_w = page_w - 2.0 * margin_x

    meta = dataset.metadata
    proj_lbl = meta.title2 or meta.project_name or "Tekla Projesi"
    stage_lbl = (meta.title1 or meta.scope or "").strip()
    if stage_lbl in ("-", "RAPOR"):
        stage_lbl = ""
    date_lbl = meta.report_date or "-"

    comp = company or CompanyProfile()
    comp_name = comp.company_name.strip()
    comp_contact = comp.contact_line
    sig_img = _load_image(comp.signature_path)
    has_sig_block = bool(sig_img is not None or comp.signatory_name.strip() or comp.signatory_title.strip())

    # Minimal-ink printer palette
    col_black = QColor("#000000")
    col_ink = QColor("#111827")
    col_muted = QColor("#475569")
    col_line = QColor("#64748B")
    col_line_soft = QColor("#CBD5E1")
    col_tint = QColor("#F1F5F9")

    # Compute header height in mm dynamically based on whether company info is present (no logo in Panel List)
    has_company_hdr = bool(comp_name or comp_contact)
    hdr_h_mm = 25.0 if has_company_hdr else 17.5

    # Build linear flow items for exact pagination
    flow_items: list[tuple[str, object]] = []
    for grp in panel_result.groups:
        flow_items.append(("GRP_HDR", grp))
        for idx, row in enumerate(grp.rows, start=1):
            flow_items.append(("ROW", (grp, idx, row)))
        flow_items.append(("SUB", grp))
    if len(panel_result.groups) > 1:
        flow_items.append(("GRAND", panel_result))
    if has_sig_block:
        flow_items.append(("SIG", comp))

    def _item_h_mm(kind: str) -> float:
        if kind == "GRP_HDR":
            return 14.5  # group title + column header
        if kind == "ROW":
            return 6.8
        if kind == "SUB":
            return 8.5 + 5.5  # subtotal + gap
        if kind == "GRAND":
            return 11.5
        if kind == "SIG":
            return 30.0 if sig_img is not None else 18.0
        return 6.8

    # Dry-run exact page count
    sim_pages = 1
    sim_y = 13.0 + hdr_h_mm + 2.0
    max_y_mm = 297.0 - 13.0
    for i, (kind, _payload) in enumerate(flow_items):
        need = _item_h_mm(kind)
        # Keep group header with at least its first row
        if kind == "GRP_HDR" and i + 1 < len(flow_items) and flow_items[i + 1][0] == "ROW":
            need += _item_h_mm("ROW")
        if sim_y + need > max_y_mm and sim_y > 13.0 + hdr_h_mm + 2.5:
            sim_pages += 1
            sim_y = 13.0 + hdr_h_mm + 2.0
        sim_y += _item_h_mm(kind)
    total_pages = sim_pages

    painter = QPainter(writer)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)

    def draw_header(page_num: int) -> float:
        y = margin_top
        if has_company_hdr:
            left_x = margin_x
            top_block_h = mm(12.5)
            info_w = content_w * 0.64
            if comp_name:
                f_cn = QFont("Segoe UI", 11.2)
                f_cn.setBold(True)
                painter.setFont(f_cn)
                painter.setPen(QPen(col_black))
                painter.drawText(
                    QRectF(left_x, y, info_w, mm(6.0)),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    comp_name,
                )
            if comp_contact:
                f_cc = QFont("Segoe UI", 7.5)
                painter.setFont(f_cc)
                painter.setPen(QPen(col_muted))
                cy_off = mm(6.2) if comp_name else mm(1.5)
                painter.drawText(
                    QRectF(left_x, y + cy_off, info_w, mm(6.5)),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap,
                    comp_contact,
                )

            # Right side: Document Title + Date / Page
            f_title = QFont("Segoe UI", 12.2)
            f_title.setBold(True)
            painter.setFont(f_title)
            painter.setPen(QPen(col_black))
            painter.drawText(
                QRectF(margin_x + content_w * 0.64, y, content_w * 0.36, mm(6.5)),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                t("panel_pdf_title", lc),
            )
            f_pg = QFont("Segoe UI", 8.0)
            f_pg.setBold(True)
            painter.setFont(f_pg)
            painter.setPen(QPen(col_muted))
            painter.drawText(
                QRectF(margin_x + content_w * 0.64, y + mm(6.8), content_w * 0.36, mm(5.2)),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                f"{t('pdf_date', lc)}: {date_lbl}   |   {t('pdf_page', lc)} {page_num} / {total_pages}",
            )
            y += top_block_h + mm(1.5)
        else:
            f_title = QFont("Segoe UI", 12.5)
            f_title.setBold(True)
            painter.setFont(f_title)
            painter.setPen(QPen(col_black))
            painter.drawText(
                QRectF(margin_x, y, content_w * 0.60, mm(7.0)),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                t("panel_pdf_title", lc),
            )
            f_pg = QFont("Segoe UI", 8.2)
            f_pg.setBold(True)
            painter.setFont(f_pg)
            painter.setPen(QPen(col_muted))
            painter.drawText(
                QRectF(margin_x + content_w * 0.60, y, content_w * 0.40, mm(7.0)),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                f"{t('pdf_date', lc)}: {date_lbl}   |   {t('pdf_page', lc)} {page_num} / {total_pages}",
            )
            y += mm(7.5)

        # Thin horizontal divider
        painter.setPen(QPen(col_black, 1.0 * scale_pt))
        painter.drawLine(QPointF(margin_x, y), QPointF(margin_x + content_w, y))
        y += mm(1.2)

        # Project & Scope row
        f_meta = QFont("Segoe UI", 8.6)
        f_meta.setBold(True)
        painter.setFont(f_meta)
        painter.setPen(QPen(col_black))
        painter.drawText(
            QRectF(margin_x, y, content_w * (0.60 if stage_lbl else 1.0), mm(6.0)),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"{t('pdf_project', lc)}: {proj_lbl}",
        )
        if stage_lbl:
            painter.setPen(QPen(col_muted))
            painter.drawText(
                QRectF(margin_x + content_w * 0.60, y, content_w * 0.40, mm(6.0)),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                f"{t('pdf_scope', lc)}: {stage_lbl}",
            )
        y += mm(6.5)
        painter.setPen(QPen(col_line_soft, 0.7 * scale_pt))
        painter.drawLine(QPointF(margin_x, y), QPointF(margin_x + content_w, y))
        return y + mm(3.0)

    def _col_layout() -> list[tuple[str, float, Qt.AlignmentFlag]]:
        return [
            (t("panel_col_qty", lc), content_w * 0.24, Qt.AlignmentFlag.AlignCenter),
            (t("panel_col_len", lc), content_w * 0.38, Qt.AlignmentFlag.AlignRight),
            (t("panel_col_tot_len", lc), content_w * 0.38, Qt.AlignmentFlag.AlignRight),
        ]

    page_num = 1
    y = draw_header(page_num)
    max_y = page_h - margin_bot

    for i, (kind, payload) in enumerate(flow_items):
        need_px = mm(_item_h_mm(kind))
        if kind == "GRP_HDR" and i + 1 < len(flow_items) and flow_items[i + 1][0] == "ROW":
            need_px += mm(_item_h_mm("ROW"))

        if y + need_px > max_y and y > margin_top + mm(hdr_h_mm + 3.0):
            writer.newPage()
            page_num += 1
            y = draw_header(page_num)

        if kind == "GRP_HDR":
            grp: PanelTypeGroup = payload  # type: ignore[assignment]

            # Group Title Strip
            th = mm(7.5)
            painter.fillRect(QRectF(margin_x, y, content_w, th), QBrush(col_tint))
            painter.setPen(QPen(col_black, 0.9 * scale_pt))
            painter.drawRect(QRectF(margin_x, y, content_w, th))
            f_gt = QFont("Segoe UI", 9.8)
            f_gt.setBold(True)
            painter.setFont(f_gt)
            painter.setPen(QPen(col_black))
            painter.drawText(
                QRectF(margin_x + mm(3.0), y, content_w - mm(6.0), th),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                grp.display_name,
            )
            y += th

            # Table Column Header
            ch = mm(7.0)
            cols = _col_layout()
            painter.setPen(QPen(col_line, 0.8 * scale_pt))
            painter.drawLine(QPointF(margin_x, y + ch), QPointF(margin_x + content_w, y + ch))
            f_ch = QFont("Segoe UI", 8.4)
            f_ch.setBold(True)
            painter.setFont(f_ch)
            painter.setPen(QPen(col_ink))
            x = margin_x
            for lbl, w_c, align in cols:
                painter.drawText(
                    QRectF(x + mm(2.0), y, w_c - mm(4.0), ch),
                    align | Qt.AlignmentFlag.AlignVCenter,
                    lbl,
                )
                x += w_c
            y += ch

        elif kind == "ROW":
            _grp, _idx, row = payload  # type: ignore[misc]
            row_obj: PanelLengthRow = row
            rh = mm(6.8)
            cols = _col_layout()

            painter.setPen(QPen(col_line_soft, 0.55 * scale_pt))
            painter.drawLine(QPointF(margin_x, y + rh), QPointF(margin_x + content_w, y + rh))

            row_tot_mm = int(round(row_obj.length_mm)) * int(row_obj.qty)
            vals = [
                str(row_obj.qty),
                f"{fmt_int(row_obj.length_mm, lc)}",
                f"{fmt_int(row_tot_mm, lc)}",
            ]

            f_r = QFont("Segoe UI", 8.8)
            painter.setFont(f_r)
            x = margin_x
            for c_i, ((_lbl, w_c, align), txt) in enumerate(zip(cols, vals)):
                if c_i in (0, 1):
                    f_b = QFont("Segoe UI", 8.8)
                    f_b.setBold(True)
                    painter.setFont(f_b)
                    painter.setPen(QPen(col_black))
                else:
                    painter.setFont(f_r)
                    painter.setPen(QPen(col_ink))
                painter.drawText(
                    QRectF(x + mm(2.0), y, w_c - mm(4.0), rh),
                    align | Qt.AlignmentFlag.AlignVCenter,
                    txt,
                )
                x += w_c
            y += rh

        elif kind == "SUB":
            grp = payload  # type: ignore[assignment]
            sh = mm(8.5)
            cols = _col_layout()

            painter.setPen(QPen(col_black, 1.0 * scale_pt))
            painter.drawLine(QPointF(margin_x, y), QPointF(margin_x + content_w, y))
            painter.drawLine(QPointF(margin_x, y + sh), QPointF(margin_x + content_w, y + sh))

            grp_tot_mm = int(round(grp.total_length_m * 1000.0))
            sub_vals = [
                f"{fmt_int(grp.total_qty, lc)} {t('pdf_pcs', lc)}",
                t("panel_total", lc),
                f"{fmt_int(grp_tot_mm, lc)} mm",
            ]

            f_s = QFont("Segoe UI", 9.4)
            f_s.setBold(True)
            painter.setFont(f_s)
            painter.setPen(QPen(col_black))
            x = margin_x
            for (_lbl, w_c, align), txt in zip(cols, sub_vals):
                painter.drawText(
                    QRectF(x + mm(2.0), y, w_c - mm(4.0), sh),
                    align | Qt.AlignmentFlag.AlignVCenter,
                    txt,
                )
                x += w_c
            y += sh + mm(5.5)

        elif kind == "GRAND":
            res: PanelListResult = payload  # type: ignore[assignment]
            gh = mm(10.0)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(col_black, 1.3 * scale_pt))
            painter.drawRect(QRectF(margin_x, y, content_w, gh))

            f_g = QFont("Segoe UI", 9.8)
            f_g.setBold(True)
            painter.setFont(f_g)
            painter.setPen(QPen(col_black))
            grand_tot_mm = int(round(res.total_length_m * 1000.0))
            summary = f"{t('panel_grand_total', lc)}:   {fmt_int(res.total_qty, lc)} {t('pdf_pcs', lc)}    •    {fmt_int(grand_tot_mm, lc)} mm"
            painter.drawText(
                QRectF(margin_x + mm(3.5), y, content_w - mm(7.0), gh),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                summary,
            )
            y += gh + mm(3.0)

        elif kind == "SIG":
            y += mm(4.0)
            box_w = mm(64.0)
            box_x = margin_x + content_w - box_w
            cur_y = y
            if sig_img is not None:
                max_sw, max_sh = mm(52.0), mm(15.0)
                iw, ih = float(sig_img.width()), float(sig_img.height())
                if iw > 0 and ih > 0:
                    ratio = min(max_sw / iw, max_sh / ih)
                    dw, dh = iw * ratio, ih * ratio
                    sx = box_x + (box_w - dw) / 2.0
                    painter.drawImage(QRectF(sx, cur_y, dw, dh), sig_img)
                    cur_y += dh + mm(1.5)
            else:
                cur_y += mm(6.0)

            painter.setPen(QPen(col_line, 0.7 * scale_pt))
            painter.drawLine(QPointF(box_x + mm(4.0), cur_y), QPointF(box_x + box_w - mm(4.0), cur_y))
            cur_y += mm(1.2)

            if comp.signatory_name.strip():
                f_sn = QFont("Segoe UI", 8.8)
                f_sn.setBold(True)
                painter.setFont(f_sn)
                painter.setPen(QPen(col_black))
                painter.drawText(
                    QRectF(box_x, cur_y, box_w, mm(4.8)),
                    Qt.AlignmentFlag.AlignCenter,
                    comp.signatory_name.strip(),
                )
                cur_y += mm(4.6)

            if comp.signatory_title.strip():
                f_st = QFont("Segoe UI", 7.8)
                painter.setFont(f_st)
                painter.setPen(QPen(col_muted))
                painter.drawText(
                    QRectF(box_x, cur_y, box_w, mm(4.2)),
                    Qt.AlignmentFlag.AlignCenter,
                    comp.signatory_title.strip(),
                )
                cur_y += mm(4.2)
            y = cur_y

    painter.end()
    return pdf_path
