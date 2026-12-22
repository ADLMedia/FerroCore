"""Core steel estimation, classification, stock deduction, and weight calculation engine."""

from __future__ import annotations

import math
import re
from collections import defaultdict
from typing import Iterable

from ferrocore.core.models import (
    CalculationResult,
    CuttingListResult,
    CuttingListRow,
    CuttingProfileGroup,
    FastenerRow,
    FilterCriteria,
    GijonCutPieceRow,
    GijonSummaryRow,
    NutPartRow,
    PanelLengthRow,
    PanelListResult,
    PanelTypeGroup,
    PlateDetailRow,
    PlateSummary,
    ProjectTotals,
    RawFastenerRecord,
    RawPartRecord,
    RuleSettings,
    SteelProfileSummaryRow,
    TeklaDataset,
)
from ferrocore.data.stock_repository import BaseStockRepository

_RE_SOLID_D = re.compile(r"^(?:[Dd]|RD|RUND)\s*\d+(?:[.,]\d+)?$", re.IGNORECASE)
_RE_NUT_M = re.compile(r"(?:NUT|SOMUN|MUTTER)[-_ ]?(M\s*\d+(?:[.,]\d+)?)", re.IGNORECASE)
_RE_PLATE_PREFIX = re.compile(
    r"^(?:BLECH|PLATE|BLL|PLL|PLT|PL|BL|SAC|LEVHA)[\s-]*(\d+(?:[.,]\d+)?)", re.IGNORECASE
)
_RE_GENERIC_PLATE = re.compile(
    r"^(?:BLECH|PLATE|BLL|PLL|PLT|PL|BL|SAC|LEVHA)(?:[\d\s*xX-]|$)", re.IGNORECASE
)


def _to_float_match(text: str) -> float:
    return float(text.replace(",", "."))


def is_nut_part(part: RawPartRecord, rules: RuleSettings) -> bool:
    """Return True if a PART record represents a modeled nut like Nut_m24."""
    prof_up = part.profile.strip().upper()
    if any(prof_up.startswith(p.upper()) for p in rules.nut_part_prefixes):
        return True
    return bool(_RE_NUT_M.match(part.profile.strip()))


def is_gijon_part(part: RawPartRecord, rules: RuleSettings) -> bool:
    """Return True for solid threaded rods / gijons, excluding hollow pipes with '*'."""
    prof = part.profile.strip()
    prof_up = prof.upper()
    if "*" in prof or "X" in prof_up.replace("ANKRAJ", ""):
        # Pipes like D114.3*4 or D60.3x3 have wall thickness and are structural profiles
        if any(prof_up.startswith(p.upper()) for p in rules.rod_prefixes):
            return "*" not in prof
        return False
    if _RE_SOLID_D.match(prof):
        return True
    if part.profile_type.strip().upper() == "R":
        return True
    return any(prof_up.startswith(p.upper()) for p in rules.rod_prefixes)


def is_plate_part(part: RawPartRecord, rules: RuleSettings) -> bool:
    """Return True if part is a plate (BLL*, BL*, PL*, PLT*, SAC*, LEVHA*, or type B)."""
    prof = part.profile.strip()
    prof_up = prof.upper()
    for pref in sorted(rules.plate_prefixes, key=len, reverse=True):
        p_up = pref.upper()
        if prof_up.startswith(p_up):
            rest = prof_up[len(p_up) :]
            if not rest or rest[0].isdigit() or rest[0] in ("*", " ", "-", "X"):
                return True
    if part.profile_type.strip().upper() == "B" and _RE_GENERIC_PLATE.match(prof):
        return True
    return False


def is_purlin_part(part: RawPartRecord, rules: RuleSettings) -> bool:
    """Return True for cold-formed purlins (CC*, Z_ASIK*, etc.)."""
    prof_up = part.profile.strip().upper()
    return any(prof_up.startswith(p.upper()) for p in rules.purlin_prefixes)


def classify_part(part: RawPartRecord, rules: RuleSettings) -> str:
    """Classify a RawPartRecord into NUT_M, GIJON, PLATE, PURLIN, or PROFIL."""
    if is_nut_part(part, rules):
        return "NUT_M"
    if is_gijon_part(part, rules):
        return "GIJON"
    if is_plate_part(part, rules):
        return "PLATE"
    if is_purlin_part(part, rules):
        return "PURLIN"
    return "PROFIL"


def default_commercial_bar_m(profile: str, category: str, rules: RuleSettings) -> float:
    """Determine standard commercial bar length (12m, 6m, or 0m cut-to-length)."""
    if category == "PURLIN":
        return 0.0
    prof_up = profile.strip().upper()
    if any(prof_up.startswith(p.upper()) for p in rules.commercial_12m_prefixes):
        return 12.0
    return max(0.5, float(rules.default_other_bar_m))


