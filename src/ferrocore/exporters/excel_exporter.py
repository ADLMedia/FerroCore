"""Executive, print-ready .xlsx proposal and cutting-list exporters for FerroCore."""

from __future__ import annotations

from pathlib import Path

from ferrocore.core.calculator import classify_part
from ferrocore.core.models import (
    CalculationResult,
    CompanyProfile,
    CuttingListResult,
    CuttingListRow,
    CuttingProfileGroup,
    RuleSettings,
    TeklaDataset,
)
from ferrocore.exporters.xlsx_writer import WorkbookWriter, WorksheetWriter
from ferrocore.i18n import normalize_lang, t

_CAT_LABELS = {
    "PROFIL": "Çelik Profil",
    "PURLIN": "Aşık",
    "PLATE": "Plaka",
    "GIJON": "Gijon (Tij)",
    "NUT_M": "Somun",
}

_DASH = "—"


def _s(base: str, alt: bool) -> str:
    return f"{base}_alt" if alt else base


def export_estimation_to_xlsx(
    dataset: TeklaDataset,
    result: CalculationResult,
    rules: RuleSettings,
    out_path: str | Path,
    *,
    company: CompanyProfile | None = None,
    lang: str = "tr",
) -> Path:
    """Export 5 executive, print-ready A4 sheets with Kalite LAST & Ticari Boy second-to-last."""
    lc = normalize_lang(lang)
    wb = WorkbookWriter()
    ws_main = wb.add_sheet("Teklif_Ozeti")
    ws_plate = wb.add_sheet("Plaka_Detay")
    ws_fast = wb.add_sheet("Baglanti_Elemanlari")
    ws_cost = wb.add_sheet("Boya_ve_Maliyet")
    ws_raw = wb.add_sheet("Ham_Parca_Listesi")

    plate_tot_row = _build_plate_sheet(ws_plate, dataset, result, rules, company=company, lang=lc)
    fast_tot_row = _build_fastener_sheet(ws_fast, dataset, result, rules)
    cost_tot_row = _build_cost_paint_sheet(ws_cost, dataset, result, rules)
    _build_main_sheet(
        ws_main,
        dataset,
        result,
        plate_tot_row=plate_tot_row,
        fast_tot_row=fast_tot_row,
        cost_tot_row=cost_tot_row,
        company=company,
        lang=lc,
    )
    _build_raw_sheet(ws_raw, result, rules)

    return wb.save(out_path)


def _build_plate_sheet(
    ws: WorksheetWriter,
    dataset: TeklaDataset,
    result: CalculationResult,
    rules: RuleSettings,
    *,
    company: CompanyProfile | None = None,
    lang: str = "tr",
) -> int:
    """Columns A..I with Kalite LAST (Col I)."""
    ws.landscape = True
    comp_prefix = f"{company.company_name.strip()}  —  " if (company and company.company_name.strip()) else ""
    ws.set_cell(1, 1, f"{comp_prefix}{t('xls_banner_plate', lang)}", style="banner")
    ws.merge_cells(1, 1, 1, 9)
    ws.fill_range_style(1, 1, 1, 9, "banner")
    ws.set_row_height(1, 30)

    proj_lbl = dataset.metadata.title2 or dataset.metadata.project_name or "-"
    ws.set_cell(
        2,
        1,
        f"Proje: {proj_lbl}   |   Kapsam: {dataset.metadata.title1 or dataset.metadata.scope or '-'}   |   Ek Sac Firesi: %{rules.extra_plate_scrap_pct:g}",
        style="txt_muted",
    )
    ws.merge_cells(2, 1, 2, 9)
    ws.fill_range_style(2, 1, 2, 9, "txt_muted")
    ws.set_row_height(2, 20)

    # A: Kalınlık, B: Parça Adedi, C: Proje Net, D: Tekla Brüt, E: Fireli Brüt, F: Eldeki Stok, G: Sipariş Brüt, H: Boya, I: Kalite
    headers = [
        "Kalınlık",
        "Parça Adedi",
        "Proje Net (kg)",
        "Tekla Brüt (kg)",
        "Fireli Brüt (kg)",
        "Eldeki Stok (kg)",
        "Sipariş Brüt (kg)",
        "Boya Alanı (m²)",
        "Kalite",
    ]
    ws.set_row_height(4, 28)
    for col_i, h in enumerate(headers, start=1):
        ws.set_cell(4, col_i, h, style="head")

    start_row = 5
    r = start_row
    scrap_factor = 1.0 + max(0.0, float(rules.extra_plate_scrap_pct)) / 100.0
    details = result.plate_summary.details

    if details:
        for idx, d in enumerate(details):
            alt = idx % 2 == 1
            ws.set_row_height(r, 22)
            ws.set_cell(r, 1, d.thickness_label, style=_s("txt_bold", alt))
            ws.set_cell(r, 2, d.piece_count, style=_s("int", alt))
            ws.set_cell(r, 3, round(d.proj_net_kg, 2), style=_s("num_1", alt))
            ws.set_cell(r, 4, round(d.raw_gross_kg, 2), style=_s("num_1", alt))
            ws.set_cell(
                r,
                5,
                round(d.scrap_applied_gross_kg, 2),
                style=_s("num_1", alt),
                formula=f"D{r}*{scrap_factor:.6f}",
            )
            ws.set_cell(r, 6, round(d.stock_kg, 2), style="input_num_1")
            ws.set_cell(
                r,
                7,
                round(d.order_gross_kg, 2),
                style=_s("num_1_bold", alt),
                formula=f"MAX(0,E{r}-F{r})",
            )
            ws.set_cell(r, 8, round(d.area_m2, 2), style=_s("num_2", alt))
            ws.set_cell(r, 9, d.material or _DASH, style=_s("txt_center", alt))
            r += 1
        end_row = r - 1
    else:
        ws.set_row_height(r, 22)
        ws.set_cell(r, 1, "Plaka kaydı bulunamadı", style="txt_muted")
        for c in range(2, 10):
            ws.set_cell(r, c, _DASH, style="dash_center")
        end_row = r
        r += 1

    tot_row = r
    ws.set_row_height(tot_row, 26)
    ws.set_cell(tot_row, 1, "PLAKA TOPLAMI", style="total_txt")
    ws.set_cell(
        tot_row,
        2,
        result.plate_summary.piece_count,
        style="total_int",
        formula=f"SUM(B{start_row}:B{end_row})",
    )
    ws.set_cell(
        tot_row,
        3,
        round(result.plate_summary.proj_net_kg, 2),
        style="total_num_1",
        formula=f"SUM(C{start_row}:C{end_row})",
    )
    ws.set_cell(
        tot_row,
        4,
        round(result.plate_summary.raw_gross_kg, 2),
        style="total_num_1",
        formula=f"SUM(D{start_row}:D{end_row})",
    )
    ws.set_cell(
        tot_row,
        5,
        round(result.plate_summary.scrap_applied_gross_kg, 2),
        style="total_num_1",
        formula=f"SUM(E{start_row}:E{end_row})",
    )
    ws.set_cell(
        tot_row,
        6,
        round(sum(d.stock_kg for d in details), 2),
        style="total_num_1",
        formula=f"SUM(F{start_row}:F{end_row})",
    )
    ws.set_cell(
        tot_row,
        7,
        round(sum(d.order_gross_kg for d in details), 2),
        style="total_num_1",
        formula=f"SUM(G{start_row}:G{end_row})",
    )
    ws.set_cell(
        tot_row,
        8,
        round(result.plate_summary.area_m2, 2),
        style="total_num_2",
        formula=f"SUM(H{start_row}:H{end_row})",
    )
    ws.set_cell(tot_row, 9, "", style="total_txt")

    widths = [14, 13, 15, 15, 15, 16, 16, 15, 13]
    for c_i, w in enumerate(widths, start=1):
        ws.set_col_width(c_i, w, force=True)
    ws.set_freeze_panes(row=4)
    return tot_row


