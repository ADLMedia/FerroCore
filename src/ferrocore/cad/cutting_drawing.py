"""CAD-grade 2D vector profile cross-section and chalk-marking saw-cutting drawing engine."""

from __future__ import annotations

import math
from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from ferrocore.core.profile_catalog import ProfileGeometry, resolve_profile_geometry
from ferrocore.i18n import fmt_int, normalize_lang, t


def _fmt_mm(val: float, lang: str = "tr") -> str:
    return fmt_int(val, lang)


def _fmt_deg_val(val: float, lang: str = "tr") -> str:
    av = abs(val)
    if abs(av - round(av)) < 0.05:
        return f"{int(round(av))}°"
    s = f"{av:.1f}"
    if normalize_lang(lang) != "en":
        s = s.replace(".", ",")
    return f"{s}°"


def _fmt_t(val: float, lang: str = "tr") -> str:
    if abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    s = f"{val:.1f}"
    return s if normalize_lang(lang) == "en" else s.replace(".", ",")


def compute_bevel_dims(
    length_mm: float,
    section_dim_mm: float,
    ang1: float,
    ang2: float,
    *,
    top_view: bool = False,
) -> tuple[int, int, int, int, int, int, int, int]:
    """Compute exact mm chalk-marking dimensions for angled cuts.

    Verified against live Tekla 2025 & 2026 3D solids under right-handed (X x Y = Z) projection:
    - YAN GÖRÜNÜŞ (`top_view=False`, looking from +Z toward -Z): +X RIGHT, +Y (ÜST) UP, -Y (ALT) DOWN.
      Uses END1_ANGLE_Z / END2_ANGLE_Z across geom.h:
        End 1: ang1 < 0 shortens +Y (TOP); ang1 > 0 shortens -Y (BOT)
        End 2: ang2 > 0 shortens +Y (TOP); ang2 < 0 shortens -Y (BOT)
    - TRUE ÜST GÖRÜNÜŞ (`top_view=True`, looking DOWN from +Y toward -Y): +X RIGHT, -Z (SIRT) UP, +Z (AĞIZ) DOWN.
      Uses END1_ANGLE_Y / END2_ANGLE_Y across geom.b:
        End 1: ang1 > 0 shortens -Z (SIRT, TOP); ang1 < 0 shortens +Z (AĞIZ, BOT)
        End 2: ang2 < 0 shortens -Z (SIRT, TOP); ang2 > 0 shortens +Z (AĞIZ, BOT)

    Returns: (d1_mm, d2_mm, top_l, top_r, bot_l, bot_r, l_top_mm, l_bot_mm)
    """
    full_l = max(0, int(round(length_mm)))
    dim = max(1.0, float(section_dim_mm))
    d1 = int(round(dim * math.tan(math.radians(min(80.0, abs(ang1)))))) if abs(ang1) > 0.05 else 0
    d2 = int(round(dim * math.tan(math.radians(min(80.0, abs(ang2)))))) if abs(ang2) > 0.05 else 0

    if top_view:
        top_l = d1 if ang1 > 0.05 else 0
        bot_l = d1 if ang1 < -0.05 else 0
        top_r = d2 if ang2 < -0.05 else 0
        bot_r = d2 if ang2 > 0.05 else 0
    else:
        top_l = d1 if ang1 < -0.05 else 0
        bot_l = d1 if ang1 > 0.05 else 0
        top_r = d2 if ang2 > 0.05 else 0
        bot_r = d2 if ang2 < -0.05 else 0

    l_top = max(0, full_l - top_l - top_r)
    l_bot = max(0, full_l - bot_l - bot_r)
    return d1, d2, top_l, top_r, bot_l, bot_r, l_top, l_bot


def _fill_shape_with_hatch(
    painter: QPainter,
    path: QPainterPath,
    *,
    print_mode: bool,
    dark: bool,
    scale_pt: float,
    hatch_color: Optional[QColor] = None,
) -> None:
    """Fill cross-section path cleanly (low-ink subtle 45-deg hatch in print mode)."""
    if print_mode:
        painter.save()
        painter.setClipPath(path)
        painter.fillPath(path, QColor("#FFFFFF"))
        br = path.boundingRect()
        step = max(3.5 * scale_pt, min(br.width(), br.height()) * 0.14)
        h_col = hatch_color if hatch_color is not None else QColor("#94A3B8")
        hatch_pen = QPen(h_col, max(0.45, 0.42 * scale_pt))
        painter.setPen(hatch_pen)
        x = br.left() - br.height()
        while x < br.right() + br.height():
            painter.drawLine(QPointF(x, br.bottom()), QPointF(x + br.height(), br.top()))
            x += step
        painter.restore()
    else:
        fill_col = QColor("#334155" if dark else "#DCE7F5")
        painter.fillPath(path, fill_col)