def extract_plate_thickness(part: RawPartRecord) -> tuple[str, float]:
    """Extract normalized plate thickness label (e.g. 'PL10') and mm value."""
    prof = part.profile.strip()
    m = _RE_PLATE_PREFIX.match(prof)
    if m:
        val = _to_float_match(m.group(1))
        lbl = f"PL{int(val)}" if abs(val - round(val)) < 1e-6 else f"PL{val:g}"
        return lbl, val
    fallback = min(x for x in (part.width_mm, part.length_mm) if x > 0) if (
        part.width_mm > 0 or part.length_mm > 0
    ) else 0.0
    if fallback > 0:
        lbl = (
            f"PL{int(fallback)}"
            if abs(fallback - round(fallback)) < 1e-6
            else f"PL{fallback:g}"
        )
        return lbl, fallback
    return "PL-Diger", 0.0


def format_nut_part_label(profile: str) -> str:
    """Format Nut_m24 as 'M24 Somun (Nut_m24)'."""
    prof = profile.strip()
    m = _RE_NUT_M.search(prof)
    if m:
        diam = m.group(1).replace(" ", "").upper()
        return f"{diam} Somun ({prof})"
    return f"Somun ({prof})"


def _apply_filters(parts: Iterable[RawPartRecord], filters: FilterCriteria) -> list[RawPartRecord]:
    query = filters.search_text.strip().lower()
    excluded_up = {x.strip().upper() for x in filters.excluded_profiles if x.strip()}
    result: list[RawPartRecord] = []
    for p in parts:
        if excluded_up and p.profile.strip().upper() in excluded_up:
            continue
        if filters.materials and p.material not in filters.materials:
            continue
        if filters.classes and p.part_class not in filters.classes:
            continue
        if filters.phases and p.phase not in filters.phases:
            continue
        if filters.assemblies and p.assembly_pos not in filters.assemblies:
            continue
        if filters.names and p.name not in filters.names:
            continue
        if query:
            hay = " ".join(
                [p.profile, p.material, p.name, p.part_pos, p.assembly_pos, p.part_class]
            ).lower()
            if query not in hay:
                continue
        result.append(p)
    return result


def _compute_unit_gross_kg_per_m(
    items: list[RawPartRecord],
    total_len_m: float,
    total_raw_gross_kg: float,
    rules: RuleSettings,
) -> float:
    if rules.unit_gross_source == "TEKLA_GROSS":
        return (total_raw_gross_kg / total_len_m) if total_len_m > 1e-6 else 0.0

    # AUTO_CATALOG: use WEIGHT_M where valid (> 0.001), weighted by part length
    catalog_len_m = 0.0
    catalog_kg = 0.0
    for item in items:
        item_len_m = (item.length_mm * item.qty) / 1000.0
        if item.weight_m > 0.001 and item_len_m > 0:
            catalog_len_m += item_len_m
            catalog_kg += item_len_m * item.weight_m
    if catalog_len_m > 1e-6:
        return catalog_kg / catalog_len_m
    return (total_raw_gross_kg / total_len_m) if total_len_m > 1e-6 else 0.0


def _bars_needed(net_need_m: float, bar_len_m: float) -> int:
    if net_need_m <= 1e-6 or bar_len_m <= 1e-6:
        return 0
    return int(math.ceil((net_need_m / bar_len_m) - 1e-9))


def _summarize_linear_group(
    grouped: dict[tuple[str, str], list[RawPartRecord]],
    category: str,
    rules: RuleSettings,
    stock_repo: BaseStockRepository,
    split_by_material: bool,
    panel_name_map: dict[str, str] | None = None,
) -> tuple[list[SteelProfileSummaryRow], float]:
    rows: list[SteelProfileSummaryRow] = []
    stock_saved_kg_acc = 0.0
    group_code = "3_ASIK" if category == "PURLIN" else "1_PROFIL"
    pnl_map_up = {
        k.strip().upper(): v.strip()
        for k, v in (panel_name_map or {}).items()
        if k.strip() and v.strip()
    }

    for (profile, mat_key), items in sorted(
        grouped.items(), key=lambda kv: (kv[0][0].upper(), kv[0][1])
    ):
        mats = sorted({i.material for i in items if i.material})
        mat_display = mat_key if split_by_material else (", ".join(mats) if mats else "")
        key = (
            f"PRO|{profile}|{mat_key}"
            if split_by_material
            else f"PRO|{profile}"
        )
        stock_entry = stock_repo.get_entry(key)

        piece_count = sum(i.qty for i in items)
        proj_len_m = sum((i.length_mm * i.qty) / 1000.0 for i in items)
        proj_net_kg = sum(i.weight_net_kg for i in items)
        raw_gross_kg = sum(i.weight_gross_kg for i in items)
        area_m2 = sum(i.area_mm2 for i in items) / 1_000_000.0

        unit_gross_kg_m = _compute_unit_gross_kg_per_m(
            items, proj_len_m, raw_gross_kg, rules
        )

        bar_len_m = (
            stock_entry.custom_bar_m
            if stock_entry.custom_bar_m is not None
            else default_commercial_bar_m(profile, category, rules)
        )
        stock_m = stock_entry.stock_m
        net_need_m = max(0.0, proj_len_m - stock_m)

        if bar_len_m > 1e-6:
            bar_count = _bars_needed(net_need_m, bar_len_m)
            order_len_m = bar_count * bar_len_m
            no_stock_len_m = _bars_needed(proj_len_m, bar_len_m) * bar_len_m
        else:
            bar_count = 0
            order_len_m = net_need_m
            no_stock_len_m = proj_len_m

        order_gross_kg = order_len_m * unit_gross_kg_m
        no_stock_gross_kg = no_stock_len_m * unit_gross_kg_m
        stock_saved_kg_acc += max(0.0, no_stock_gross_kg - order_gross_kg)

        base_label = pnl_map_up.get(profile.strip().upper(), profile) if profile.strip().upper().startswith("PNL") else profile
        display_name = (
            f"{base_label} ({mat_display})"
            if split_by_material and mat_display
            else base_label
        )
        if category == "PURLIN" and not display_name.lower().startswith("aşık"):
            display_name = f"Aşık - {display_name}"

        unit_price = stock_entry.unit_price
        total_cost = order_gross_kg * unit_price

        rows.append(
            SteelProfileSummaryRow(
                key=key,
                group_code=group_code,
                profile=profile,
                material=mat_display,
                display_name=display_name,
                piece_count=piece_count,
                proj_len_m=proj_len_m,
                stock_m=stock_m,
                net_need_m=net_need_m,
                commercial_bar_m=bar_len_m,
                bar_count=bar_count,
                order_len_m=order_len_m,
                proj_net_kg=proj_net_kg,
                unit_gross_kg_m=unit_gross_kg_m,
                order_gross_kg=order_gross_kg,
                area_m2=area_m2,
                unit_price=unit_price,
                total_cost=total_cost,
            )
        )

    return rows, stock_saved_kg_acc