def _build_fastener_sheet(
    ws: WorksheetWriter,
    dataset: TeklaDataset,
    result: CalculationResult,
    rules: RuleSettings,
) -> int:
    """Single unified fastener table (A..J) with Ticari Boy col I and Kalite LAST col J."""
    ws.landscape = True
    ws.set_cell(1, 1, "BAĞLANTI ELEMANLARI (CIVATA, SOMUN, PUL VE GİJON)", style="banner")
    ws.merge_cells(1, 1, 1, 10)
    ws.fill_range_style(1, 1, 1, 10, "banner")
    ws.set_row_height(1, 30)

    proj_lbl = dataset.metadata.title2 or dataset.metadata.project_name or "-"
    ws.set_cell(
        2,
        1,
        f"Proje: {proj_lbl}   |   Sarı hücreler Excel'de düzenlenebilir.",
        style="txt_muted",
    )
    ws.merge_cells(2, 1, 2, 10)
    ws.fill_range_style(2, 1, 2, 10, "txt_muted")
    ws.set_row_height(2, 20)

    # A: Tür, B: Bağlantı Elemanı, C: Gereken (m), D: Stok (m), E: Miktar/Boy,
    # F: Proje Net (kg), G: Birim (kg/m), H: Sipariş Brüt (kg), I: Ticari Boy (m), J: Standart / Kalite
    headers = [
        "Tür",
        "Bağlantı Elemanı",
        "Gereken (m)",
        "Stok (m)",
        "Miktar / Boy",
        "Proje Net (kg)",
        "Birim (kg/m)",
        "Sipariş Brüt (kg)",
        "Ticari Boy (m)",
        "Standart / Kalite",
    ]
    ws.set_row_height(4, 28)
    for c_i, h in enumerate(headers, start=1):
        ws.set_cell(4, c_i, h, style="head")

    start_row = 5
    r = start_row
    row_idx = 0
    cat_tr = {"CIVATA": "Cıvata", "SOMUN": "Somun", "PUL": "Pul"}

    # 1. Catalog bolts, nuts, washers ("—" in Col F/H so project steel totals aren't double-counted)
    for f in result.fastener_rows:
        alt = row_idx % 2 == 1
        row_idx += 1
        ws.set_row_height(r, 22)
        std_txt = f.standard or _DASH
        if f.site_workshop:
            std_txt = f"{std_txt} ({f.site_workshop})" if std_txt != _DASH else f.site_workshop
        ws.set_cell(r, 1, cat_tr.get(f.category, f.category), style=_s("txt_center", alt))
        ws.set_cell(r, 2, f.display_name, style=_s("txt_bold", alt))
        ws.set_cell(r, 3, _DASH, style=_s("dash_center", alt))
        ws.set_cell(r, 4, _DASH, style=_s("dash_center", alt))
        ws.set_cell(r, 5, f.piece_count, style=_s("int_center", alt))
        ws.set_cell(r, 6, _DASH, style=_s("dash_center", alt))
        ws.set_cell(r, 7, _DASH, style=_s("dash_center", alt))
        ws.set_cell(r, 8, _DASH, style=_s("dash_center", alt))
        ws.set_cell(r, 9, _DASH, style=_s("dash_center", alt))
        ws.set_cell(r, 10, std_txt, style=_s("txt_center", alt))
        r += 1

    # 2. Modeled Nut_m* nuts (exact Net & Gross kg in Col F & H)
    for nm in result.nut_m_rows:
        alt = row_idx % 2 == 1
        row_idx += 1
        ws.set_row_height(r, 22)
        ws.set_cell(r, 1, "Somun", style=_s("txt_center", alt))
        ws.set_cell(r, 2, nm.display_name, style=_s("txt_bold", alt))
        ws.set_cell(r, 3, _DASH, style=_s("dash_center", alt))
        ws.set_cell(r, 4, _DASH, style=_s("dash_center", alt))
        ws.set_cell(r, 5, nm.piece_count, style=_s("int_center", alt))
        ws.set_cell(r, 6, round(nm.proj_net_kg, 2), style=_s("num_2", alt))
        ws.set_cell(r, 7, _DASH, style=_s("dash_center", alt))
        ws.set_cell(r, 8, round(nm.gross_kg, 2), style=_s("num_2", alt))
        ws.set_cell(r, 9, _DASH, style=_s("dash_center", alt))
        ws.set_cell(r, 10, nm.material or _DASH, style=_s("txt_center", alt))
        r += 1

    # 3. Gijon 1m Ordering + Cut Pieces
    cut_map: dict[str, list] = {}
    for cp in result.gijon_cut_pieces:
        cut_map.setdefault(cp.profile, []).append(cp)

    for g in result.gijon_summaries:
        alt = row_idx % 2 == 1
        row_idx += 1
        ws.set_row_height(r, 23)
        ws.set_cell(r, 1, "Gijon (1m)", style="badge_ok")
        ws.set_cell(r, 2, f"{g.profile} Gijon ({g.bar_length_m:g}m Boy)", style=_s("txt_bold", alt))
        ws.set_cell(r, 3, round(g.proj_len_m, 2), style=_s("num_2", alt))
        ws.set_cell(r, 4, round(g.stock_m, 2), style="input_num_1")
        ws.set_cell(
            r,
            5,
            g.bar_count_1m,
            style=_s("int_center", alt),
            formula=f"IF(OR(MAX(0,C{r}-D{r})<=0,I{r}<=0),0,CEILING(MAX(0,C{r}-D{r})/I{r},1))",
        )
        ws.set_cell(r, 6, round(g.proj_net_kg, 2), style=_s("num_2", alt))
        ws.set_cell(r, 7, round(g.unit_gross_kg_m, 2), style=_s("num_2", alt))
        ws.set_cell(
            r,
            8,
            round(g.order_gross_kg, 2),
            style=_s("num_1_bold", alt),
            formula=f"E{r}*I{r}*G{r}",
        )
        ws.set_cell(r, 9, round(g.bar_length_m, 2), style="input_num_1")
        ws.set_cell(r, 10, g.material or _DASH, style=_s("txt_center", alt))
        r += 1

        for cp in cut_map.get(g.profile, []):
            ws.set_row_height(r, 20)
            len_txt = (
                f"{int(cp.cut_length_mm)}"
                if abs(cp.cut_length_mm - round(cp.cut_length_mm)) < 1e-6
                else f"{cp.cut_length_mm:g}"
            )
            ws.set_cell(r, 1, "Kesim", style="subrow_center")
            ws.set_cell(r, 2, f"↳ {cp.profile} Kesim Boyu: {len_txt} mm", style="subrow_txt")
            ws.set_cell(r, 3, round(cp.total_len_m, 2), style="subrow_num_2")
            ws.set_cell(r, 4, _DASH, style="subrow_center")
            ws.set_cell(r, 5, cp.piece_count, style="subrow_int")
            ws.set_cell(r, 6, _DASH, style="subrow_center")
            ws.set_cell(r, 7, _DASH, style="subrow_center")
            ws.set_cell(r, 8, _DASH, style="subrow_center")
            ws.set_cell(r, 9, _DASH, style="subrow_center")
            ws.set_cell(r, 10, cp.material or _DASH, style="subrow_center")
            r += 1

    if r == start_row:
        ws.set_row_height(r, 22)
        ws.set_cell(r, 1, "Kayıt yok", style="txt_muted")
        for c_i in range(2, 11):
            ws.set_cell(r, c_i, _DASH, style="dash_center")
        end_row = r
        r += 1
    else:
        end_row = r - 1

    tot_row = r
    ws.set_row_height(tot_row, 26)
    ws.set_cell(tot_row, 1, "TOPLAM", style="total_txt")
    ws.set_cell(tot_row, 2, "BAĞLANTI ELEMANLARI TOPLAMI", style="total_txt")
    ws.set_cell(tot_row, 3, round(result.totals.gijon_proj_len_m, 2), style="total_num_1")
    ws.set_cell(
        tot_row,
        4,
        round(result.totals.gijon_stock_m, 2),
        style="total_num_1",
        formula=f"SUM(D{start_row}:D{end_row})",
    )
    ws.set_cell(tot_row, 5, "", style="total_txt")
    ws.set_cell(
        tot_row,
        6,
        round(result.totals.fastener_parts_net_kg, 2),
        style="total_num_2",
        formula=f"SUM(F{start_row}:F{end_row})",
    )
    ws.set_cell(tot_row, 7, "", style="total_txt")
    ws.set_cell(
        tot_row,
        8,
        round(result.totals.fastener_parts_order_gross_kg, 2),
        style="total_num_2",
        formula=f"SUM(H{start_row}:H{end_row})",
    )
    ws.set_cell(tot_row, 9, "", style="total_txt")
    ws.set_cell(tot_row, 10, "", style="total_txt")

    widths = [12, 32, 12, 11, 13, 14, 12, 16, 13, 18]
    for c_i, w in enumerate(widths, start=1):
        ws.set_col_width(c_i, w, force=True)
    ws.set_freeze_panes(row=4)
    return tot_row