def draw_cross_section(
    painter: QPainter,
    rect: QRectF,
    geom: ProfileGeometry,
    *,
    dark: bool = False,
    scale_pt: float = 1.0,
    print_mode: bool = False,
    forced_scale: Optional[float] = None,
    forced_y_center: Optional[float] = None,
    top_view: bool = False,
    section_title: str = "",
    lang: str = "tr",
) -> None:
    """Draw a true-proportion 2D CAD cross-section synchronized 1:1 with the elevation view.

    - In YAN GÖRÜNÜŞ (`top_view=False`, looking along +X): +Y (ÜST) UP, -Y (ALT) DOWN, -Z (SIRT) LEFT, +Z (AĞIZ) RIGHT.
    - In ÜST GÖRÜNÜŞ (`top_view=True`, looking along +X): rotated +90° clockwise so
      -Z (SIRT) is UP, +Z (AĞIZ) is DOWN, -Y (ALT) is LEFT, +Y (ÜST) is RIGHT.
    """
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    fg = QColor("#0F172A" if print_mode or not dark else "#F8FAFC")
    mark_col = QColor("#1E3A8A" if print_mode or not dark else "#93C5FD")
    muted = QColor("#475569" if print_mode else ("#94A3B8" if dark else "#64748B"))

    compact = scale_pt <= 1.25 and rect.width() < 120.0
    title_h = (13.5 * scale_pt) if (section_title and not compact) else (4.0 * scale_pt)
    lbl_h = max(13.0 * scale_pt, rect.height() * 0.12)

    # ISO Section Title (e.g. "KESİT A-A") in clean Dark Engineering Blue with subtle underline
    if section_title and not compact:
        f_title = QFont("Segoe UI")
        f_title.setPointSizeF(8.2)
        f_title.setBold(True)
        painter.setFont(f_title)
        painter.setPen(QPen(mark_col))
        t_rect = QRectF(rect.left(), rect.top() + 0.6 * scale_pt, rect.width(), title_h - 1.5 * scale_pt)
        painter.drawText(t_rect, Qt.AlignmentFlag.AlignCenter, section_title)
        ul_w = min(rect.width() * 0.56, 50.0 * scale_pt)
        ul_y = t_rect.bottom() - 0.5 * scale_pt
        painter.setPen(QPen(mark_col, max(0.85, 0.9 * scale_pt)))
        painter.drawLine(QPointF(rect.center().x() - ul_w / 2.0, ul_y), QPointF(rect.center().x() + ul_w / 2.0, ul_y))

    draw_rect = QRectF(
        rect.left() + 8 * scale_pt,
        rect.top() + title_h + 6 * scale_pt,
        max(10.0, rect.width() - 16 * scale_pt),
        max(12.0, rect.height() - title_h - lbl_h - 12 * scale_pt),
    )

    h = max(10.0, geom.h)
    b = max(10.0, geom.b)
    if forced_scale is not None and forced_scale > 0.0:
        scale = forced_scale
    else:
        vis_h_mm = b if top_view else h
        vis_w_mm = h if top_view else b
        scale = min(draw_rect.width() / vis_w_mm, draw_rect.height() / vis_h_mm) * 0.84

    w_px = b * scale
    h_px = h * scale
    cx = draw_rect.center().x()
    cy = forced_y_center if forced_y_center is not None else draw_rect.center().y()
    x0 = cx - w_px / 2.0
    y0 = cy - h_px / 2.0

    # Visual bounding box after optional +90° clockwise rotation for top_view
    vis_w = h_px if top_view else w_px
    vis_h = w_px if top_view else h_px
    vis_left = cx - vis_w / 2.0
    vis_right = cx + vis_w / 2.0
    vis_top = cy - vis_h / 2.0
    vis_bot = cy + vis_h / 2.0

    # Subtle centerlines (in final screen orientation)
    cl_pen = QPen(QColor("#CBD5E1" if print_mode else muted), max(0.55, 0.55 * scale_pt), Qt.PenStyle.DashDotLine)
    painter.setPen(cl_pen)
    painter.drawLine(QPointF(cx, vis_top - 2.5 * scale_pt), QPointF(cx, vis_bot + 2.5 * scale_pt))
    painter.drawLine(QPointF(vis_left - 2.5 * scale_pt, cy), QPointF(vis_right + 2.5 * scale_pt, cy))

    # TRUE 1:1 scale web & flange thickness (exact match with elevation internal lines!)
    tw_px = min(w_px * 0.28, max(0.85 * scale_pt, geom.tw * scale))
    tf_px = min(h_px * 0.28, max(0.85 * scale_pt, geom.tf * scale))
    if geom.tw > 0.1 and geom.tf > geom.tw and tf_px < tw_px * 1.15:
        tf_px = min(h_px * 0.28, tw_px * min(2.4, geom.tf / geom.tw))

    outline = QPen(fg, max(1.05, 1.22 * scale_pt))
    outline.setJoinStyle(Qt.PenJoinStyle.MiterJoin)

    fam = geom.family
    path = QPainterPath()

    # Rotate +90° clockwise around (cx, cy) when top_view=True so -Z (SIRT) is UP & +Z (AĞIZ) is DOWN!
    painter.save()
    if top_view:
        painter.translate(cx, cy)
        painter.rotate(90.0)
        painter.translate(-cx, -cy)

    if fam == "I":
        wx0 = cx - tw_px / 2.0
        wx1 = cx + tw_px / 2.0
        path.addPolygon(
            QPolygonF(
                [
                    QPointF(x0, y0),
                    QPointF(x0 + w_px, y0),
                    QPointF(x0 + w_px, y0 + tf_px),
                    QPointF(wx1, y0 + tf_px),
                    QPointF(wx1, y0 + h_px - tf_px),
                    QPointF(x0 + w_px, y0 + h_px - tf_px),
                    QPointF(x0 + w_px, y0 + h_px),
                    QPointF(x0, y0 + h_px),
                    QPointF(x0, y0 + h_px - tf_px),
                    QPointF(wx0, y0 + h_px - tf_px),
                    QPointF(wx0, y0 + tf_px),
                    QPointF(x0, y0 + tf_px),
                ]
            )
        )
        path.closeSubpath()
        _fill_shape_with_hatch(painter, path, print_mode=print_mode, dark=dark, scale_pt=scale_pt)
        painter.setPen(outline)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    elif fam == "U":
        path.addPolygon(
            QPolygonF(
                [
                    QPointF(x0, y0),
                    QPointF(x0 + w_px, y0),
                    QPointF(x0 + w_px, y0 + tf_px),
                    QPointF(x0 + tw_px, y0 + tf_px),
                    QPointF(x0 + tw_px, y0 + h_px - tf_px),
                    QPointF(x0 + w_px, y0 + h_px - tf_px),
                    QPointF(x0 + w_px, y0 + h_px),
                    QPointF(x0, y0 + h_px),
                ]
            )
        )
        path.closeSubpath()
        _fill_shape_with_hatch(painter, path, print_mode=print_mode, dark=dark, scale_pt=scale_pt)
        painter.setPen(outline)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    elif fam == "RHS":
        rad = min(w_px, h_px) * 0.08
        t_px = min(min(w_px, h_px) * 0.25, max(0.95 * scale_pt, geom.tw * scale))
        outer_p = QPainterPath()
        outer_p.addRoundedRect(QRectF(x0, y0, w_px, h_px), rad, rad)
        inner_p = QPainterPath()
        in_rad = max(0.0, rad - t_px * 0.45)
        inner_p.addRoundedRect(
            QRectF(x0 + t_px, y0 + t_px, max(2.0, w_px - 2 * t_px), max(2.0, h_px - 2 * t_px)),
            in_rad,
            in_rad,
        )
        ring = outer_p.subtracted(inner_p)
        _fill_shape_with_hatch(painter, ring, print_mode=print_mode, dark=dark, scale_pt=scale_pt)
        painter.setPen(outline)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(outer_p)
        painter.drawPath(inner_p)

    elif fam == "CHS":
        r_out = min(w_px, h_px) / 2.0
        t_px = min(r_out * 0.40, max(0.95 * scale_pt, geom.tw * scale))
        outer_p = QPainterPath()
        outer_p.addEllipse(QPointF(cx, cy), r_out, r_out)
        inner_p = QPainterPath()
        inner_p.addEllipse(QPointF(cx, cy), max(1.5, r_out - t_px), max(1.5, r_out - t_px))
        ring = outer_p.subtracted(inner_p)
        _fill_shape_with_hatch(painter, ring, print_mode=print_mode, dark=dark, scale_pt=scale_pt)
        painter.setPen(outline)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(outer_p)
        painter.drawPath(inner_p)

    elif fam == "ROUND":
        r_out = min(w_px, h_px) / 2.0
        path.addEllipse(QPointF(cx, cy), r_out, r_out)
        _fill_shape_with_hatch(painter, path, print_mode=print_mode, dark=dark, scale_pt=scale_pt)
        painter.setPen(outline)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    elif fam == "L":
        t_px = min(min(w_px, h_px) * 0.28, max(0.95 * scale_pt, geom.tw * scale))
        path.addPolygon(
            QPolygonF(
                [
                    QPointF(x0, y0),
                    QPointF(x0 + t_px, y0),
                    QPointF(x0 + t_px, y0 + h_px - t_px),
                    QPointF(x0 + w_px, y0 + h_px - t_px),
                    QPointF(x0 + w_px, y0 + h_px),
                    QPointF(x0, y0 + h_px),
                ]
            )
        )
        path.closeSubpath()
        _fill_shape_with_hatch(painter, path, print_mode=print_mode, dark=dark, scale_pt=scale_pt)
        painter.setPen(outline)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    elif fam == "C":
        t_px = min(w_px * 0.18, max(0.95 * scale_pt, geom.tw * scale))
        lip_px = max(t_px * 2.0, min(h_px * 0.24, (geom.lip or h * 0.14) * scale))
        path.addPolygon(
            QPolygonF(
                [
                    QPointF(x0, y0),
                    QPointF(x0 + w_px, y0),
                    QPointF(x0 + w_px, y0 + lip_px),
                    QPointF(x0 + w_px - t_px, y0 + lip_px),
                    QPointF(x0 + w_px - t_px, y0 + t_px),
                    QPointF(x0 + t_px, y0 + t_px),
                    QPointF(x0 + t_px, y0 + h_px - t_px),
                    QPointF(x0 + w_px - t_px, y0 + h_px - t_px),
                    QPointF(x0 + w_px - t_px, y0 + h_px - lip_px),
                    QPointF(x0 + w_px, y0 + h_px - lip_px),
                    QPointF(x0 + w_px, y0 + h_px),
                    QPointF(x0, y0 + h_px),
                ]
            )
        )
        path.closeSubpath()
        _fill_shape_with_hatch(painter, path, print_mode=print_mode, dark=dark, scale_pt=scale_pt)
        painter.setPen(outline)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    elif fam == "Z":
        t_px = min(w_px * 0.18, max(0.95 * scale_pt, geom.tw * scale))
        half_w = w_px * 0.52
        path.addPolygon(
            QPolygonF(
                [
                    QPointF(cx - half_w, y0),
                    QPointF(cx + t_px / 2.0, y0),
                    QPointF(cx + t_px / 2.0, y0 + h_px - t_px),
                    QPointF(cx + half_w, y0 + h_px - t_px),
                    QPointF(cx + half_w, y0 + h_px),
                    QPointF(cx - t_px / 2.0, y0 + h_px),
                    QPointF(cx - t_px / 2.0, y0 + t_px),
                    QPointF(cx - half_w, y0 + t_px),
                ]
            )
        )
        path.closeSubpath()
        _fill_shape_with_hatch(painter, path, print_mode=print_mode, dark=dark, scale_pt=scale_pt)
        painter.setPen(outline)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    elif fam == "T":
        wx0 = cx - tw_px / 2.0
        wx1 = cx + tw_px / 2.0
        path.addPolygon(
            QPolygonF(
                [
                    QPointF(x0, y0),
                    QPointF(x0 + w_px, y0),
                    QPointF(x0 + w_px, y0 + tf_px),
                    QPointF(wx1, y0 + tf_px),
                    QPointF(wx1, y0 + h_px),
                    QPointF(wx0, y0 + h_px),
                    QPointF(wx0, y0 + tf_px),
                    QPointF(x0, y0 + tf_px),
                ]
            )
        )
        path.closeSubpath()
        _fill_shape_with_hatch(painter, path, print_mode=print_mode, dark=dark, scale_pt=scale_pt)
        painter.setPen(outline)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    else:
        path.addRect(QRectF(x0, y0, w_px, h_px))
        _fill_shape_with_hatch(painter, path, print_mode=print_mode, dark=dark, scale_pt=scale_pt)
        painter.setPen(outline)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

    painter.restore()  # Restore unrotated coordinate frame for crisp upright text!

    # Outer dimension lines (H and B / ØD) + Orientation markers (ÜST/ALT/SIRT/AĞIZ) for ALL profiles
    if not compact:
        title_bottom = rect.top() + title_h + 1.5 * scale_pt
        cap_top = rect.bottom() - lbl_h - 1.5 * scale_pt
        top_gap = vis_top - title_bottom
        bot_gap = cap_top - vis_bot
        left_avail = vis_left - rect.left() - 2.0 * scale_pt
        right_avail = rect.right() - vis_right - 2.0 * scale_pt

        # 1. Orientation labels (consistent across ALL profile families)
        f_tag = QFont("Segoe UI")
        f_tag.setPointSizeF(5.8)
        f_tag.setBold(True)
        painter.setFont(f_tag)
        painter.setPen(QPen(muted))

        lc = normalize_lang(lang)
        top_lbl = ""
        bot_lbl = ""
        left_lbl = ""
        right_lbl = ""
        if top_view:
            # TRUE ÜST GÖRÜNÜŞ: -Z (SIRT) UP, +Z (AĞIZ) DOWN, -Y (ALT) LEFT, +Y (ÜST) RIGHT
            if fam in ("U", "L", "C"):
                top_lbl, bot_lbl = t("cad_back", lc), t("cad_open", lc)
            left_lbl, right_lbl = t("cad_bot", lc), t("cad_top", lc)
        else:
            # YAN GÖRÜNÜŞ: +Y (ÜST) UP, -Y (ALT) DOWN, -Z (SIRT) LEFT, +Z (AĞIZ) RIGHT
            if fam in ("I", "U", "C"):
                top_lbl, bot_lbl = t("cad_top_flange", lc), t("cad_bot_flange", lc)
            elif fam == "T":
                top_lbl, bot_lbl = t("cad_top_flange", lc), t("cad_bot", lc)
            else:
                top_lbl, bot_lbl = t("cad_top", lc), t("cad_bot", lc)
            if fam in ("U", "L", "C"):
                left_lbl, right_lbl = t("cad_back", lc), t("cad_open", lc)

        has_top_lbl = False
        has_bot_lbl = False
        if top_lbl and top_gap >= 9.0 * scale_pt:
            painter.drawText(
                QRectF(rect.left(), vis_top - 10.2 * scale_pt, rect.width(), 9.2 * scale_pt),
                Qt.AlignmentFlag.AlignCenter,
                top_lbl,
            )
            has_top_lbl = True
        if bot_lbl and bot_gap >= 9.0 * scale_pt:
            painter.drawText(
                QRectF(rect.left(), vis_bot + 1.0 * scale_pt, rect.width(), 9.2 * scale_pt),
                Qt.AlignmentFlag.AlignCenter,
                bot_lbl,
            )
            has_bot_lbl = True

        # 2. Outer CAD dimensions on the cross-section (vis_h_mm on LEFT, vis_w_mm on BOTTOM or TOP)
        vis_w_mm = h if top_view else b
        vis_h_mm = b if top_view else h
        dim_col = QColor("#334155" if print_mode or not dark else "#CBD5E1")
        dim_pen = QPen(dim_col, max(0.65, 0.72 * scale_pt))
        f_dim = QFont("Segoe UI")
        f_dim.setPointSizeF(6.3)
        f_dim.setBold(True)
        ah = 3.2 * scale_pt
        aw = 1.6 * scale_pt

        def _draw_v_dim(x_line: float, y1: float, y2: float, text: str) -> None:
            painter.save()
            painter.setPen(dim_pen)
            # Extension lines from vis_left
            painter.drawLine(QPointF(vis_left - 1.5 * scale_pt, y1), QPointF(x_line - 1.8 * scale_pt, y1))
            painter.drawLine(QPointF(vis_left - 1.5 * scale_pt, y2), QPointF(x_line - 1.8 * scale_pt, y2))
            painter.drawLine(QPointF(x_line, y1), QPointF(x_line, y2))
            painter.setBrush(QBrush(dim_col))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(QPolygonF([QPointF(x_line, y1), QPointF(x_line - aw, y1 + ah), QPointF(x_line + aw, y1 + ah)]))
            painter.drawPolygon(QPolygonF([QPointF(x_line, y2), QPointF(x_line - aw, y2 - ah), QPointF(x_line + aw, y2 - ah)]))
            painter.setFont(f_dim)
            painter.setPen(QPen(dim_col))
            painter.translate(x_line - 2.2 * scale_pt, (y1 + y2) / 2.0)
            painter.rotate(-90.0)
            painter.drawText(
                QRectF(-26.0 * scale_pt, -8.5 * scale_pt, 52.0 * scale_pt, 8.5 * scale_pt),
                Qt.AlignmentFlag.AlignCenter,
                text,
            )
            painter.restore()

        def _draw_h_dim(y_line: float, x1: float, x2: float, text: str, *, below: bool = True, skip_lbl: bool = False) -> None:
            painter.save()
            painter.setPen(dim_pen)
            if skip_lbl:
                ext_start = (y_line - 3.2 * scale_pt) if below else (y_line + 3.2 * scale_pt)
            else:
                ext_start = (vis_bot + 1.5 * scale_pt) if below else (vis_top - 1.5 * scale_pt)
            ext_end = (y_line + 1.8 * scale_pt) if below else (y_line - 1.8 * scale_pt)
            painter.drawLine(QPointF(x1, ext_start), QPointF(x1, ext_end))
            painter.drawLine(QPointF(x2, ext_start), QPointF(x2, ext_end))
            painter.drawLine(QPointF(x1, y_line), QPointF(x2, y_line))
            painter.setBrush(QBrush(dim_col))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawPolygon(QPolygonF([QPointF(x1, y_line), QPointF(x1 + ah, y_line - aw), QPointF(x1 + ah, y_line + aw)]))
            painter.drawPolygon(QPolygonF([QPointF(x2, y_line), QPointF(x2 - ah, y_line - aw), QPointF(x2 - ah, y_line + aw)]))
            painter.setFont(f_dim)
            painter.setPen(QPen(dim_col))
            ty = (y_line + 0.6 * scale_pt) if below else (y_line - 9.0 * scale_pt)
            painter.drawText(
                QRectF(min(x1, x2) - 10.0 * scale_pt, ty, abs(x2 - x1) + 20.0 * scale_pt, 8.8 * scale_pt),
                Qt.AlignmentFlag.AlignCenter,
                text,
            )
            painter.restore()

        has_left_vdim = False
        if fam in ("CHS", "ROUND"):
            d_txt = f"Ø{_fmt_t(geom.h, lc)}"
            if left_avail >= 14.0 * scale_pt and (vis_bot - vis_top) >= 12.0 * scale_pt:
                _draw_v_dim(vis_left - 5.2 * scale_pt, vis_top, vis_bot, d_txt)
                has_left_vdim = True
        else:
            if left_avail >= 14.0 * scale_pt and (vis_bot - vis_top) >= 12.0 * scale_pt:
                _draw_v_dim(vis_left - 5.2 * scale_pt, vis_top, vis_bot, _fmt_t(vis_h_mm, lc))
                has_left_vdim = True

            # Horizontal outer dimension: prefer bottom below bottom label, else top above top label
            bot_dim_y = vis_bot + (14.2 * scale_pt if has_bot_lbl else 5.2 * scale_pt)
            top_dim_y = vis_top - (14.2 * scale_pt if has_top_lbl else 5.2 * scale_pt)
            if (vis_right - vis_left) >= 10.0 * scale_pt:
                if bot_dim_y + 9.2 * scale_pt <= cap_top:
                    _draw_h_dim(bot_dim_y, vis_left, vis_right, _fmt_t(vis_w_mm, lc), below=True, skip_lbl=has_bot_lbl)
                elif top_dim_y - 9.2 * scale_pt >= title_bottom:
                    _draw_h_dim(top_dim_y, vis_left, vis_right, _fmt_t(vis_w_mm, lc), below=False, skip_lbl=has_top_lbl)

        # 3. Left / Right orientation tags (placed cleanly outside any vertical dimension line)
        painter.setFont(f_tag)
        painter.setPen(QPen(muted))
        if left_lbl:
            left_x_end = (vis_left - 18.5 * scale_pt) if has_left_vdim else (vis_left - 3.0 * scale_pt)
            avail_l = left_x_end - (rect.left() + 1.0 * scale_pt)
            if avail_l >= 10.0 * scale_pt:
                painter.drawText(
                    QRectF(rect.left() + 1.0 * scale_pt, cy - 5.0 * scale_pt, avail_l, 10.0 * scale_pt),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    left_lbl,
                )
        if right_lbl and right_avail >= 10.0 * scale_pt:
            painter.drawText(
                QRectF(vis_right + 3.0 * scale_pt, cy - 5.0 * scale_pt, right_avail, 10.0 * scale_pt),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                right_lbl,
            )

    # Bottom concise dimension + real thickness caption
    f_lbl = QFont("Segoe UI")
    f_lbl.setPointSizeF(6.8 if compact else 7.2)
    f_lbl.setBold(True)
    painter.setFont(f_lbl)
    painter.setPen(QPen(fg if print_mode else muted))
    if fam in ("I", "U") and not compact:
        if normalize_lang(lang) == "tr":
            cap = f"{int(round(geom.h))}×{int(round(geom.b))}  (g:{_fmt_t(geom.tw, lc)} / b:{_fmt_t(geom.tf, lc)})"
        else:
            cap = f"{int(round(geom.h))}×{int(round(geom.b))}  (tw:{_fmt_t(geom.tw, lc)} / tf:{_fmt_t(geom.tf, lc)})"
    else:
        cap = geom.dim_label or geom.raw_name
    painter.drawText(
        QRectF(rect.left(), rect.bottom() - lbl_h, rect.width(), lbl_h),
        Qt.AlignmentFlag.AlignCenter,
        cap,
    )
    painter.restore()