def _summarize_fasteners(fasteners: list[RawFastenerRecord]) -> list[FastenerRow]:
    grouped: dict[tuple[str, float, float, str, str], tuple[int, float]] = {}
    for f in fasteners:
        k = (
            f.record_type,
            round(f.diameter_mm, 2),
            round(f.length_mm, 2),
            f.standard.strip(),
            f.site_workshop.strip(),
        )
        prev_q, prev_w = grouped.get(k, (0, 0.0))
        grouped[k] = (prev_q + f.qty, prev_w + f.weight_kg)

    rows: list[FastenerRow] = []
    cat_order = {"BOLT": 0, "NUT": 1, "WASHER": 2}
    cat_tr = {"BOLT": "CIVATA", "NUT": "SOMUN", "WASHER": "PUL"}

    for (rtype, diam, length, std, sw), (qty, w_kg) in sorted(
        grouped.items(), key=lambda kv: (cat_order.get(kv[0][0], 9), kv[0][1], kv[0][2], kv[0][3])
    ):
        d_txt = f"{int(diam)}" if abs(diam - round(diam)) < 1e-6 else f"{diam:g}"
        l_txt = f"{int(length)}" if abs(length - round(length)) < 1e-6 else f"{length:g}"
        if rtype == "BOLT":
            disp = f"M{d_txt}x{l_txt} Cıvata"
        elif rtype == "NUT":
            disp = f"M{d_txt} Somun"
        else:
            disp = f"M{d_txt} Pul"

        rows.append(
            FastenerRow(
                category=cat_tr.get(rtype, rtype),
                display_name=disp,
                diameter_mm=diam,
                length_mm=length,
                standard=std,
                site_workshop=sw,
                piece_count=qty,
                weight_kg=w_kg,
            )
        )
    return rows