def _build_cost_paint_sheet(
    ws: WorksheetWriter,
    dataset: TeklaDataset,
    result: CalculationResult,
    rules: RuleSettings,
) -> int:
    """Surface area (paint m²) & optional proposal pricing sheet."""
    curr = rules.currency
    ws.landscape = False
    ws.set_cell(1, 1, "BOYA YÜZEY ALANI VE TAHMİNİ MALİYET TABLOSU", style="banner")
    ws.merge_cells(1, 1, 1, 6)
    ws.fill_range_style(1, 1, 1, 6, "banner")
    ws.set_row_height(1, 30)

    proj_lbl = dataset.metadata.title2 or dataset.metadata.project_name or "-"
    ws.set_cell(
        2,
        1,
        f"Proje: {proj_lbl}   |   Para Birimi: {curr}   |   Sarı hücrelere birim fiyat girilebilir.",
        style="txt_muted",
    )
    ws.merge_cells(2, 1, 2, 6)
    ws.fill_range_style(2, 1, 2, 6, "txt_muted")
    ws.set_row_height(2, 20)

    headers = [
        "Grup",
        "Kalem / Profil",
        "Boya Alanı (m²)",
        "Sipariş Brüt (kg)",
        f"Birim Fiyat ({curr}/kg)",
        f"Tahmini Tutar ({curr})",
    ]
    ws.set_row_height(4, 28)
    for c_i, h in enumerate(headers, start=1):
        ws.set_cell(4, c_i, h, style="head")

    start_row = 5
    r = start_row
    idx = 0

    for row_obj in result.profile_rows + result.purlin_rows:
        alt = idx % 2 == 1
        idx += 1
        ws.set_row_height(r, 22)
        grp = "Aşık" if row_obj.group_code == "3_ASIK" else "Profil"
        ws.set_cell(r, 1, grp, style=_s("txt_center", alt))
        ws.set_cell(r, 2, row_obj.display_name, style=_s("txt_bold", alt))
        ws.set_cell(r, 3, round(row_obj.area_m2, 2), style=_s("num_2", alt))
        ws.set_cell(r, 4, round(row_obj.order_gross_kg, 2), style=_s("num_1", alt))
        ws.set_cell(r, 5, round(row_obj.unit_price, 2), style="input_num_2")
        ws.set_cell(r, 6, round(row_obj.total_cost, 2), style=_s("num_2", alt), formula=f"D{r}*E{r}")
        r += 1

    ps = result.plate_summary
    if ps.piece_count > 0:
        alt = idx % 2 == 1
        idx += 1
        ws.set_row_height(r, 22)
        ws.set_cell(r, 1, "Plaka", style=_s("txt_center", alt))
        ws.set_cell(r, 2, ps.display_name, style=_s("txt_bold", alt))
        ws.set_cell(r, 3, round(ps.area_m2, 2), style=_s("num_2", alt))
        ws.set_cell(r, 4, round(ps.order_gross_kg, 2), style=_s("num_1", alt))
        # The total is a live D*E formula, so E must be the average price behind ps.total_cost
        avg_price = ps.total_cost / ps.order_gross_kg if ps.order_gross_kg > 0 else ps.unit_price
        ws.set_cell(r, 5, round(avg_price, 6), style="input_num_2")
        ws.set_cell(r, 6, round(ps.total_cost, 2), style=_s("num_2", alt), formula=f"D{r}*E{r}")
        r += 1

    for g in result.gijon_summaries:
        alt = idx % 2 == 1
        idx += 1
        ws.set_row_height(r, 22)
        ws.set_cell(r, 1, "Gijon", style=_s("txt_center", alt))
        ws.set_cell(r, 2, f"{g.profile} Gijon", style=_s("txt_bold", alt))
        ws.set_cell(r, 3, round(g.area_m2, 2), style=_s("num_2", alt))
        ws.set_cell(r, 4, round(g.order_gross_kg, 2), style=_s("num_1", alt))
        ws.set_cell(r, 5, round(g.unit_price, 2), style="input_num_2")
        ws.set_cell(r, 6, round(g.total_cost, 2), style=_s("num_2", alt), formula=f"D{r}*E{r}")
        r += 1

    for nm in result.nut_m_rows:
        alt = idx % 2 == 1
        idx += 1
        ws.set_row_height(r, 22)
        ws.set_cell(r, 1, "Somun", style=_s("txt_center", alt))
        ws.set_cell(r, 2, nm.display_name, style=_s("txt_bold", alt))
        ws.set_cell(r, 3, _DASH, style=_s("dash_center", alt))
        ws.set_cell(r, 4, round(nm.gross_kg, 2), style=_s("num_1", alt))
        ws.set_cell(r, 5, round(nm.unit_price, 2), style="input_num_2")
        ws.set_cell(r, 6, round(nm.total_cost, 2), style=_s("num_2", alt), formula=f"D{r}*E{r}")
        r += 1

    if r == start_row:
        ws.set_row_height(r, 22)
        ws.set_cell(r, 1, "Kayıt yok", style="txt_muted")
        for c_i in range(2, 7):
            ws.set_cell(r, c_i, _DASH, style="dash_center")
        end_row = r
        r += 1
    else:
        end_row = r - 1

    tot_row = r
    ws.set_row_height(tot_row, 26)
    ws.set_cell(tot_row, 1, "TOPLAM", style="total_txt")
    ws.set_cell(tot_row, 2, "BOYA VE MALİYET TOPLAMI", style="total_txt")
    ws.set_cell(
        tot_row,
        3,
        round(result.totals.total_area_m2, 2),
        style="total_num_2",
        formula=f"SUM(C{start_row}:C{end_row})",
    )
    ws.set_cell(
        tot_row,
        4,
        round(result.totals.project_total_order_gross_kg, 2),
        style="total_num_1",
        formula=f"SUM(D{start_row}:D{end_row})",
    )
    ws.set_cell(tot_row, 5, "", style="total_txt")
    ws.set_cell(
        tot_row,
        6,
        round(result.totals.total_estimated_cost, 2),
        style="total_num_2",
        formula=f"SUM(F{start_row}:F{end_row})",
    )

    widths = [13, 28, 16, 17, 17, 19]
    for c_i, w in enumerate(widths, start=1):
        ws.set_col_width(c_i, w, force=True)
    ws.set_freeze_panes(row=4)
    return tot_row