def _draw_section_cut_line(
    painter: QPainter,
    x_cut: float,
    y_t: float,
    y_b: float,
    label: str,
    *,
    color: QColor,
    scale_pt: float,
    dark: bool = False,
) -> None:
    """Draw clean Tekla/CAD L-bracket section marks (┌────► / └────►) with bold letter nestled inside the 90° corner."""
    _ = dark
    painter.save()
    line_pen = QPen(color, max(0.85, 1.0 * scale_pt))
    line_pen.setJoinStyle(Qt.PenJoinStyle.MiterJoin)
    line_pen.setCapStyle(Qt.PenCapStyle.FlatCap)

    arm_x = 12.0 * scale_pt
    ah = 6.2 * scale_pt
    aw = 3.4 * scale_pt
    y_top_arm = y_t - 12.5 * scale_pt
    y_bot_arm = y_b + 12.5 * scale_pt

    f_sec = QFont("Segoe UI")
    f_sec.setPointSizeF(8.8)
    f_sec.setBold(True)

    # Top L-bracket (┌────►) with letter nestled inside the corner below the arm
    painter.setPen(line_pen)
    painter.drawLine(QPointF(x_cut, y_t - 2.0 * scale_pt), QPointF(x_cut, y_top_arm))
    painter.drawLine(QPointF(x_cut, y_top_arm), QPointF(x_cut + arm_x, y_top_arm))
    painter.setBrush(QBrush(color))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawPolygon(
        QPolygonF(
            [
                QPointF(x_cut + arm_x + ah, y_top_arm),
                QPointF(x_cut + arm_x, y_top_arm - aw),
                QPointF(x_cut + arm_x, y_top_arm + aw),
            ]
        )
    )
    painter.setFont(f_sec)
    painter.setPen(QPen(color))
    painter.drawText(
        QRectF(x_cut + 2.0 * scale_pt, y_top_arm + 1.0 * scale_pt, 10.5 * scale_pt, 9.5 * scale_pt),
        Qt.AlignmentFlag.AlignCenter,
        label,
    )

    # Bottom L-bracket (└────►) with letter nestled inside the corner above the arm
    painter.setPen(line_pen)
    painter.drawLine(QPointF(x_cut, y_b + 2.0 * scale_pt), QPointF(x_cut, y_bot_arm))
    painter.drawLine(QPointF(x_cut, y_bot_arm), QPointF(x_cut + arm_x, y_bot_arm))
    painter.setBrush(QBrush(color))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawPolygon(
        QPolygonF(
            [
                QPointF(x_cut + arm_x + ah, y_bot_arm),
                QPointF(x_cut + arm_x, y_bot_arm - aw),
                QPointF(x_cut + arm_x, y_bot_arm + aw),
            ]
        )
    )
    painter.setFont(f_sec)
    painter.setPen(QPen(color))
    painter.drawText(
        QRectF(x_cut + 2.0 * scale_pt, y_b + 2.0 * scale_pt, 10.5 * scale_pt, 9.5 * scale_pt),
        Qt.AlignmentFlag.AlignCenter,
        label,
    )
    painter.restore()