def calculate_estimation(
    dataset: TeklaDataset,
    rules: RuleSettings,
    stock_repo: BaseStockRepository,
    filters: FilterCriteria | None = None,
    *,
    panel_name_map: dict[str, str] | None = None,
) -> CalculationResult:
    """Compute complete steel, plate, purlin, gijon, and fastener estimation."""
    active_filters = filters or FilterCriteria()
    filtered_parts = _apply_filters(dataset.parts, active_filters)

    prof_groups: dict[tuple[str, str], list[RawPartRecord]] = defaultdict(list)
    purlin_groups: dict[tuple[str, str], list[RawPartRecord]] = defaultdict(list)
    plate_groups: dict[tuple[str, float, str], list[RawPartRecord]] = defaultdict(list)
    gijon_groups: dict[str, list[RawPartRecord]] = defaultdict(list)
    gijon_cut_groups: dict[tuple[str, float, str], list[RawPartRecord]] = defaultdict(list)
    nut_groups: dict[str, list[RawPartRecord]] = defaultdict(list)

    for p in filtered_parts:
        cat = classify_part(p, rules)
        mat_key = p.material.strip() if active_filters.split_by_material else ""
        if cat == "PROFIL":
            prof_groups[(p.profile.strip(), mat_key)].append(p)
        elif cat == "PURLIN":
            purlin_groups[(p.profile.strip(), mat_key)].append(p)
        elif cat == "PLATE":
            t_lbl, t_mm = extract_plate_thickness(p)
            plate_groups[(t_lbl, t_mm, p.material.strip())].append(p)
        elif cat == "GIJON":
            gijon_groups[p.profile.strip()].append(p)
            gijon_cut_groups[
                (p.profile.strip(), round(p.length_mm, 1), p.material.strip())
            ].append(p)
        elif cat == "NUT_M":
            nut_groups[p.profile.strip()].append(p)

    profile_rows, prof_saved_kg = _summarize_linear_group(
        prof_groups, "PROFIL", rules, stock_repo, active_filters.split_by_material, panel_name_map=panel_name_map
    )
    purlin_rows, purlin_saved_kg = _summarize_linear_group(
        purlin_groups, "PURLIN", rules, stock_repo, active_filters.split_by_material, panel_name_map=panel_name_map
    )

    # Plates
    scrap_factor = 1.0 + max(0.0, float(rules.extra_plate_scrap_pct)) / 100.0
    plate_details: list[PlateDetailRow] = []
    for (t_lbl, t_mm, mat), items in sorted(
        plate_groups.items(), key=lambda kv: (kv[0][1], kv[0][0], kv[0][2])
    ):
        key = f"PLT|{t_lbl}|{mat}"
        entry = stock_repo.get_entry(key)
        p_qty = sum(i.qty for i in items)
        p_net = sum(i.weight_net_kg for i in items)
        p_raw_gross = sum(i.weight_gross_kg for i in items)
        p_scrap_gross = p_raw_gross * scrap_factor
        p_stock_kg = entry.stock_kg
        p_order_gross = max(0.0, p_scrap_gross - p_stock_kg)
        p_area = sum(i.area_mm2 for i in items) / 1_000_000.0
        p_cost = p_order_gross * entry.unit_price
        plate_details.append(
            PlateDetailRow(
                key=key,
                thickness_label=t_lbl,
                thickness_mm=t_mm,
                material=mat,
                piece_count=p_qty,
                proj_net_kg=p_net,
                raw_gross_kg=p_raw_gross,
                scrap_applied_gross_kg=p_scrap_gross,
                stock_kg=p_stock_kg,
                order_gross_kg=p_order_gross,
                area_m2=p_area,
                unit_price=entry.unit_price,
                total_cost=p_cost,
            )
        )

    global_plate_entry = stock_repo.get_entry("PLT_GLOBAL")
    sum_detail_net = sum(d.proj_net_kg for d in plate_details)
    sum_detail_raw_gross = sum(d.raw_gross_kg for d in plate_details)
    sum_detail_scrap_gross = sum(d.scrap_applied_gross_kg for d in plate_details)
    sum_detail_stock = sum(d.stock_kg for d in plate_details)
    sum_detail_order = sum(d.order_gross_kg for d in plate_details)
    sum_detail_area = sum(d.area_m2 for d in plate_details)
    sum_detail_qty = sum(d.piece_count for d in plate_details)

    plate_order_gross_kg = max(0.0, sum_detail_order - global_plate_entry.stock_kg)
    total_plate_stock_kg = min(
        sum_detail_scrap_gross, sum_detail_stock + global_plate_entry.stock_kg
    )
    plate_saved_kg = max(0.0, sum_detail_scrap_gross - plate_order_gross_kg)

    # Thickness prices win; rows without one use the global plate price. Global stock is not tied
    # to a thickness, so it reduces the cost of every row in proportion to its order weight.
    full_plate_cost = sum(
        d.order_gross_kg * (d.unit_price if d.unit_price > 0 else global_plate_entry.unit_price)
        for d in plate_details
    )
    plate_cost = (
        full_plate_cost * (plate_order_gross_kg / sum_detail_order) if sum_detail_order > 0 else 0.0
    )

    plate_summary = PlateSummary(
        key="PLT_GLOBAL",
        display_name="Plaka Kesimleri",
        piece_count=sum_detail_qty,
        proj_net_kg=sum_detail_net,
        raw_gross_kg=sum_detail_raw_gross,
        scrap_applied_gross_kg=sum_detail_scrap_gross,
        stock_kg=total_plate_stock_kg,
        global_stock_kg=global_plate_entry.stock_kg,
        order_gross_kg=plate_order_gross_kg,
        area_m2=sum_detail_area,
        unit_price=global_plate_entry.unit_price,
        total_cost=plate_cost,
        details=plate_details,
    )

    # Gijon / Tij 1m summary & cut-piece detail
    gijon_summaries: list[GijonSummaryRow] = []
    gijon_saved_kg = 0.0
    gijon_bar_len = max(0.1, float(rules.gijon_bar_length_m))
    for profile, items in sorted(gijon_groups.items(), key=lambda kv: kv[0].upper()):
        key = f"GIJON|{profile}"
        entry = stock_repo.get_entry(key)
        mats = sorted({i.material for i in items if i.material})
        g_qty = sum(i.qty for i in items)
        g_len_m = sum((i.length_mm * i.qty) / 1000.0 for i in items)
        g_net_kg = sum(i.weight_net_kg for i in items)
        g_raw_gross = sum(i.weight_gross_kg for i in items)
        g_area = sum(i.area_mm2 for i in items) / 1_000_000.0
        unit_kg_m = _compute_unit_gross_kg_per_m(items, g_len_m, g_raw_gross, rules)

        bar_len = entry.custom_bar_m if entry.custom_bar_m else gijon_bar_len
        net_need_m = max(0.0, g_len_m - entry.stock_m)
        bars_1m = _bars_needed(net_need_m, bar_len)
        order_len_m = bars_1m * bar_len
        order_gross_kg = order_len_m * unit_kg_m

        no_stock_bars = _bars_needed(g_len_m, bar_len)
        no_stock_gross = no_stock_bars * bar_len * unit_kg_m
        gijon_saved_kg += max(0.0, no_stock_gross - order_gross_kg)

        gijon_summaries.append(
            GijonSummaryRow(
                key=key,
                profile=profile,
                material=", ".join(mats),
                total_pieces=g_qty,
                proj_len_m=g_len_m,
                stock_m=entry.stock_m,
                net_need_m=net_need_m,
                bar_length_m=bar_len,
                bar_count_1m=bars_1m,
                order_len_m=order_len_m,
                proj_net_kg=g_net_kg,
                unit_gross_kg_m=unit_kg_m,
                order_gross_kg=order_gross_kg,
                area_m2=g_area,
                unit_price=entry.unit_price,
                total_cost=order_gross_kg * entry.unit_price,
            )
        )

    gijon_cut_pieces: list[GijonCutPieceRow] = []
    for (profile, cut_len, mat), items in sorted(
        gijon_cut_groups.items(), key=lambda kv: (kv[0][0].upper(), kv[0][1], kv[0][2])
    ):
        qty = sum(i.qty for i in items)
        gijon_cut_pieces.append(
            GijonCutPieceRow(
                profile=profile,
                material=mat,
                cut_length_mm=cut_len,
                piece_count=qty,
                total_len_m=(cut_len * qty) / 1000.0,
                net_kg=sum(i.weight_net_kg for i in items),
                gross_kg=sum(i.weight_gross_kg for i in items),
            )
        )

    # Nut_m* modeled nuts
    nut_m_rows: list[NutPartRow] = []
    for profile, items in sorted(nut_groups.items(), key=lambda kv: kv[0].upper()):
        key = f"NUTM|{profile}"
        entry = stock_repo.get_entry(key)
        mats = sorted({i.material for i in items if i.material})
        qty = sum(i.qty for i in items)
        n_net = sum(i.weight_net_kg for i in items)
        n_gross = sum(i.weight_gross_kg for i in items)
        nut_m_rows.append(
            NutPartRow(
                key=key,
                profile=profile,
                material=", ".join(mats),
                display_name=format_nut_part_label(profile),
                piece_count=qty,
                proj_net_kg=n_net,
                gross_kg=n_gross if n_gross > 0 else n_net,
                unit_price=entry.unit_price,
                total_cost=(n_gross if n_gross > 0 else n_net) * entry.unit_price,
            )
        )

    fastener_rows = _summarize_fasteners(dataset.fasteners)

    # Totals reconciliation
    prof_pieces = sum(r.piece_count for r in profile_rows)
    prof_len_m = sum(r.proj_len_m for r in profile_rows)
    prof_stock_m = sum(r.stock_m for r in profile_rows)
    prof_net_need_m = sum(r.net_need_m for r in profile_rows)
    prof_bars = sum(r.bar_count for r in profile_rows)
    prof_order_m = sum(r.order_len_m for r in profile_rows)
    prof_net_kg = sum(r.proj_net_kg for r in profile_rows)
    prof_order_gross_kg = sum(r.order_gross_kg for r in profile_rows)
    prof_area = sum(r.area_m2 for r in profile_rows)

    purlin_len_m = sum(r.proj_len_m for r in purlin_rows)
    purlin_stock_m = sum(r.stock_m for r in purlin_rows)
    purlin_net_need_m = sum(r.net_need_m for r in purlin_rows)
    purlin_bars = sum(r.bar_count for r in purlin_rows)
    purlin_order_m = sum(r.order_len_m for r in purlin_rows)
    purlin_net_kg = sum(r.proj_net_kg for r in purlin_rows)
    purlin_order_gross_kg = sum(r.order_gross_kg for r in purlin_rows)
    purlin_area = sum(r.area_m2 for r in purlin_rows)

    steel_table_net_kg = prof_net_kg + purlin_net_kg + plate_summary.proj_net_kg
    steel_table_order_gross_kg = (
        prof_order_gross_kg + purlin_order_gross_kg + plate_summary.order_gross_kg
    )

    gijon_pieces = sum(r.total_pieces for r in gijon_summaries)
    gijon_len_m = sum(r.proj_len_m for r in gijon_summaries)
    gijon_stock_m = sum(r.stock_m for r in gijon_summaries)
    gijon_bars_1m = sum(r.bar_count_1m for r in gijon_summaries)
    gijon_order_len_m = sum(r.order_len_m for r in gijon_summaries)
    gijon_net_kg = sum(r.proj_net_kg for r in gijon_summaries)
    gijon_order_gross_kg = sum(r.order_gross_kg for r in gijon_summaries)
    gijon_area = sum(r.area_m2 for r in gijon_summaries)

    nut_m_pieces = sum(r.piece_count for r in nut_m_rows)
    nut_m_net_kg = sum(r.proj_net_kg for r in nut_m_rows)
    nut_m_gross_kg = sum(r.gross_kg for r in nut_m_rows)

    fastener_parts_net_kg = gijon_net_kg + nut_m_net_kg
    fastener_parts_order_gross_kg = gijon_order_gross_kg + nut_m_gross_kg

    project_total_net_kg = steel_table_net_kg + fastener_parts_net_kg
    project_total_order_gross_kg = (
        steel_table_order_gross_kg + fastener_parts_order_gross_kg
    )

    bolt_cat_pieces = sum(f.piece_count for f in fastener_rows)
    bolt_cat_kg = sum(f.weight_kg for f in fastener_rows)

    stock_saved_m = (
        sum(min(r.proj_len_m, r.stock_m) for r in profile_rows)
        + sum(min(r.proj_len_m, r.stock_m) for r in purlin_rows)
        + sum(min(r.proj_len_m, r.stock_m) for r in gijon_summaries)
    )
    stock_saved_kg = prof_saved_kg + purlin_saved_kg + plate_saved_kg + gijon_saved_kg

    steel_area_m2 = prof_area + purlin_area
    plate_area_m2 = plate_summary.area_m2
    total_area_m2 = steel_area_m2 + plate_area_m2 + gijon_area

    total_cost = (
        sum(r.total_cost for r in profile_rows)
        + sum(r.total_cost for r in purlin_rows)
        + plate_summary.total_cost
        + sum(r.total_cost for r in gijon_summaries)
        + sum(r.total_cost for r in nut_m_rows)
    )

    totals = ProjectTotals(
        profiles_piece_count=prof_pieces,
        profiles_proj_len_m=prof_len_m + purlin_len_m,
        profiles_stock_m=prof_stock_m + purlin_stock_m,
        profiles_net_need_m=prof_net_need_m + purlin_net_need_m,
        profiles_bar_count=prof_bars + purlin_bars,
        profiles_order_len_m=prof_order_m + purlin_order_m,
        profiles_net_kg=prof_net_kg,
        profiles_order_gross_kg=prof_order_gross_kg,
        purlins_proj_len_m=purlin_len_m,
        purlins_net_kg=purlin_net_kg,
        purlins_order_gross_kg=purlin_order_gross_kg,
        plates_net_kg=plate_summary.proj_net_kg,
        plates_raw_gross_kg=plate_summary.raw_gross_kg,
        plates_stock_kg=plate_summary.stock_kg,
        plates_order_gross_kg=plate_summary.order_gross_kg,
        steel_table_net_kg=steel_table_net_kg,
        steel_table_order_gross_kg=steel_table_order_gross_kg,
        gijon_total_pieces=gijon_pieces,
        gijon_proj_len_m=gijon_len_m,
        gijon_stock_m=gijon_stock_m,
        gijon_bars_1m=gijon_bars_1m,
        gijon_order_len_m=gijon_order_len_m,
        gijon_net_kg=gijon_net_kg,
        gijon_order_gross_kg=gijon_order_gross_kg,
        nut_m_pieces=nut_m_pieces,
        nut_m_net_kg=nut_m_net_kg,
        nut_m_gross_kg=nut_m_gross_kg,
        fastener_parts_net_kg=fastener_parts_net_kg,
        fastener_parts_order_gross_kg=fastener_parts_order_gross_kg,
        project_total_net_kg=project_total_net_kg,
        project_total_order_gross_kg=project_total_order_gross_kg,
        bolt_catalog_pieces=bolt_cat_pieces,
        bolt_catalog_weight_kg=bolt_cat_kg,
        stock_saved_m=stock_saved_m,
        stock_saved_kg=stock_saved_kg,
        total_area_m2=total_area_m2,
        steel_area_m2=steel_area_m2,
        plate_area_m2=plate_area_m2,
        total_estimated_cost=total_cost,
    )

    return CalculationResult(
        filtered_parts=filtered_parts,
        profile_rows=profile_rows,
        purlin_rows=purlin_rows,
        plate_summary=plate_summary,
        gijon_summaries=gijon_summaries,
        gijon_cut_pieces=gijon_cut_pieces,
        nut_m_rows=nut_m_rows,
        fastener_rows=fastener_rows,
        totals=totals,
    )