def _build_main_sheet(
    ws: WorksheetWriter,
    dataset: TeklaDataset,
    result: CalculationResult,
    *,
    plate_tot_row: int,
    fast_tot_row: int,
    cost_tot_row: int,
    company: CompanyProfile | None = None,
    lang: str = "tr",
) -> None:
    """Executive A4-fit 10-column (A..J) proposal summary with Ticari Boy col I & Kalite col J."""
    ws.landscape = True
    meta = dataset.metadata
    comp = company or CompanyProfile()
    comp_name = comp.company_name.strip()

    # Row 1: Deep Navy Title Banner
    base_banner = t("xls_banner_main", lang)
    banner_txt = f"{comp_name}  —  {base_banner}" if comp_name else base_banner
    ws.set_cell(1, 1, banner_txt, style="banner")
    ws.merge_cells(1, 1, 1, 10)
    ws.fill_range_style(1, 1, 1, 10, "banner")
    ws.set_row_height(1, 32)

    # Row 2: Project Metadata Strip (TITLE2 = Proje, TITLE1 = İçerik/Aşama)
    ws.set_row_height(2, 22)
    proj_lbl = meta.title2 or meta.project_name or _DASH
    content_lbl = meta.title1 or f"{meta.scope or 'RAPOR'} ({meta.tekla_version or 'Tekla'})"
    ws.set_cell(2, 1, t("pdf_project", lang), style="info_lbl")
    ws.set_cell(2, 2, proj_lbl, style="info_val")
    ws.merge_cells(2, 2, 2, 4)
    ws.fill_range_style(2, 2, 2, 4, "info_val")

    ws.set_cell(2, 5, t("pdf_date", lang), style="info_lbl")
    ws.set_cell(2, 6, meta.report_date or _DASH, style="info_val")

    ws.set_cell(2, 7, t("xls_content", lang), style="info_lbl")
    ws.set_cell(2, 8, content_lbl, style="info_val")
    ws.merge_cells(2, 8, 2, 10)
    ws.fill_range_style(2, 8, 2, 10, "info_val")

    # Row 3: Company Contact Strip (if configured) or compact spacer
    if comp.contact_line:
        ws.set_row_height(3, 20)
        ws.set_cell(3, 1, comp.contact_line, style="txt_muted")
        ws.merge_cells(3, 1, 3, 10)
        ws.fill_range_style(3, 1, 3, 10, "txt_muted")
    else:
        ws.set_row_height(3, 10)

    # Rows 4-5: 4 Executive KPI Cards spanning A..J
    ws.set_row_height(4, 20)
    ws.set_row_height(5, 26)
    kpi_defs = [
        (1, 3, "PROJE NET AĞIRLIĞI (kg)"),
        (4, 6, "SİPARİŞ BRÜT AĞIRLIĞI (kg)"),
        (7, 8, "PLAKA (NET / BRÜT kg)"),
        (9, 10, "TOPLAM BOYA ALANI (m²)"),
    ]
    for c1, c2, lbl in kpi_defs:
        ws.set_cell(4, c1, lbl, style="kpi_lbl")
        ws.merge_cells(4, c1, 4, c2)
        ws.fill_range_style(4, c1, 4, c2, "kpi_lbl")

    ws.set_row_height(6, 12)

    # Row 7: Section 1 Title
    ws.set_row_height(7, 24)
    ws.set_cell(7, 1, "1. ÇELİK PROFİL, AŞIK VE PLAKA METRAJ LİSTESİ", style="section_hdr")
    ws.merge_cells(7, 1, 7, 10)
    ws.fill_range_style(7, 1, 7, 10, "section_hdr")

    # Row 8: Table 1 Column Headers — Ticari Boy (I) second-to-last, Kalite (J) LAST!
    headers = [
        "Profil / Malzeme",
        "Gereken (m)",
        "Eldeki Stok (m/kg)",
        "Boy Adedi",
        "Sipariş (m)",
        "Birim (kg/m)",
        "Proje Net (kg)",
        "Sipariş Brüt (kg)",
        "Ticari Boy (m)",
        "Kalite",
    ]
    ws.set_row_height(8, 28)
    for c_i, h in enumerate(headers, start=1):
        ws.set_cell(8, c_i, h, style="head")

    data_start = 9
    r = data_start
    row_idx = 0

    for row_obj in result.profile_rows + result.purlin_rows:
        alt = row_idx % 2 == 1
        row_idx += 1
        ws.set_row_height(r, 22)
        ws.set_cell(r, 1, row_obj.display_name, style=_s("txt_bold", alt))
        ws.set_cell(r, 2, round(row_obj.proj_len_m, 2), style=_s("num_1", alt))
        ws.set_cell(r, 3, round(row_obj.stock_m, 2), style="input_num_1")

        if row_obj.commercial_bar_m > 1e-6:
            ws.set_cell(
                r,
                4,
                row_obj.bar_count,
                style=_s("int_center", alt),
                formula=f"IF(OR(MAX(0,B{r}-C{r})<=0,I{r}<=0),0,CEILING(MAX(0,B{r}-C{r})/I{r},1))",
            )
            ws.set_cell(
                r,
                5,
                round(row_obj.order_len_m, 2),
                style=_s("num_1", alt),
                formula=f"IF(I{r}>0,D{r}*I{r},MAX(0,B{r}-C{r}))",
            )
            ws.set_cell(r, 9, round(row_obj.commercial_bar_m, 2), style="input_num_1")
        else:
            ws.set_cell(r, 4, _DASH, style=_s("dash_center", alt))
            ws.set_cell(
                r,
                5,
                round(row_obj.order_len_m, 2),
                style=_s("num_1", alt),
                formula=f"MAX(0,B{r}-C{r})",
            )
            ws.set_cell(r, 9, _DASH, style=_s("dash_center", alt))

        ws.set_cell(r, 6, round(row_obj.unit_gross_kg_m, 2), style=_s("num_2", alt))
        ws.set_cell(r, 7, round(row_obj.proj_net_kg, 2), style=_s("num_1", alt))
        ws.set_cell(
            r,
            8,
            round(row_obj.order_gross_kg, 2),
            style=_s("num_1_bold", alt),
            formula=f"E{r}*F{r}",
        )
        ws.set_cell(r, 10, row_obj.material or _DASH, style=_s("txt_center", alt))
        r += 1

    # Plates Row ("Plaka Kesimleri" — no "(Toplam)")
    ps = result.plate_summary
    alt = row_idx % 2 == 1
    ws.set_row_height(r, 23)
    ws.set_cell(r, 1, ps.display_name, style=_s("txt_bold", alt))
    ws.set_cell(r, 2, _DASH, style=_s("dash_center", alt))
    ws.set_cell(r, 3, round(ps.global_stock_kg, 2), style="input_num_1")
    ws.set_cell(r, 4, _DASH, style=_s("dash_center", alt))
    ws.set_cell(r, 5, _DASH, style=_s("dash_center", alt))
    ws.set_cell(r, 6, _DASH, style=_s("dash_center", alt))
    ws.set_cell(
        r,
        7,
        round(ps.proj_net_kg, 2),
        style=_s("num_1", alt),
        formula=f"Plaka_Detay!C{plate_tot_row}",
    )
    ws.set_cell(
        r,
        8,
        round(ps.order_gross_kg, 2),
        style=_s("num_1_bold", alt),
        formula=f"MAX(0,Plaka_Detay!G{plate_tot_row}-C{r})",
    )
    ws.set_cell(r, 9, _DASH, style=_s("dash_center", alt))
    ws.set_cell(r, 10, "Detayda", style=_s("txt_center", alt))
    data_end = r

    # Single Clean GENEL TOPLAM Row
    grand_row = data_end + 1
    ws.set_row_height(grand_row, 26)
    ws.set_cell(grand_row, 1, "GENEL TOPLAM", style="total_txt")
    ws.set_cell(
        grand_row,
        2,
        round(result.totals.profiles_proj_len_m, 2),
        style="total_num_1",
        formula=f"SUM(B{data_start}:B{data_end})",
    )
    ws.set_cell(grand_row, 3, "", style="total_txt")
    ws.set_cell(
        grand_row,
        4,
        result.totals.profiles_bar_count,
        style="total_int_center",
        formula=f"SUM(D{data_start}:D{data_end})",
    )
    ws.set_cell(
        grand_row,
        5,
        round(result.totals.profiles_order_len_m, 2),
        style="total_num_1",
        formula=f"SUM(E{data_start}:E{data_end})",
    )
    ws.set_cell(grand_row, 6, "", style="total_txt")
    ws.set_cell(
        grand_row,
        7,
        round(result.totals.project_total_net_kg, 2),
        style="total_num_1",
        formula=f"SUM(G{data_start}:G{data_end})+Baglanti_Elemanlari!F{fast_tot_row}",
    )
    ws.set_cell(
        grand_row,
        8,
        round(result.totals.project_total_order_gross_kg, 2),
        style="total_num_1",
        formula=f"SUM(H{data_start}:H{data_end})+Baglanti_Elemanlari!H{fast_tot_row}",
    )
    ws.set_cell(grand_row, 9, "", style="total_txt")
    ws.set_cell(grand_row, 10, "", style="total_txt")

    # Wire KPI Card Values on Row 5
    ws.set_cell(5, 1, round(result.totals.project_total_net_kg, 1), style="kpi_num_1", formula=f"G{grand_row}")
    ws.merge_cells(5, 1, 5, 3)
    ws.fill_range_style(5, 1, 5, 3, "kpi_num_1")

    ws.set_cell(5, 4, round(result.totals.project_total_order_gross_kg, 1), style="kpi_num_1", formula=f"H{grand_row}")
    ws.merge_cells(5, 4, 5, 6)
    ws.fill_range_style(5, 4, 5, 6, "kpi_num_1")

    p_net_tr = f"{ps.proj_net_kg:,.1f}".replace(",", "_").replace(".", ",").replace("_", ".")
    p_grs_tr = f"{ps.order_gross_kg:,.1f}".replace(",", "_").replace(".", ",").replace("_", ".")
    ws.set_cell(5, 7, f"{p_net_tr} / {p_grs_tr}", style="kpi_val")
    ws.merge_cells(5, 7, 5, 8)
    ws.fill_range_style(5, 7, 5, 8, "kpi_val")

    ws.set_cell(
        5,
        9,
        round(result.totals.total_area_m2, 2),
        style="kpi_num_1",
        formula=f"Boya_ve_Maliyet!C{cost_tot_row}",
    )
    ws.merge_cells(5, 9, 5, 10)
    ws.fill_range_style(5, 9, 5, 10, "kpi_num_1")

    # =========================================================================
    # TABLO 2: BAĞLANTI ELEMANLARI (A..J, Standart / Kalite LAST in I:J)
    # =========================================================================
    ws.set_row_height(grand_row + 1, 14)
    sec2_row = grand_row + 2
    ws.set_row_height(sec2_row, 24)
    ws.set_cell(sec2_row, 1, "2. BAĞLANTI ELEMANLARI (CIVATA, SOMUN, PUL VE GİJON)", style="section_hdr")
    ws.merge_cells(sec2_row, 1, sec2_row, 10)
    ws.fill_range_style(sec2_row, 1, sec2_row, 10, "section_hdr")

    hdr2_row = sec2_row + 1
    ws.set_row_height(hdr2_row, 26)
    ws.set_cell(hdr2_row, 1, "Tür", style="head")
    ws.set_cell(hdr2_row, 2, "Bağlantı Elemanı / Tanım", style="head")
    ws.merge_cells(hdr2_row, 2, hdr2_row, 5)
    ws.fill_range_style(hdr2_row, 2, hdr2_row, 5, "head")
    ws.set_cell(hdr2_row, 6, "Miktar", style="head")
    ws.set_cell(hdr2_row, 7, "Birim", style="head")
    ws.set_cell(hdr2_row, 8, "Ağırlık (kg)", style="head")
    ws.set_cell(hdr2_row, 9, "Standart / Kalite", style="head")
    ws.merge_cells(hdr2_row, 9, hdr2_row, 10)
    ws.fill_range_style(hdr2_row, 9, hdr2_row, 10, "head")

    rr = hdr2_row + 1
    f_idx = 0
    cat_tr = {"CIVATA": "Cıvata", "SOMUN": "Somun", "PUL": "Pul"}

    def _write_fast_summary_row(
        typ: str,
        name: str,
        qty: int,
        unit: str,
        weight_kg: float | None,
        std: str,
        *,
        is_sub: bool = False,
        is_badge: bool = False,
    ) -> None:
        nonlocal rr, f_idx
        if is_sub:
            ws.set_row_height(rr, 20)
            ws.set_cell(rr, 1, typ, style="subrow_center")
            ws.set_cell(rr, 2, name, style="subrow_txt")
            ws.merge_cells(rr, 2, rr, 5)
            ws.fill_range_style(rr, 2, rr, 5, "subrow_txt")
            ws.set_cell(rr, 6, qty, style="subrow_int")
            ws.set_cell(rr, 7, unit, style="subrow_center")
            if weight_kg is not None and weight_kg > 1e-6:
                ws.set_cell(rr, 8, round(weight_kg, 2), style="subrow_num_2")
            else:
                ws.set_cell(rr, 8, _DASH, style="subrow_center")
            ws.set_cell(rr, 9, std, style="subrow_center")
            ws.merge_cells(rr, 9, rr, 10)
            ws.fill_range_style(rr, 9, rr, 10, "subrow_center")
        else:
            alt = f_idx % 2 == 1
            f_idx += 1
            ws.set_row_height(rr, 22)
            ws.set_cell(rr, 1, typ, style="badge_ok" if is_badge else _s("txt_center", alt))
            ws.set_cell(rr, 2, name, style=_s("txt_bold", alt))
            ws.merge_cells(rr, 2, rr, 5)
            ws.fill_range_style(rr, 2, rr, 5, _s("txt_bold", alt))
            ws.set_cell(rr, 6, qty, style=_s("int", alt))
            ws.set_cell(rr, 7, unit, style="badge_ok" if is_badge else _s("txt_center", alt))
            if weight_kg is not None and weight_kg > 1e-6:
                ws.set_cell(rr, 8, round(weight_kg, 2), style=_s("num_2", alt))
            else:
                ws.set_cell(rr, 8, _DASH, style=_s("dash_center", alt))
            ws.set_cell(rr, 9, std, style=_s("txt_center", alt))
            ws.merge_cells(rr, 9, rr, 10)
            ws.fill_range_style(rr, 9, rr, 10, _s("txt_center", alt))
        rr += 1

    for f in result.fastener_rows:
        std_txt = f.standard or _DASH
        if f.site_workshop:
            std_txt = f"{std_txt} ({f.site_workshop})" if std_txt != _DASH else f.site_workshop
        _write_fast_summary_row(
            cat_tr.get(f.category, f.category),
            f.display_name,
            f.piece_count,
            "Adet",
            f.weight_kg if f.weight_kg > 1e-6 else None,
            std_txt,
        )

    for nm in result.nut_m_rows:
        _write_fast_summary_row(
            "Somun",
            nm.display_name,
            nm.piece_count,
            "Adet",
            nm.proj_net_kg,
            nm.material or _DASH,
        )

    cut_map: dict[str, list] = {}
    for cp in result.gijon_cut_pieces:
        cut_map.setdefault(cp.profile, []).append(cp)

    for g in result.gijon_summaries:
        _write_fast_summary_row(
            "Gijon (1m)",
            f"{g.profile} Gijon ({g.bar_length_m:g}m Boy — Toplam: {g.proj_len_m:.2f} m)",
            g.bar_count_1m,
            f"Boy ({g.bar_length_m:g}m)",
            g.order_gross_kg,
            g.material or _DASH,
            is_badge=True,
        )
        for cp in cut_map.get(g.profile, []):
            len_txt = (
                f"{int(cp.cut_length_mm)}"
                if abs(cp.cut_length_mm - round(cp.cut_length_mm)) < 1e-6
                else f"{cp.cut_length_mm:g}"
            )
            _write_fast_summary_row(
                "Kesim",
                f"↳ {cp.profile} Kesim Boyu: {len_txt} mm",
                cp.piece_count,
                "Parça",
                cp.net_kg,
                cp.material or _DASH,
                is_sub=True,
            )

    if comp.has_any_info:
        rr += 1
        ws.set_row_height(rr, 22)
        ws.set_cell(rr, 1, t("xls_sec_company", lang), style="section_hdr")
        ws.merge_cells(rr, 1, rr, 10)
        ws.fill_range_style(rr, 1, rr, 10, "section_hdr")
        rr += 1

        ws.set_row_height(rr, 22)
        ws.set_cell(rr, 1, t("xls_firm", lang), style="info_lbl")
        ws.set_cell(rr, 2, comp_name or _DASH, style="info_val")
        ws.merge_cells(rr, 2, rr, 5)
        ws.fill_range_style(rr, 2, rr, 5, "info_val")

        ws.set_cell(rr, 6, t("xls_signatory", lang), style="info_lbl")
        sig_txt = " — ".join(
            p for p in (comp.signatory_name.strip(), comp.signatory_title.strip()) if p
        ) or _DASH
        ws.set_cell(rr, 7, sig_txt, style="info_val")
        ws.merge_cells(rr, 7, rr, 10)
        ws.fill_range_style(rr, 7, rr, 10, "info_val")
        rr += 1

        if comp.contact_line:
            ws.set_row_height(rr, 20)
            ws.set_cell(rr, 1, t("xls_contact", lang), style="info_lbl")
            ws.set_cell(rr, 2, comp.contact_line, style="info_val")
            ws.merge_cells(rr, 2, rr, 10)
            ws.fill_range_style(rr, 2, rr, 10, "info_val")
            rr += 1

    widths = [24, 13, 15, 11, 13, 12, 15, 16, 13, 13]
    for c_i, w in enumerate(widths, start=1):
        ws.set_col_width(c_i, w, force=True)
    ws.set_freeze_panes(row=8)