def _draw_dim_segment(
    painter: QPainter,
    x1: float,
    x2: float,
    y_dim: float,
    y_obj: float,
    label: str,
    *,
    above: bool,
    color: QColor,
    text_color: QColor,
    scale_pt: float,
    font_pt: float,
    external_side: str = "",
) -> None:
    """Draw a clean CAD dimension segment with extension lines, arrows/ticks and non-overlapping text."""
    if x2 - x1 < 2.0:
        return
    pen = QPen(color, max(0.65, 0.72 * scale_pt))
    painter.setPen(pen)
    ext_overshoot = 2.5 * scale_pt * (-1.0 if above else 1.0)
    gap_y = 1.5 * scale_pt * (-1.0 if above else 1.0)
    painter.drawLine(QPointF(x1, y_obj + gap_y), QPointF(x1, y_dim + ext_overshoot))
    painter.drawLine(QPointF(x2, y_obj + gap_y), QPointF(x2, y_dim + ext_overshoot))
    painter.drawLine(QPointF(x1, y_dim), QPointF(x2, y_dim))

    span = x2 - x1
    use_external = external_side in ("left", "right") and span < 22.0 * scale_pt

    if use_external:
        tick = 2.2 * scale_pt
        tick_pen = QPen(color, max(0.85, 0.95 * scale_pt))
        painter.setPen(tick_pen)
        painter.drawLine(QPointF(x1 - tick, y_dim + tick), QPointF(x1 + tick, y_dim - tick))
        painter.drawLine(QPointF(x2 - tick, y_dim + tick), QPointF(x2 + tick, y_dim - tick))
    else:
        ah = min(4.2 * scale_pt, span * 0.28)
        aw = 1.7 * scale_pt
        painter.setBrush(QBrush(color))
        painter.drawPolygon(QPolygonF([QPointF(x1, y_dim), QPointF(x1 + ah, y_dim - aw), QPointF(x1 + ah, y_dim + aw)]))
        painter.drawPolygon(QPolygonF([QPointF(x2, y_dim), QPointF(x2 - ah, y_dim - aw), QPointF(x2 - ah, y_dim + aw)]))

    f = QFont("Segoe UI")
    f.setPointSizeF(font_pt)
    f.setBold(True)
    painter.setFont(f)
    painter.setPen(QPen(text_color))
    txt_h = 11.0 * scale_pt
    txt_y = (y_dim - txt_h - 2.8 * scale_pt) if above else (y_dim + 2.8 * scale_pt)

    if use_external and external_side == "left":
        box_w = 26.0 * scale_pt
        box_x = x1 - box_w - 2.5 * scale_pt
        painter.drawText(QRectF(box_x, txt_y, box_w, txt_h), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, label)
    elif use_external and external_side == "right":
        box_w = 26.0 * scale_pt
        box_x = x2 + 2.5 * scale_pt
        painter.drawText(QRectF(box_x, txt_y, box_w, txt_h), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, label)
    else:
        box_w = max(span, 26.0 * scale_pt)
        box_x = (x1 + x2) / 2.0 - box_w / 2.0
        painter.drawText(QRectF(box_x, txt_y, box_w, txt_h), Qt.AlignmentFlag.AlignCenter, label)