def is_angled_cut(part: RawPartRecord, tol: float = 0.05) -> bool:
    """Return True if any end cut angle (Y or Z at End 1 or End 2) is non-zero."""
    return (
        abs(part.end1_angle_y) > tol
        or abs(part.end1_angle_z) > tol
        or abs(part.end2_angle_y) > tol
        or abs(part.end2_angle_z) > tol
    )


def _fmt_deg(val: float) -> str:
    av = abs(val)
    if abs(av - round(av)) < 0.05:
        return f"{int(round(av))}°"
    return f"{av:.1f}°"


def format_cut_angle_label(
    e1y: float,
    e1z: float,
    e2y: float,
    e2z: float,
    tol: float = 0.05,
) -> str:
    """Format cut status as 'DÜZ' or 'AÇILI (...°)'."""
    u1_parts = [_fmt_deg(a) for a in (e1y, e1z) if abs(a) > tol]
    u2_parts = [_fmt_deg(a) for a in (e2y, e2z) if abs(a) > tol]
    if not u1_parts and not u2_parts:
        return "DÜZ"
    u1 = "/".join(u1_parts)
    u2 = "/".join(u2_parts)
    if u1 and u2:
        if u1 == u2:
            return f"AÇILI ({u1})"
        return f"AÇILI (U1:{u1} / U2:{u2})"
    if u1:
        return f"AÇILI (U1:{u1})"
    return f"AÇILI (U2:{u2})"