def _build_raw_sheet(
    ws: WorksheetWriter,
    result: CalculationResult,
    rules: RuleSettings,
) -> None:
    ws.landscape = True
    ws.set_cell(1, 1, "HAM PARÇA LİSTESİ (DENETİM KAYITLARI)", style="banner")
    ws.merge_cells(1, 1, 1, 14)
    ws.fill_range_style(1, 1, 1, 14, "banner")
    ws.set_row_height(1, 28)

    headers = [
        "Grup",
        "Profil",
        "İsim",
        "Class",
        "Faz",
        "Parça Poz",
        "Montaj Poz",
        "Adet",
        "Boy (mm)",
        "Net (kg)",
        "Brüt (kg)",
        "kg/m",
        "Boya (m²)",
        "Kalite",
    ]
    ws.set_row_height(2, 26)
    for c_i, h in enumerate(headers, start=1):
        ws.set_cell(2, c_i, h, style="head")

    r = 3
    for idx, p in enumerate(result.filtered_parts):
        alt = idx % 2 == 1
        ws.set_row_height(r, 20)
        cat = classify_part(p, rules)
        ws.set_cell(r, 1, _CAT_LABELS.get(cat, cat), style=_s("txt_center", alt))
        ws.set_cell(r, 2, p.profile, style=_s("txt_bold", alt))
        ws.set_cell(r, 3, p.name or _DASH, style=_s("txt", alt))
        ws.set_cell(r, 4, p.part_class or _DASH, style=_s("txt_center", alt))
        ws.set_cell(r, 5, p.phase or _DASH, style=_s("txt_center", alt))
        ws.set_cell(r, 6, p.part_pos or _DASH, style=_s("txt_center", alt))
        ws.set_cell(r, 7, p.assembly_pos or _DASH, style=_s("txt_center", alt))
        ws.set_cell(r, 8, p.qty, style=_s("int", alt))
        ws.set_cell(r, 9, round(p.length_mm, 1), style=_s("num_1", alt))
        ws.set_cell(r, 10, round(p.weight_net_kg, 2), style=_s("num_2", alt))
        ws.set_cell(r, 11, round(p.weight_gross_kg, 2), style=_s("num_2", alt))
        ws.set_cell(r, 12, round(p.weight_m, 2), style=_s("num_2", alt))
        ws.set_cell(r, 13, round(p.area_mm2 / 1_000_000.0, 2), style=_s("num_2", alt))
        ws.set_cell(r, 14, p.material or _DASH, style=_s("txt_center", alt))
        r += 1

    if r > 3:
        ws.set_auto_filter(2, 1, r - 1, 14)
    widths = [13, 18, 16, 8, 7, 11, 11, 8, 11, 11, 11, 9, 11, 11]
    for c_i, w in enumerate(widths, start=1):
        ws.set_col_width(c_i, w, force=True)
    ws.set_freeze_panes(row=2)