def _draw_single_elevation(
    painter: QPainter,
    rect: QRectF,
    geom: ProfileGeometry,
    length_mm: float,
    ang1: float,
    ang2: float,
    view_tag: str,
    section_dim_mm: float,
    *,
    top_view: bool = False,
    dark: bool = False,
    scale_pt: float = 1.0,
    print_mode: bool = False,
    forced_bar_h: Optional[float] = None,
    forced_y_center: Optional[float] = None,
    px_per_mm: Optional[float] = None,
    section_label: str = "",
    lang: str = "tr",
) -> None:
    """Draw one horizontal elevation with true bevel cuts, synchronized 1:1 wall/flange lines, ISO A-A cut & mm chalk dimensions."""
    fg = QColor("#0F172A" if print_mode or not dark else "#F8FAFC")
    mark_col = QColor("#1E3A8A" if print_mode or not dark else "#93C5FD")
    body_fill = QColor("#FFFFFF" if print_mode else ("#1E293B" if dark else "#F1F5F9"))
    accent_cut = QColor("#B91C1C" if print_mode else ("#F97316" if dark else "#EA580C"))
    dim_col = QColor("#334155" if print_mode or not dark else "#94A3B8")
    muted = QColor("#475569" if print_mode else ("#94A3B8" if dark else "#64748B"))

    compact = scale_pt <= 1.25 and rect.width() < 260.0
    show_sec_cut = bool(section_label) and not compact
    title_h = (13.5 * scale_pt) if (view_tag and not compact) else (4.0 * scale_pt)

    # Clean bold Dark Engineering Blue view title (no box/pill clutter!)
    if view_tag and not compact:
        f_vt = QFont("Segoe UI")
        f_vt.setPointSizeF(8.2)
        f_vt.setBold(True)
        painter.setFont(f_vt)
        painter.setPen(QPen(mark_col))
        painter.drawText(
            QRectF(rect.left(), rect.top() + 0.6 * scale_pt, rect.width(), title_h - 1.0 * scale_pt),
            Qt.AlignmentFlag.AlignCenter,
            view_tag,
        )

    pad_x = (18.0 if compact else 32.0) * scale_pt
    top_area_h = (22.0 if compact else (36.0 if show_sec_cut else 28.0)) * scale_pt
    bot_area_h = (22.0 if compact else (36.0 if show_sec_cut else 28.0)) * scale_pt

    if forced_bar_h is not None and forced_bar_h > 4.0:
        bar_h = forced_bar_h
    else:
        bar_h = max(16.0 * scale_pt, min(rect.height() - title_h - top_area_h - bot_area_h, 52.0 * scale_pt))

    bar_w = max(40.0 * scale_pt, rect.width() - 2.0 * pad_x)
    x_l = rect.left() + pad_x
    x_r = x_l + bar_w
    if forced_y_center is not None:
        y_t = forced_y_center - bar_h / 2.0
    else:
        y_t = rect.top() + title_h + top_area_h + max(0.0, (rect.height() - title_h - top_area_h - bot_area_h - bar_h) / 2.0)
    y_b = y_t + bar_h
    cy = (y_t + y_b) / 2.0

    d1_mm, d2_mm, top_l, top_r, bot_l, bot_r, l_top_mm, l_bot_mm = compute_bevel_dims(
        length_mm, section_dim_mm, ang1, ang2, top_view=top_view
    )

    # Visual bevel shift (clearly visible while keeping room for ISO A-A cut & center length text)
    max_shift = min(bar_w * 0.20, bar_h * 1.15)

    def _visual_mag(angle_deg: float) -> float:
        if abs(angle_deg) <= 0.05:
            return 0.0
        clamped = min(70.0, abs(angle_deg))
        raw_s = bar_h * math.tan(math.radians(clamped)) * 0.78
        return max(bar_h * 0.28, min(max_shift, raw_s))

    v1 = _visual_mag(ang1)
    v2 = _visual_mag(ang2)

    # Polygon corners tied directly to compute_bevel_dims -> guaranteed 100% agreement!
    p_tl = QPointF(x_l + (v1 if top_l > 0 else 0.0), y_t)
    p_bl = QPointF(x_l + (v1 if bot_l > 0 else 0.0), y_b)
    p_tr = QPointF(x_r - (v2 if top_r > 0 else 0.0), y_t)
    p_br = QPointF(x_r - (v2 if bot_r > 0 else 0.0), y_b)

    # Draw steel body polygon
    painter.setBrush(QBrush(body_fill))
    painter.setPen(QPen(fg, max(1.1, 1.35 * scale_pt)))
    body_poly = QPolygonF([p_tl, p_tr, p_br, p_bl])
    painter.drawPolygon(body_poly)

    # True 1:1 scale internal flange / web / wall lines clipped cleanly inside polygon
    clip_path = QPainterPath()
    clip_path.addPolygon(body_poly)
    painter.save()
    painter.setClipPath(clip_path)

    eff_scale = px_per_mm if (px_per_mm is not None and px_per_mm > 0.0) else (bar_h / max(10.0, section_dim_mm))
    fl_px = min(bar_h * 0.28, max(0.85 * scale_pt, geom.tf * eff_scale))
    wt_px = min(bar_h * 0.28, max(0.95 * scale_pt, geom.tw * eff_scale))
    solid_inner = QPen(fg if print_mode else muted, max(0.75, 0.85 * scale_pt))
    dash_inner = QPen(muted, max(0.65, 0.72 * scale_pt), Qt.PenStyle.DashLine)

    if not top_view:
        # YAN GÖRÜNÜŞ (+Y UP, -Y DOWN)
        if geom.family in ("I", "U", "C"):
            painter.setPen(solid_inner)
            painter.drawLine(QPointF(x_l, y_t + fl_px), QPointF(x_r, y_t + fl_px))
            painter.drawLine(QPointF(x_l, y_b - fl_px), QPointF(x_r, y_b - fl_px))
        elif geom.family == "T":
            painter.setPen(solid_inner)
            painter.drawLine(QPointF(x_l, y_t + fl_px), QPointF(x_r, y_t + fl_px))
        elif geom.family == "L":
            painter.setPen(solid_inner)
            painter.drawLine(QPointF(x_l, y_b - wt_px), QPointF(x_r, y_b - wt_px))
        elif geom.family in ("RHS", "CHS"):
            painter.setPen(dash_inner)
            painter.drawLine(QPointF(x_l, y_t + wt_px), QPointF(x_r, y_t + wt_px))
            painter.drawLine(QPointF(x_l, y_b - wt_px), QPointF(x_r, y_b - wt_px))
    else:
        # TRUE ÜST GÖRÜNÜŞ (-Z / SIRT UP, +Z / AĞIZ DOWN)
        if geom.family in ("U", "C", "L"):
            # Web/back wall (-Z = SIRT) runs along the TOP edge, continuing straight from ┌ / ⊓ cross-section!
            painter.setPen(solid_inner)
            painter.drawLine(QPointF(x_l, y_t + wt_px), QPointF(x_r, y_t + wt_px))
        elif geom.family in ("I", "T"):
            # Hidden web runs horizontally along center, continuing from rotated H cross-section
            painter.setPen(dash_inner)
            painter.drawLine(QPointF(x_l, cy - wt_px / 2.0), QPointF(x_r, cy - wt_px / 2.0))
            painter.drawLine(QPointF(x_l, cy + wt_px / 2.0), QPointF(x_r, cy + wt_px / 2.0))
        elif geom.family in ("RHS", "CHS"):
            painter.setPen(dash_inner)
            painter.drawLine(QPointF(x_l, y_t + wt_px), QPointF(x_r, y_t + wt_px))
            painter.drawLine(QPointF(x_l, y_b - wt_px), QPointF(x_r, y_b - wt_px))
    painter.restore()

    # Orientation edge labels on the elevation view for EVERY profile
    lc = normalize_lang(lang)
    if not compact:
        elev_top_lbl = ""
        elev_bot_lbl = ""
        if top_view:
            if geom.family in ("U", "L", "C"):
                elev_top_lbl, elev_bot_lbl = t("cad_back", lc), t("cad_open", lc)
        else:
            elev_top_lbl, elev_bot_lbl = t("cad_top", lc), t("cad_bot", lc)

        if elev_top_lbl and elev_bot_lbl:
            f_orient = QFont("Segoe UI")
            f_orient.setPointSizeF(5.8)
            f_orient.setBold(True)
            painter.setFont(f_orient)
            painter.setPen(QPen(muted))
            lbl_w = max(14.0 * scale_pt, pad_x - 4.0 * scale_pt)
            painter.drawText(
                QRectF(rect.left() + 1.0 * scale_pt, y_t - 1.0 * scale_pt, lbl_w, 10.0 * scale_pt),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
                elev_top_lbl,
            )
            painter.drawText(
                QRectF(rect.left() + 1.0 * scale_pt, y_b - 9.0 * scale_pt, lbl_w, 10.0 * scale_pt),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom,
                elev_bot_lbl,
            )

    # ISO 128-40 Section Cut Line (A ----->|) in clean Dark Engineering Blue right at center of clear span
    if show_sec_cut:
        x_cut = (max(p_tl.x(), p_bl.x()) + min(p_tr.x(), p_br.x())) / 2.0
        _draw_section_cut_line(painter, x_cut, y_t, y_b, section_label, color=mark_col, scale_pt=scale_pt, dark=dark)

    # Highlight angled cut faces + angle degrees right beside the cut line
    cut_pen = QPen(accent_cut, max(1.8, 2.2 * scale_pt))
    f_ang = QFont("Segoe UI")
    f_ang.setPointSizeF(6.8 if compact else 7.8)
    f_ang.setBold(True)
    painter.setFont(f_ang)

    if abs(ang1) > 0.05:
        painter.setPen(cut_pen)
        painter.drawLine(p_tl, p_bl)
        painter.setPen(QPen(accent_cut))
        ax_l = max(p_tl.x(), p_bl.x()) + 4 * scale_pt
        painter.drawText(
            QRectF(ax_l, y_t, 36 * scale_pt, bar_h),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            _fmt_deg_val(ang1, lc),
        )
    if abs(ang2) > 0.05:
        painter.setPen(cut_pen)
        painter.drawLine(p_tr, p_br)
        painter.setPen(QPen(accent_cut))
        ax_r = min(p_tr.x(), p_br.x()) - 40 * scale_pt
        painter.drawText(
            QRectF(ax_r, y_t, 36 * scale_pt, bar_h),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            _fmt_deg_val(ang2, lc),
        )

    # =========================================================================
    # CHALK-MARKING DIMENSION LINES ON BOTH TOP AND BOTTOM EDGES (mm)
    # =========================================================================
    dim_offset = (19.5 if show_sec_cut else 9.0) * scale_pt
    y_dim_top = y_t - dim_offset
    y_dim_bot = y_b + dim_offset
    f_pt = 6.6 if compact else 7.8

    # Top Edge: [top_l setback] | [L_üst] | [top_r setback]
    if top_l > 0:
        _draw_dim_segment(
            painter, x_l, p_tl.x(), y_dim_top, y_t, _fmt_mm(top_l, lc),
            above=True, color=accent_cut, text_color=accent_cut, scale_pt=scale_pt, font_pt=f_pt,
            external_side="left",
        )
    top_lbl = f"{_fmt_mm(l_top_mm, lc)} mm"
    if l_top_mm == int(round(length_mm)) and (bot_l > 0 or bot_r > 0) and not compact:
        top_lbl = f"{_fmt_mm(l_top_mm, lc)} mm ({t('pdf_full_len', lc)})"
    _draw_dim_segment(
        painter, p_tl.x(), p_tr.x(), y_dim_top, y_t, top_lbl,
        above=True, color=dim_col, text_color=fg, scale_pt=scale_pt, font_pt=f_pt,
    )
    if top_r > 0:
        _draw_dim_segment(
            painter, p_tr.x(), x_r, y_dim_top, y_t, _fmt_mm(top_r, lc),
            above=True, color=accent_cut, text_color=accent_cut, scale_pt=scale_pt, font_pt=f_pt,
            external_side="right",
        )

    # Bottom Edge: [bot_l setback] | [L_alt] | [bot_r setback]
    if bot_l > 0:
        _draw_dim_segment(
            painter, x_l, p_bl.x(), y_dim_bot, y_b, _fmt_mm(bot_l, lc),
            above=False, color=accent_cut, text_color=accent_cut, scale_pt=scale_pt, font_pt=f_pt,
            external_side="left",
        )
    bot_lbl = f"{_fmt_mm(l_bot_mm, lc)} mm"
    if l_bot_mm == int(round(length_mm)) and (top_l > 0 or top_r > 0) and not compact:
        bot_lbl = f"{_fmt_mm(l_bot_mm, lc)} mm ({t('pdf_full_len', lc)})"
    if abs(ang1) <= 0.05 and abs(ang2) <= 0.05:
        f_sq = QFont("Segoe UI")
        f_sq.setPointSizeF(f_pt)
        painter.setFont(f_sq)
        painter.setPen(QPen(muted))
        painter.drawText(QRectF(x_l, y_b + (dim_offset - 5 * scale_pt), bar_w, 14 * scale_pt), Qt.AlignmentFlag.AlignCenter, t("cad_square_cut", lc))
    else:
        _draw_dim_segment(
            painter, p_bl.x(), p_br.x(), y_dim_bot, y_b, bot_lbl,
            above=False, color=dim_col, text_color=fg, scale_pt=scale_pt, font_pt=f_pt,
        )
    if bot_r > 0:
        _draw_dim_segment(
            painter, p_br.x(), x_r, y_dim_bot, y_b, _fmt_mm(bot_r, lc),
            above=False, color=accent_cut, text_color=accent_cut, scale_pt=scale_pt, font_pt=f_pt,
            external_side="right",
        )