def _is_numbered_pos(pos: str) -> bool:
    """Return True if Tekla has assigned a concrete part position (not empty, '-', or '?')."""
    s = (pos or "").strip()
    return bool(s and s != "-" and "?" not in s)


def _natural_pos_key(pos: str) -> tuple[tuple[int, object], ...]:
    """Natural ascending sort key for positions so P\\1 < P\\2 < P\\10 < P\\105."""
    tokens = re.split(r"(\d+)", (pos or "").strip())
    return tuple((0, int(tok)) if tok.isdigit() else (1, tok.upper()) for tok in tokens if tok)


def calculate_cutting_list(
    dataset: TeklaDataset,
    rules: RuleSettings,
    filters: FilterCriteria | None = None,
    *,
    exclude_plates: bool = True,
    exclude_fastener_parts: bool = True,
    mode: str = "ALL",
    profile_filter: str = "",
) -> CuttingListResult:
    """Build saw-cutting list separating straight (DÜZ) and angled (AÇILI) cuts."""
    active_filters = filters or FilterCriteria()
    filtered = _apply_filters(dataset.parts, active_filters)

    grouped: dict[
        tuple[str, str, int, bool, float, float, float, float],
        list[RawPartRecord],
    ] = defaultdict(list)

    for p in filtered:
        cat = classify_part(p, rules)
        if exclude_plates and cat == "PLATE":
            continue
        if exclude_fastener_parts and cat == "NUT_M":
            continue
        prof = p.profile.strip()
        if profile_filter and prof != profile_filter:
            continue
        angled = is_angled_cut(p)
        ppos = p.part_pos.strip()
        # Numbered Tekla parts with the same PART_POS are identical shop pieces within
        # Tekla's numbering tolerance (typically 1 mm); only split unnumbered parts by length.
        len_bucket = -1 if _is_numbered_pos(ppos) else int(round(p.length_mm))
        key = (
            prof,
            ppos,
            len_bucket,
            angled,
            round(p.end1_angle_y, 1),
            round(p.end1_angle_z, 1),
            round(p.end2_angle_y, 1),
            round(p.end2_angle_z, 1),
        )
        grouped[key].append(p)

    all_rows: list[CuttingListRow] = []
    straight_rows: list[CuttingListRow] = []
    angled_rows: list[CuttingListRow] = []

    for (prof, ppos, _len_bucket, angled, e1y, e1z, e2y, e2z), items in grouped.items():
        qty = sum(i.qty for i in items)
        length_mm = float(round(sum(i.length_mm * i.qty for i in items) / qty)) if qty > 0 else 0.0
        tot_wt = sum(i.weight_net_kg for i in items)
        unit_wt = (tot_wt / qty) if qty > 0 else 0.0
        mat = ", ".join(sorted({i.material.strip() for i in items if i.material.strip()}))
        e1y_ex = (sum(i.end1_angle_y * i.qty for i in items) / qty) if qty > 0 else e1y
        e1z_ex = (sum(i.end1_angle_z * i.qty for i in items) / qty) if qty > 0 else e1z
        e2y_ex = (sum(i.end2_angle_y * i.qty for i in items) / qty) if qty > 0 else e2y
        e2z_ex = (sum(i.end2_angle_z * i.qty for i in items) / qty) if qty > 0 else e2z
        cat = classify_part(items[0], rules)
        row_obj = CuttingListRow(
            key=f"CUT|{prof}|{ppos}|{int(length_mm)}|{'A' if angled else 'D'}|{e1y:.1f}|{e1z:.1f}|{e2y:.1f}|{e2z:.1f}",
            profile=prof,
            part_pos=ppos or "-",
            assembly_pos=items[0].assembly_pos.strip() or "-",
            material=mat,
            name=items[0].name.strip(),
            length_mm=length_mm,
            qty=qty,
            unit_weight_kg=unit_wt,
            total_weight_kg=tot_wt,
            is_angled=angled,
            angle_summary=format_cut_angle_label(e1y_ex, e1z_ex, e2y_ex, e2z_ex),
            end1_angle_y=e1y_ex,
            end1_angle_z=e1z_ex,
            end2_angle_y=e2y_ex,
            end2_angle_z=e2z_ex,
            category=cat,
        )
        all_rows.append(row_obj)
        if angled:
            angled_rows.append(row_obj)
        else:
            straight_rows.append(row_obj)

    def _sort_key(r: CuttingListRow):
        return (r.profile.upper(), _natural_pos_key(r.part_pos), -r.length_mm, 0 if r.is_angled else 1)

    all_rows.sort(key=_sort_key)
    straight_rows.sort(key=_sort_key)
    angled_rows.sort(key=_sort_key)

    mode_up = (mode or "ALL").upper()
    if mode_up == "STRAIGHT":
        visible = straight_rows
    elif mode_up == "ANGLED":
        visible = angled_rows
    else:
        visible = all_rows

    by_prof: dict[str, list[CuttingListRow]] = defaultdict(list)
    for r in visible:
        by_prof[r.profile].append(r)

    groups: list[CuttingProfileGroup] = []
    for prof in sorted(by_prof.keys(), key=lambda s: s.upper()):
        g_rows = by_prof[prof]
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

    return CuttingListResult(
        groups=groups,
        all_rows=all_rows,
        straight_rows=straight_rows,
        angled_rows=angled_rows,
        total_qty=sum(r.qty for r in visible),
        total_weight_kg=sum(r.total_weight_kg for r in visible),
        angled_qty=sum(r.qty for r in angled_rows),
        straight_qty=sum(r.qty for r in straight_rows),
        total_length_mm=sum(r.length_mm * r.qty for r in visible),
    )