# =============================================================================
# Dedicated Shop-Floor Cutting List Exporter (3 Sheets: All / Straight / Angled)
# =============================================================================


def _group_rows_by_profile(rows: list[CuttingListRow]) -> list[CuttingProfileGroup]:
    by_p: dict[str, list[CuttingListRow]] = {}
    for row in rows:
        by_p.setdefault(row.profile, []).append(row)
    groups: list[CuttingProfileGroup] = []
    for prof in sorted(by_p.keys(), key=lambda s: s.upper()):
        g_rows = by_p[prof]
        mats = sorted({x.material for x in g_rows if x.material})
        groups.append(
            CuttingProfileGroup(
                profile=prof,
                material=", ".join(mats),
                rows=g_rows,
                total_qty=sum(x.qty for x in g_rows),
                total_length_mm=sum(x.length_mm * x.qty for x in g_rows),
                total_weight_kg=sum(x.total_weight_kg for x in g_rows),
                angled_qty=sum(x.qty for x in g_rows if x.is_angled),
                straight_qty=sum(x.qty for x in g_rows if not x.is_angled),
            )
        )
    return groups


def _fmt_end_angles(ay: float, az: float) -> str:
    parts: list[str] = []
    if abs(ay) > 0.05:
        parts.append(f"Y:{abs(ay):g}°")
    if abs(az) > 0.05:
        parts.append(f"Z:{abs(az):g}°")
    return " / ".join(parts) if parts else _DASH