def _draw_synchronized_view_pair(
    painter: QPainter,
    sec_rect: QRectF,
    elev_rect: QRectF,
    geom: ProfileGeometry,
    length_mm: float,
    ang1: float,
    ang2: float,
    *,
    top_view: bool,
    view_title: str,
    sec_label: str,
    dark: bool,
    scale_pt: float,
    print_mode: bool,
    lang: str = "tr",
) -> None:
    """Draw ONE cross-section + elevation pair at IDENTICAL 1:1 scale & vertical alignment."""
    compact = scale_pt <= 1.25 and elev_rect.width() < 260.0
    vert_mm = max(10.0, geom.b if top_view else geom.h)
    horiz_mm = max(10.0, geom.h if top_view else geom.b)

    if compact:
        title_h = 4.0 * scale_pt
        cap_h = 13.0 * scale_pt
        top_band = 22.0 * scale_pt
        bot_band = 22.0 * scale_pt
        sec_margin_x = 14.0 * scale_pt
        max_bar_cap = 52.0 * scale_pt
    else:
        title_h = 14.0 * scale_pt
        cap_h = 13.5 * scale_pt
        top_band = 36.0 * scale_pt
        bot_band = 36.0 * scale_pt
        sec_margin_x = 76.0 * scale_pt
        max_bar_cap = 76.0 * scale_pt

    avail_h = max(18.0 * scale_pt, elev_rect.height() - title_h - cap_h - top_band - bot_band)
    bar_h_max = min(avail_h, max_bar_cap)
    sec_avail_w = max(18.0 * scale_pt, sec_rect.width() - sec_margin_x)

    # ONE shared true scale (px per mm) for BOTH cross-section and elevation!
    px_per_mm = min(bar_h_max / vert_mm, sec_avail_w / horiz_mm)
    bar_h = vert_mm * px_per_mm
    cy = elev_rect.top() + title_h + top_band + (elev_rect.height() - title_h - cap_h - top_band - bot_band) / 2.0

    sec_title = f"{t('cad_section', lang)} {sec_label}-{sec_label}" if (sec_label and not compact) else ""
    draw_cross_section(
        painter,
        sec_rect,
        geom,
        dark=dark,
        scale_pt=scale_pt,
        print_mode=print_mode,
        forced_scale=px_per_mm,
        forced_y_center=cy,
        top_view=top_view,
        section_title=sec_title,
        lang=lang,
    )
    _draw_single_elevation(
        painter,
        elev_rect,
        geom,
        length_mm,
        ang1,
        ang2,
        view_title,
        vert_mm,
        top_view=top_view,
        dark=dark,
        scale_pt=scale_pt,
        print_mode=print_mode,
        forced_bar_h=bar_h,
        forced_y_center=cy,
        px_per_mm=px_per_mm,
        section_label=sec_label if not compact else "",
        lang=lang,
    )