def is_panel_part(part: RawPartRecord) -> bool:
    """Return True if a PART record is a sandwich/cladding panel (profile starts with PNL)."""
    return part.profile.strip().upper().startswith("PNL")


def extract_panel_profiles(dataset: TeklaDataset) -> list[tuple[str, int, float]]:
    """Extract unique PNL* profiles from a dataset as sorted (profile, total_qty, total_length_m)."""
    agg: dict[str, list[float]] = {}
    for p in dataset.parts:
        if not is_panel_part(p):
            continue
        prof = p.profile.strip()
        qty = max(1, int(p.qty))
        len_m = max(0.0, float(p.length_mm)) * qty / 1000.0
        entry = agg.setdefault(prof, [0.0, 0.0])
        entry[0] += qty
        entry[1] += len_m
    return [
        (prof, int(round(vals[0])), round(vals[1], 3))
        for prof, vals in sorted(agg.items(), key=lambda kv: kv[0].upper())
    ]


def calculate_panel_list(
    dataset: TeklaDataset,
    rename_map: dict[str, str] | None = None,
) -> PanelListResult:
    """Group PNL* parts by user-renamed display name and rounded mm length with Yekün totals."""
    rmap = {k.strip().upper(): v.strip() for k, v in (rename_map or {}).items() if k.strip() and v.strip()}

    # display_name -> {"originals": set[str], "widths": list[float], "lengths": dict[int, [qty, area_m2]]}
    grouped: dict[str, dict[str, object]] = {}
    for p in dataset.parts:
        if not is_panel_part(p):
            continue
        orig = p.profile.strip()
        disp = rmap.get(orig.upper(), orig) or orig
        qty = max(1, int(p.qty))
        len_mm = int(round(max(0.0, float(p.length_mm))))
        if len_mm <= 0:
            continue
        w_mm = max(0.0, float(p.width_mm))
        area_m2 = (len_mm / 1000.0) * (w_mm / 1000.0) * qty if w_mm > 50.0 else 0.0

        slot = grouped.setdefault(
            disp,
            {"originals": set(), "widths": [], "lengths": {}},
        )
        slot["originals"].add(orig)  # type: ignore[union-attr]
        if w_mm > 50.0:
            slot["widths"].append(w_mm)  # type: ignore[union-attr]
        len_bucket: dict[int, list[float]] = slot["lengths"]  # type: ignore[assignment]
        lb = len_bucket.setdefault(len_mm, [0.0, 0.0])
        lb[0] += qty
        lb[1] += area_m2

    groups: list[PanelTypeGroup] = []
    for disp in sorted(grouped.keys(), key=lambda s: s.upper()):
        slot = grouped[disp]
        len_bucket: dict[int, list[float]] = slot["lengths"]  # type: ignore[assignment]
        widths: list[float] = slot["widths"]  # type: ignore[assignment]
        rows: list[PanelLengthRow] = []
        for l_mm in sorted(len_bucket.keys(), reverse=True):
            q = int(round(len_bucket[l_mm][0]))
            tot_m = (l_mm * q) / 1000.0
            tot_a = len_bucket[l_mm][1]
            rows.append(
                PanelLengthRow(
                    length_mm=float(l_mm),
                    qty=q,
                    total_length_m=tot_m,
                    total_area_m2=tot_a,
                )
            )
        avg_w = (sum(widths) / len(widths)) if widths else 0.0
        groups.append(
            PanelTypeGroup(
                original_profiles=sorted(slot["originals"]),  # type: ignore[arg-type]
                display_name=disp,
                width_mm=avg_w,
                rows=rows,
                total_qty=sum(r.qty for r in rows),
                total_length_m=sum(r.total_length_m for r in rows),
                total_area_m2=sum(r.total_area_m2 for r in rows),
            )
        )

    return PanelListResult(
        groups=groups,
        total_qty=sum(g.total_qty for g in groups),
        total_length_m=sum(g.total_length_m for g in groups),
        total_area_m2=sum(g.total_area_m2 for g in groups),
    )