def export_cutting_list_to_xlsx(
    dataset: TeklaDataset,
    cut_result: CuttingListResult,
    out_path: str | Path,
) -> Path:
    """Export shop-ready 3-sheet Cutting List workbook (All, Straight/Açısız, Angled/Açılı)."""
    wb = WorkbookWriter()
    ws_all = wb.add_sheet("Kesim_Listesi_Tumu")
    ws_straight = wb.add_sheet("Acisiz_Duz_Kesimler")
    ws_angled = wb.add_sheet("Acili_Kesimler")

    _build_cutting_standard_sheet(
        ws_all,
        dataset,
        _group_rows_by_profile(cut_result.all_rows),
        banner="KESİM LİSTESİ (TÜM PARÇALAR — AÇILI & DÜZ)",
        total_straight=cut_result.straight_qty,
        total_angled=cut_result.angled_qty,
    )
    _build_cutting_standard_sheet(
        ws_straight,
        dataset,
        _group_rows_by_profile(cut_result.straight_rows),
        banner="DÜZ (AÇISIZ) KESİM LİSTESİ",
        total_straight=cut_result.straight_qty,
        total_angled=0,
    )
    _build_cutting_angled_sheet(
        ws_angled,
        dataset,
        _group_rows_by_profile(cut_result.angled_rows),
    )

    return wb.save(out_path)


def _build_cutting_standard_sheet(
    ws: WorksheetWriter,
    dataset: TeklaDataset,
    groups: list[CuttingProfileGroup],
    *,
    banner: str,
    total_straight: int,
    total_angled: int,
) -> None:
    ws.landscape = True
    meta = dataset.metadata
    proj_lbl = meta.title2 or meta.project_name or _DASH
    stage_lbl = meta.title1 or meta.scope or _DASH

    ws.set_cell(1, 1, banner, style="banner")
    ws.merge_cells(1, 1, 1, 7)
    ws.fill_range_style(1, 1, 1, 7, "banner")
    ws.set_row_height(1, 32)

    ws.set_row_height(2, 22)
    ws.set_cell(2, 1, "Proje", style="info_lbl")
    ws.set_cell(2, 2, proj_lbl, style="info_val")
    ws.merge_cells(2, 2, 2, 3)
    ws.fill_range_style(2, 2, 2, 3, "info_val")

    ws.set_cell(2, 4, "Aşama", style="info_lbl")
    ws.set_cell(2, 5, stage_lbl, style="info_val")

    ws.set_cell(2, 6, "Tarih", style="info_lbl")
    ws.set_cell(2, 7, meta.report_date or _DASH, style="info_val")

    ws.set_row_height(3, 10)
    ws.set_row_height(4, 20)
    ws.set_row_height(5, 25)

    tot_qty = sum(g.total_qty for g in groups)
    tot_wt = sum(g.total_weight_kg for g in groups)

    for c1, c2, lbl in (
        (1, 2, "TOPLAM PARÇA (ADET)"),
        (3, 4, "DÜZ KESİM (ADET)"),
        (5, 5, "AÇILI KESİM (ADET)"),
        (6, 7, "TOPLAM AĞIRLIK (kg)"),
    ):
        ws.set_cell(4, c1, lbl, style="kpi_lbl")
        if c2 > c1:
            ws.merge_cells(4, c1, 4, c2)
        ws.fill_range_style(4, c1, 4, c2, "kpi_lbl")

    ws.set_cell(5, 1, tot_qty, style="kpi_val")
    ws.merge_cells(5, 1, 5, 2)
    ws.fill_range_style(5, 1, 5, 2, "kpi_val")

    ws.set_cell(5, 3, total_straight, style="kpi_val")
    ws.merge_cells(5, 3, 5, 4)
    ws.fill_range_style(5, 3, 5, 4, "kpi_val")

    ws.set_cell(5, 5, total_angled, style="kpi_val")
    ws.fill_range_style(5, 5, 5, 5, "kpi_val")

    ws.set_cell(5, 6, round(tot_wt, 1), style="kpi_num_1")
    ws.merge_cells(5, 6, 5, 7)
    ws.fill_range_style(5, 6, 5, 7, "kpi_num_1")

    ws.set_row_height(6, 10)

    headers = [
        "Poz",
        "Adet",
        "Profil",
        "Uzunluk (mm)",
        "Açı / Kesim",
        "Tekil (kg)",
        "Toplam (kg)",
    ]
    ws.set_row_height(7, 28)
    for c_i, h in enumerate(headers, start=1):
        ws.set_cell(7, c_i, h, style="head")

    r = 8
    sub_rows: list[int] = []

    if groups:
        for grp in groups:
            grp_start = r
            for idx, item in enumerate(grp.rows):
                alt = idx % 2 == 1
                ws.set_row_height(r, 22)
                ws.set_cell(r, 1, item.part_pos or _DASH, style=_s("txt_center", alt))
                ws.set_cell(r, 2, item.qty, style=_s("int_center", alt))
                ws.set_cell(r, 3, item.profile, style=_s("txt_bold", alt))
                ws.set_cell(r, 4, round(item.length_mm, 1), style=_s("num_1", alt))
                ws.set_cell(
                    r,
                    5,
                    item.angle_summary,
                    style="badge_warn" if item.is_angled else _s("txt_center", alt),
                )
                ws.set_cell(r, 6, round(item.unit_weight_kg, 2), style=_s("num_2", alt))
                ws.set_cell(r, 7, round(item.total_weight_kg, 1), style=_s("num_1_bold", alt))
                r += 1
            grp_end = r - 1

            # Profile Subtotal Row
            ws.set_row_height(r, 23)
            ws.set_cell(r, 1, "Toplam", style="subtot_center")
            ws.set_cell(
                r,
                2,
                grp.total_qty,
                style="subtot_int",
                formula=f"SUM(B{grp_start}:B{grp_end})",
            )
            ws.set_cell(r, 3, grp.profile, style="subtot_txt")
            ws.set_cell(
                r,
                4,
                round(grp.total_length_mm, 1),
                style="subtot_num_1",
                formula=f"SUMPRODUCT(B{grp_start}:B{grp_end},D{grp_start}:D{grp_end})",
            )
            ws.set_cell(
                r,
                5,
                f"{grp.angled_qty} Açılı / {grp.straight_qty} Düz",
                style="subtot_center",
            )
            ws.set_cell(r, 6, "", style="subtot_txt")
            ws.set_cell(
                r,
                7,
                round(grp.total_weight_kg, 1),
                style="subtot_num_1",
                formula=f"SUM(G{grp_start}:G{grp_end})",
            )
            sub_rows.append(r)
            r += 1
    else:
        ws.set_row_height(r, 22)
        ws.set_cell(r, 1, "Bu kategoride kesim kaydı bulunmamaktadır.", style="txt_muted")
        for c_i in range(2, 8):
            ws.set_cell(r, c_i, _DASH, style="dash_center")
        r += 1

    # Grand Total
    grand_r = r
    ws.set_row_height(grand_r, 26)
    ws.set_cell(grand_r, 1, "GENEL TOPLAM", style="total_txt")
    if sub_rows:
        qty_f = "+".join(f"B{sr}" for sr in sub_rows)
        len_f = "+".join(f"D{sr}" for sr in sub_rows)
        wt_f = "+".join(f"G{sr}" for sr in sub_rows)
        ws.set_cell(grand_r, 2, tot_qty, style="total_int_center", formula=qty_f)
        ws.set_cell(grand_r, 3, "", style="total_txt")
        ws.set_cell(grand_r, 4, round(sum(g.total_length_mm for g in groups), 1), style="total_num_1", formula=len_f)
        ws.set_cell(grand_r, 5, "", style="total_txt")
        ws.set_cell(grand_r, 6, "", style="total_txt")
        ws.set_cell(grand_r, 7, round(tot_wt, 1), style="total_num_1", formula=wt_f)
        # Wire KPI cards to grand total row
        ws.set_cell(5, 1, tot_qty, style="kpi_val", formula=f"B{grand_r}")
        ws.set_cell(5, 6, round(tot_wt, 1), style="kpi_num_1", formula=f"G{grand_r}")
    else:
        ws.set_cell(grand_r, 2, 0, style="total_int_center")
        ws.set_cell(grand_r, 3, "", style="total_txt")
        ws.set_cell(grand_r, 4, 0.0, style="total_num_1")
        ws.set_cell(grand_r, 5, "", style="total_txt")
        ws.set_cell(grand_r, 6, "", style="total_txt")
        ws.set_cell(grand_r, 7, 0.0, style="total_num_1")

    widths = [14, 11, 24, 16, 22, 13, 15]
    for c_i, w in enumerate(widths, start=1):
        ws.set_col_width(c_i, w, force=True)
    ws.set_freeze_panes(row=7)