def draw_cutting_pair(
    painter: QPainter,
    sec_rect: QRectF,
    elev_rect: QRectF,
    geom: ProfileGeometry,
    length_mm: float,
    e1y: float,
    e1z: float,
    e2y: float,
    e2z: float,
    *,
    dark: bool = False,
    scale_pt: float = 1.0,
    print_mode: bool = False,
    lang: str = "tr",
) -> None:
    """Draw synchronized 1:1 cross-section + elevation pair(s) with ISO 128-40 A-A section cut."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    has_y = abs(e1y) > 0.05 or abs(e2y) > 0.05
    has_z = abs(e1z) > 0.05 or abs(e2z) > 0.05

    if has_z and has_y:
        half_h = sec_rect.height() / 2.0
        sub_scale = scale_pt if (print_mode and sec_rect.height() >= 180.0 * scale_pt) else scale_pt * 0.78

        # Clean horizontal dashed divider between 1. KESİM (YAN) and 2. KESİM (90° ÇEVİR - ÜST)
        mid_y = sec_rect.top() + half_h
        div_pen = QPen(QColor("#94A3B8" if print_mode or not dark else "#475569"), max(0.7, 0.75 * scale_pt), Qt.PenStyle.DashLine)
        painter.setPen(div_pen)
        painter.drawLine(QPointF(sec_rect.left(), mid_y), QPointF(elev_rect.right(), mid_y))

        _draw_synchronized_view_pair(
            painter,
            QRectF(sec_rect.left(), sec_rect.top(), sec_rect.width(), half_h - 2.0 * scale_pt),
            QRectF(elev_rect.left(), elev_rect.top(), elev_rect.width(), half_h - 2.0 * scale_pt),
            geom,
            length_mm,
            e1z,
            e2z,
            top_view=False,
            view_title=t("cad_cut1_side", lang),
            sec_label="A",
            dark=dark,
            scale_pt=sub_scale,
            print_mode=print_mode,
            lang=lang,
        )
        _draw_synchronized_view_pair(
            painter,
            QRectF(sec_rect.left(), mid_y + 2.0 * scale_pt, sec_rect.width(), half_h - 2.0 * scale_pt),
            QRectF(elev_rect.left(), mid_y + 2.0 * scale_pt, elev_rect.width(), half_h - 2.0 * scale_pt),
            geom,
            length_mm,
            e1y,
            e2y,
            top_view=True,
            view_title=t("cad_cut2_top", lang),
            sec_label="B",
            dark=dark,
            scale_pt=sub_scale,
            print_mode=print_mode,
            lang=lang,
        )
    elif has_y:
        _draw_synchronized_view_pair(
            painter,
            sec_rect,
            elev_rect,
            geom,
            length_mm,
            e1y,
            e2y,
            top_view=True,
            view_title=t("cad_top_view", lang),
            sec_label="A",
            dark=dark,
            scale_pt=scale_pt,
            print_mode=print_mode,
            lang=lang,
        )
    else:
        _draw_synchronized_view_pair(
            painter,
            sec_rect,
            elev_rect,
            geom,
            length_mm,
            e1z,
            e2z,
            top_view=False,
            view_title=t("cad_side_view", lang),
            sec_label="A",
            dark=dark,
            scale_pt=scale_pt,
            print_mode=print_mode,
            lang=lang,
        )

    painter.restore()


def draw_cutting_elevation(
    painter: QPainter,
    rect: QRectF,
    geom: ProfileGeometry,
    length_mm: float,
    e1y: float,
    e1z: float,
    e2y: float,
    e2z: float,
    *,
    dark: bool = False,
    scale_pt: float = 1.0,
    print_mode: bool = False,
    lang: str = "tr",
) -> None:
    """Draw 2D saw-cutting elevation(s) showing Z (YAN/Gövde) and/or Y (ÜST/Başlık) bevels & chalk dimensions."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    has_y = abs(e1y) > 0.05 or abs(e2y) > 0.05
    has_z = abs(e1z) > 0.05 or abs(e2z) > 0.05

    if has_z and has_y:
        half_h = rect.height() / 2.0
        _draw_single_elevation(
            painter,
            QRectF(rect.left(), rect.top(), rect.width(), half_h),
            geom,
            length_mm,
            e1z,
            e2z,
            "YAN GÖRÜNÜŞ (Gövde)",
            geom.h,
            top_view=False,
            dark=dark,
            scale_pt=scale_pt * 0.85,
            print_mode=print_mode,
        )
        _draw_single_elevation(
            painter,
            QRectF(rect.left(), rect.top() + half_h, rect.width(), half_h),
            geom,
            length_mm,
            e1y,
            e2y,
            "ÜST GÖRÜNÜŞ (Başlık)",
            geom.b,
            top_view=True,
            dark=dark,
            scale_pt=scale_pt * 0.85,
            print_mode=print_mode,
        )
    elif has_y:
        _draw_single_elevation(
            painter,
            rect,
            geom,
            length_mm,
            e1y,
            e2y,
            "ÜST GÖRÜNÜŞ",
            geom.b,
            top_view=True,
            dark=dark,
            scale_pt=scale_pt,
            print_mode=print_mode,
        )
    else:
        tag = "YAN GÖRÜNÜŞ" if has_z else ""
        _draw_single_elevation(
            painter,
            rect,
            geom,
            length_mm,
            e1z,
            e2z,
            tag,
            geom.h,
            top_view=False,
            dark=dark,
            scale_pt=scale_pt,
            print_mode=print_mode,
        )

    painter.restore()