def _build_cutting_angled_sheet(
    ws: WorksheetWriter,
    dataset: TeklaDataset,
    groups: list[CuttingProfileGroup],
) -> None:
    """Dedicated Angled (AÇILI) sheet with explicit End 1 & End 2 Y/Z cut angle columns."""
    ws.landscape = True
    meta = dataset.metadata
    proj_lbl = meta.title2 or meta.project_name or _DASH
    stage_lbl = meta.title1 or meta.scope or _DASH

    ws.set_cell(1, 1, "AÇILI KESİM LİSTESİ (UÇ AÇI DETAYLI)", style="banner")
    ws.merge_cells(1, 1, 1, 8)
    ws.fill_range_style(1, 1, 1, 8, "banner")
    ws.set_row_height(1, 30)

    ws.set_cell(
        2,
        1,
        f"Proje: {proj_lbl}   |   Aşama / İçerik: {stage_lbl}   |   Tarih: {meta.report_date or '-'}",
        style="txt_muted",
    )
    ws.merge_cells(2, 1, 2, 8)
    ws.fill_range_style(2, 1, 2, 8, "txt_muted")
    ws.set_row_height(2, 20)

    headers = [
        "Poz",
        "Adet",
        "Profil",
        "Uzunluk (mm)",
        "Açı Özeti",
        "Uç 1 (Y° / Z°)",
        "Uç 2 (Y° / Z°)",
        "Toplam (kg)",
    ]
    ws.set_row_height(4, 28)
    for c_i, h in enumerate(headers, start=1):
        ws.set_cell(4, c_i, h, style="head")

    r = 5
    sub_rows: list[int] = []
    tot_qty = sum(g.total_qty for g in groups)
    tot_wt = sum(g.total_weight_kg for g in groups)

    if groups:
        for grp in groups:
            grp_start = r
            for idx, item in enumerate(grp.rows):
                alt = idx % 2 == 1
                ws.set_row_height(r, 22)
                ws.set_cell(r, 1, item.part_pos or _DASH, style=_s("txt_center", alt))
                ws.set_cell(r, 2, item.qty, style=_s("int_center", alt))
                ws.set_cell(r, 3, item.profile, style=_s("txt_bold", alt))
                ws.set_cell(r, 4, round(item.length_mm, 1), style=_s("num_1", alt))
                ws.set_cell(r, 5, item.angle_summary, style="badge_warn")
                ws.set_cell(r, 6, _fmt_end_angles(item.end1_angle_y, item.end1_angle_z), style=_s("txt_center", alt))
                ws.set_cell(r, 7, _fmt_end_angles(item.end2_angle_y, item.end2_angle_z), style=_s("txt_center", alt))
                ws.set_cell(r, 8, round(item.total_weight_kg, 1), style=_s("num_1_bold", alt))
                r += 1
            grp_end = r - 1

            ws.set_row_height(r, 23)
            ws.set_cell(r, 1, "Toplam", style="subtot_center")
            ws.set_cell(r, 2, grp.total_qty, style="subtot_int", formula=f"SUM(B{grp_start}:B{grp_end})")
            ws.set_cell(r, 3, f"{grp.profile} Açılı", style="subtot_txt")
            ws.set_cell(
                r,
                4,
                round(grp.total_length_mm, 1),
                style="subtot_num_1",
                formula=f"SUMPRODUCT(B{grp_start}:B{grp_end},D{grp_start}:D{grp_end})",
            )
            ws.set_cell(r, 5, "", style="subtot_txt")
            ws.set_cell(r, 6, "", style="subtot_txt")
            ws.set_cell(r, 7, "", style="subtot_txt")
            ws.set_cell(r, 8, round(grp.total_weight_kg, 1), style="subtot_num_1", formula=f"SUM(H{grp_start}:H{grp_end})")
            sub_rows.append(r)
            r += 1
    else:
        ws.set_row_height(r, 22)
        ws.set_cell(r, 1, "Açılı kesim kaydı bulunmamaktadır.", style="txt_muted")
        for c_i in range(2, 9):
            ws.set_cell(r, c_i, _DASH, style="dash_center")
        r += 1

    ws.set_row_height(r, 26)
    ws.set_cell(r, 1, "AÇILI TOPLAM", style="total_txt")
    if sub_rows:
        ws.set_cell(r, 2, tot_qty, style="total_int_center", formula="+".join(f"B{sr}" for sr in sub_rows))
        ws.set_cell(r, 3, "", style="total_txt")
        ws.set_cell(r, 4, round(sum(g.total_length_mm for g in groups), 1), style="total_num_1", formula="+".join(f"D{sr}" for sr in sub_rows))
        ws.set_cell(r, 5, "", style="total_txt")
        ws.set_cell(r, 6, "", style="total_txt")
        ws.set_cell(r, 7, "", style="total_txt")
        ws.set_cell(r, 8, round(tot_wt, 1), style="total_num_1", formula="+".join(f"H{sr}" for sr in sub_rows))
    else:
        ws.set_cell(r, 2, 0, style="total_int_center")
        ws.set_cell(r, 3, "", style="total_txt")
        ws.set_cell(r, 4, 0.0, style="total_num_1")
        ws.set_cell(r, 5, "", style="total_txt")
        ws.set_cell(r, 6, "", style="total_txt")
        ws.set_cell(r, 7, "", style="total_txt")
        ws.set_cell(r, 8, 0.0, style="total_num_1")

    widths = [14, 10, 20, 15, 20, 15, 15, 15]
    for c_i, w in enumerate(widths, start=1):
        ws.set_col_width(c_i, w, force=True)
    ws.set_freeze_panes(row=4)