class CuttingPreviewWidget(QWidget):
    """Live 2D 1:1 synchronized cross-section + chalk-marking bevel preview for the Kesim Listesi inspector."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setMinimumHeight(154)
        self.setMaximumHeight(166)
        self._geom: Optional[ProfileGeometry] = None
        self._length_mm: float = 0.0
        self._angles: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
        self._dark: bool = False

    def set_cut_data(
        self,
        profile: str,
        length_mm: float,
        e1y: float,
        e1z: float,
        e2y: float,
        e2z: float,
        *,
        dark: bool = False,
    ) -> None:
        self._geom = resolve_profile_geometry(profile) if profile else None
        self._length_mm = length_mm
        self._angles = (e1y, e1z, e2y, e2z)
        self._dark = dark
        is_comp = (abs(e1y) > 0.05 or abs(e2y) > 0.05) and (abs(e1z) > 0.05 or abs(e2z) > 0.05)
        self.setFixedHeight(232 if is_comp else 164)
        self.update()

    def clear(self, *, dark: bool = False) -> None:
        self._geom = None
        self._dark = dark
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        bg = QColor("#1E293B" if self._dark else "#FFFFFF")
        border = QColor("#334155" if self._dark else "#CBD5E1")
        painter.setBrush(QBrush(bg))
        painter.setPen(QPen(border, 1.0))
        painter.drawRoundedRect(self.rect().adjusted(1, 1, -1, -1), 8, 8)

        if self._geom is None:
            painter.setPen(QPen(QColor("#94A3B8")))
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "2D Kesim Önizlemesi")
            return

        w = float(self.width())
        h = float(self.height())
        left_w = w * 0.31
        sec_rect = QRectF(4.0, 4.0, left_w - 6.0, h - 8.0)
        elev_rect = QRectF(left_w + 2.0, 4.0, w - left_w - 6.0, h - 8.0)

        painter.setPen(QPen(border, 1.0))
        painter.drawLine(QPointF(left_w, 10.0), QPointF(left_w, h - 10.0))

        e1y, e1z, e2y, e2z = self._angles
        draw_cutting_pair(
            painter,
            sec_rect,
            elev_rect,
            self._geom,
            self._length_mm,
            e1y,
            e1z,
            e2y,
            e2z,
            dark=self._dark,
            scale_pt=0.95,
            print_mode=False,
        )
