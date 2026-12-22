"""Comprehensive unit and integration test suite for Tekla Metraj Studio."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / 'src'
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ferrocore.core.calculator import (
    calculate_cutting_list,
    calculate_estimation,
    classify_part,
    extract_plate_thickness,
    format_cut_angle_label,
)
from ferrocore.exporters.excel_exporter import export_cutting_list_to_xlsx, export_estimation_to_xlsx
from ferrocore.core.models import FilterCriteria, RawPartRecord, RuleSettings
from ferrocore.core.parser import create_sample_dataset, parse_tmetraj, write_tmetraj
from ferrocore.data.stock_repository import SqliteStockRepository, create_stock_repository


class TeklaMetrajCoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = RuleSettings()
        self.dataset = create_sample_dataset()
        self.stock = create_stock_repository(persistent=False)

    def test_classification_rules(self) -> None:
        cats = {p.profile: classify_part(p, self.rules) for p in self.dataset.parts}
        self.assertEqual(cats["HEA300"], "PROFIL")
        self.assertEqual(cats["IPE240"], "PROFIL")
        self.assertEqual(cats["RHS100*100*5"], "PROFIL")
        self.assertEqual(cats["D114.3*4"], "PROFIL")  # Pipe MUST NOT be Gijon!
        self.assertEqual(cats["CC150*2.0"], "PURLIN")
        self.assertEqual(cats["PL20*400"], "PLATE")
        self.assertEqual(cats["BLL12*250"], "PLATE")
        self.assertEqual(cats["BL8*180"], "PLATE")
        self.assertEqual(cats["D20"], "GIJON")
        self.assertEqual(cats["D16"], "GIJON")
        self.assertEqual(cats["Nut_m20"], "NUT_M")
        self.assertEqual(cats["Nut_m16"], "NUT_M")

        # Verify case-insensitive BLL/BL plates even if profile_type is empty or non-B
        bll = RawPartRecord("bll15*300", "", "S275JR", "LEVHA", "11", "1", "P20", "K1", 2, 300.0, 300.0, 20.0, 21.0, 0.0, 100.0)
        bl = RawPartRecord("BL10*200", "", "S235JR", "LEVHA", "11", "1", "P21", "K1", 2, 200.0, 200.0, 10.0, 11.0, 0.0, 100.0)
        self.assertEqual(classify_part(bll, self.rules), "PLATE")
        self.assertEqual(classify_part(bl, self.rules), "PLATE")
        self.assertEqual(extract_plate_thickness(bll)[0], "PL15")
        self.assertEqual(extract_plate_thickness(bl)[0], "PL10")

    def test_totals_reconciliation_net_vs_gross_and_gijon_nutm(self) -> None:
        res = calculate_estimation(self.dataset, self.rules, self.stock)
        profile_names = {r.profile for r in res.profile_rows}
        self.assertIn("HEA300", profile_names)
        self.assertIn("D114.3*4", profile_names)
        self.assertNotIn("D20", profile_names)
        self.assertNotIn("Nut_m20", profile_names)

        # HEA300: 4 * 7.5m = 30m -> 3 x 12m = 36m * 88.3 = 3178.8 kg gross; net = 2602.0 kg
        hea = next(r for r in res.profile_rows if r.profile == "HEA300")
        self.assertAlmostEqual(hea.proj_len_m, 30.0, places=3)
        self.assertEqual(hea.bar_count, 3)
        self.assertAlmostEqual(hea.order_len_m, 36.0, places=3)
        self.assertAlmostEqual(hea.proj_net_kg, 2602.0, places=2)
        self.assertAlmostEqual(hea.order_gross_kg, 36.0 * 88.3, places=2)

        # Gijon D20: 16*0.65 + 8*0.45 = 14.0m -> 14 bars of 1m + 2 cut-piece groups
        d20 = next(g for g in res.gijon_summaries if g.profile == "D20")
        self.assertEqual(d20.total_pieces, 24)
        self.assertAlmostEqual(d20.proj_len_m, 14.0, places=3)
        self.assertEqual(d20.bar_count_1m, 14)

        d20_cuts = [c for c in res.gijon_cut_pieces if c.profile == "D20"]
        self.assertEqual(len(d20_cuts), 2)
        self.assertEqual({(c.cut_length_mm, c.piece_count) for c in d20_cuts}, {(450.0, 8), (650.0, 16)})

        # Nut_m* included in project total net kg
        self.assertEqual(res.totals.nut_m_pieces, 72)
        self.assertAlmostEqual(res.totals.nut_m_net_kg, 3.96, places=2)
        self.assertAlmostEqual(
            res.totals.project_total_net_kg,
            res.totals.steel_table_net_kg + res.totals.fastener_parts_net_kg,
            places=4,
        )
        self.assertAlmostEqual(
            res.totals.project_total_order_gross_kg,
            res.totals.steel_table_order_gross_kg + res.totals.fastener_parts_order_gross_kg,
            places=4,
        )

    def test_stock_deduction_exact_boundary_and_overshoot(self) -> None:
        # HEA300 needs 30.0m; setting 6.0m stock leaves 24.0m -> exactly 2 bars of 12m!
        self.stock.set_stock_m("PRO|HEA300", 6.0)
        self.stock.set_stock_m("PRO|IPE240", 100.0)  # Exceeds 32.8m -> 0 bars
        self.stock.set_stock_m("GIJON|D20", 2.5)  # 14.0 - 2.5 = 11.5m -> 12 bars
        self.stock.set_stock_kg("PLT|PL10|S235JR", 40.0)

        res = calculate_estimation(self.dataset, self.rules, self.stock)
        hea = next(r for r in res.profile_rows if r.profile == "HEA300")
        ipe = next(r for r in res.profile_rows if r.profile == "IPE240")
        d20 = next(g for g in res.gijon_summaries if g.profile == "D20")

        self.assertAlmostEqual(hea.net_need_m, 24.0, places=4)
        self.assertEqual(hea.bar_count, 2)
        self.assertAlmostEqual(ipe.net_need_m, 0.0, places=4)
        self.assertEqual(ipe.bar_count, 0)
        self.assertAlmostEqual(ipe.order_gross_kg, 0.0, places=4)
        self.assertEqual(d20.bar_count_1m, 12)
        self.assertAlmostEqual(res.totals.plates_stock_kg, 40.0, places=2)
        self.assertGreater(res.totals.stock_saved_kg, 0.0)

    def test_plate_cost_uses_thickness_prices_and_global_stock(self) -> None:
        base = calculate_estimation(self.dataset, self.rules, self.stock).plate_summary
        self.assertGreater(len(base.details), 1)
        first, others = base.details[0], base.details[1:]
        other_kg = sum(d.order_gross_kg for d in others)

        self.stock.set_unit_price("PLT_GLOBAL", 10.0)
        only_global = calculate_estimation(self.dataset, self.rules, self.stock).plate_summary
        self.assertAlmostEqual(only_global.total_cost, base.order_gross_kg * 10.0, places=4)

        # A priced thickness must not make the remaining ones free
        self.stock.set_unit_price(first.key, 20.0)
        mixed = calculate_estimation(self.dataset, self.rules, self.stock).plate_summary
        full_cost = first.order_gross_kg * 20.0 + other_kg * 10.0
        self.assertAlmostEqual(mixed.total_cost, full_cost, places=4)

        # Global stock covering half of the order halves the cost
        self.stock.set_stock_kg("PLT_GLOBAL", base.order_gross_kg / 2.0)
        result = calculate_estimation(self.dataset, self.rules, self.stock)
        self.assertAlmostEqual(result.plate_summary.total_cost, full_cost / 2.0, places=4)

        # Excel recalculates D*E, so weight x price has to give the same total
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "cost.xlsx"
            export_estimation_to_xlsx(self.dataset, result, self.rules, out)
            expected = result.plate_summary.total_cost
            found = False
            with zipfile.ZipFile(out) as zf:
                for name in zf.namelist():
                    if not name.startswith("xl/worksheets/sheet"):
                        continue
                    for row in ET.fromstring(zf.read(name)).iter():
                        if not row.tag.endswith("}row"):
                            continue
                        cells = {}
                        for c in row:
                            v = next((x.text for x in c if x.tag.endswith("}v")), None)
                            cells[c.get("r", "").rstrip("0123456789")] = (c.get("t"), v)
                        try:
                            kg, price, total = (float(cells[k][1]) for k in "DEF")
                        except (KeyError, TypeError, ValueError):
                            continue
                        found = found or (abs(total - expected) < 0.01 and abs(kg * price - expected) < 0.5)
            self.assertTrue(found)

    def test_filters_and_cp1254_parsing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t_path = Path(tmp) / "turkish_cp1254.tmetraj"
            write_tmetraj(self.dataset, t_path)
            raw_utf8 = t_path.read_text(encoding="utf-8")
            # Re-encode as CP1254 with decimal commas to test Turkish encoding resilience
            cp_text = raw_utf8.replace("7500.000", "7500,000")
            t_path.write_bytes(cp_text.encode("cp1254"))

            parsed = parse_tmetraj(t_path)
            self.assertEqual(len(parsed.parts), len(self.dataset.parts))
            self.assertIn("ÇAPRAZ", {p.name for p in parsed.parts})

        # Class filter = 1 -> only HEA300 columns
        res = calculate_estimation(
            self.dataset, self.rules, self.stock, FilterCriteria(classes={"1"})
        )
        self.assertEqual([r.profile for r in res.profile_rows], ["HEA300"])

    def test_sqlite_repository_readiness(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            db = SqliteStockRepository(Path(tmp) / "warehouse.db")
            db.set_stock_m("PRO|HEA300", 12.5)
            db.set_unit_price("PRO|HEA300", 38.5)
            got = db.get_entry("PRO|HEA300")
            self.assertAlmostEqual(got.stock_m, 12.5, places=3)
            self.assertAlmostEqual(got.unit_price, 38.5, places=2)
            db.clear_stock_only()
            got2 = db.get_entry("PRO|HEA300")
            self.assertAlmostEqual(got2.stock_m, 0.0, places=3)
            self.assertAlmostEqual(got2.unit_price, 38.5, places=2)

    def test_xlsx_export_structure_and_formulas(self) -> None:
        self.stock.set_stock_m("PRO|HEA300", 6.0)
        self.stock.set_unit_price("PRO|HEA300", 40.0)
        res = calculate_estimation(self.dataset, self.rules, self.stock)
        with tempfile.TemporaryDirectory() as tmp:
            out_xlsx = Path(tmp) / "test_teklif.xlsx"
            export_estimation_to_xlsx(self.dataset, res, self.rules, out_xlsx)
            self.assertTrue(out_xlsx.exists())
            with zipfile.ZipFile(out_xlsx, "r") as zf:
                names = set(zf.namelist())
                for req in (
                    "[Content_Types].xml",
                    "_rels/.rels",
                    "xl/workbook.xml",
                    "xl/styles.xml",
                    "xl/sharedStrings.xml",
                    "xl/worksheets/sheet1.xml",
                    "xl/worksheets/sheet2.xml",
                    "xl/worksheets/sheet3.xml",
                    "xl/worksheets/sheet4.xml",
                    "xl/worksheets/sheet5.xml",
                ):
                    self.assertIn(req, names)

                wb_xml = ET.fromstring(zf.read("xl/workbook.xml"))
                sheet_names = [el.attrib["name"] for el in wb_xml.iter() if el.tag.endswith("}sheet")]
                self.assertEqual(
                    sheet_names,
                    [
                        "Teklif_Ozeti",
                        "Plaka_Detay",
                        "Baglanti_Elemanlari",
                        "Boya_ve_Maliyet",
                        "Ham_Parca_Listesi",
                    ],
                )

                for s_name in (
                    "xl/worksheets/sheet1.xml",
                    "xl/worksheets/sheet2.xml",
                    "xl/worksheets/sheet3.xml",
                    "xl/worksheets/sheet4.xml",
                    "xl/worksheets/sheet5.xml",
                ):
                    raw_xml = zf.read(s_name)
                    self.assertIn(b'fitToPage="1"', raw_xml)
                    root = ET.fromstring(raw_xml)
                    prev_row = 0
                    for row_el in root.iter():
                        if row_el.tag.endswith("}row"):
                            r_num = int(row_el.attrib["r"])
                            self.assertGreater(r_num, prev_row)
                            prev_row = r_num
                        if row_el.tag.endswith("}f"):
                            self.assertFalse((row_el.text or "").startswith("="))

    def test_tekla_19_version_detection(self) -> None:
        from ferrocore.tekla.api_service import _detect_version_from_path, SUPPORTED_VERSIONS

        self.assertIn("19.0", SUPPORTED_VERSIONS)
        self.assertEqual(
            _detect_version_from_path(r"C:\Program Files\Tekla Structures\19.0\nt\bin\TeklaStructures.exe"),
            "19.0",
        )
        self.assertEqual(
            _detect_version_from_path(r"C:\Program Files\Tekla Structures\2026.0\bin\TeklaStructures.exe"),
            "2026.0",
        )

    def test_clean_fastener_names_plate_label_and_cutting_list(self) -> None:
        res = calculate_estimation(self.dataset, self.rules, self.stock)
        # Plate label should be "Plaka Kesimleri" (no "(Toplam)")
        self.assertEqual(res.plate_summary.display_name, "Plaka Kesimleri")
        # Fastener names must be clean without duplicated (8.8) or [Şantiye]
        for f in res.fastener_rows:
            self.assertNotIn("(", f.display_name)
            self.assertNotIn("[", f.display_name)
        self.assertIn("M20x60 Cıvata", {f.display_name for f in res.fastener_rows})

        # Cutting list angled vs straight separation
        cut = calculate_cutting_list(self.dataset, self.rules, exclude_plates=True)
        self.assertGreater(cut.angled_qty, 0)
        self.assertGreater(cut.straight_qty, 0)
        self.assertEqual(format_cut_angle_label(0, 0, 0, 0), "DÜZ")
        self.assertIn("AÇILI", format_cut_angle_label(15.0, 0, 15.0, 0))
        angled_profs = {r.profile for r in cut.angled_rows}
        straight_profs = {r.profile for r in cut.straight_rows}
        self.assertIn("IPE240", angled_profs)
        self.assertIn("RHS100*100*5", angled_profs)
        self.assertIn("HEA300", straight_profs)

        # Cutting list 3-sheet Excel export
        with tempfile.TemporaryDirectory() as tmp:
            cut_xlsx = Path(tmp) / "test_kesim.xlsx"
            export_cutting_list_to_xlsx(self.dataset, cut, cut_xlsx)
            self.assertTrue(cut_xlsx.exists())
            with zipfile.ZipFile(cut_xlsx, "r") as zf:
                wb_xml = ET.fromstring(zf.read("xl/workbook.xml"))
                names = [el.attrib["name"] for el in wb_xml.iter() if el.tag.endswith("}sheet")]
                self.assertEqual(
                    names,
                    ["Kesim_Listesi_Tumu", "Acisiz_Duz_Kesimler", "Acili_Kesimler"],
                )

    def test_cutting_list_merges_submm_same_pos_and_sorts_naturally(self) -> None:
        from ferrocore.core.models import ProjectMetadata, TeklaDataset

        ds = TeklaDataset(
            metadata=ProjectMetadata(project_name="SortMergeTest"),
            parts=[
                # Duplicate PART_POS with sub-mm Tekla numbering tolerance jitter (must merge!)
                RawPartRecord("L70*70*7", "L", "S235JR", "CAPRAZ", "1", "1", r"P\69", "M1", 4, 8021.24, 70.0, 234.48, 234.48, 7.31, 0.0),
                RawPartRecord("L70*70*7", "L", "S235JR", "CAPRAZ", "1", "1", r"P\69", "M1", 4, 8021.41, 70.0, 234.49, 234.49, 7.31, 0.0),
                # Out-of-order positions to verify natural ascending order: P\1, P\2, P\10, P\69, P\105
                RawPartRecord("L70*70*7", "L", "S235JR", "CAPRAZ", "1", "1", r"P\105", "M1", 1, 5000.0, 70.0, 36.5, 36.5, 7.31, 0.0),
                RawPartRecord("L70*70*7", "L", "S235JR", "CAPRAZ", "1", "1", r"P\10", "M1", 2, 1200.0, 70.0, 17.5, 17.5, 7.31, 0.0),
                RawPartRecord("L70*70*7", "L", "S235JR", "CAPRAZ", "1", "1", r"P\2", "M1", 3, 900.0, 70.0, 19.7, 19.7, 7.31, 0.0),
                RawPartRecord("L70*70*7", "L", "S235JR", "CAPRAZ", "1", "1", r"P\1", "M1", 1, 300.0, 70.0, 2.2, 2.2, 7.31, 0.0),
                # Unnumbered parts with different lengths MUST remain separate rows!
                RawPartRecord("IPE200", "I", "S235JR", "BEAM", "1", "1", r"P\?", "M2", 2, 3000.0, 100.0, 134.0, 134.0, 22.4, 0.0),
                RawPartRecord("IPE200", "I", "S235JR", "BEAM", "1", "1", r"P\?", "M2", 1, 4500.0, 100.0, 100.8, 100.8, 22.4, 0.0),
            ],
            fasteners=[],
        )
        cut = calculate_cutting_list(ds, self.rules, exclude_plates=True)
        l70_grp = next(g for g in cut.groups if g.profile == "L70*70*7")
        self.assertEqual([r.part_pos for r in l70_grp.rows], [r"P\1", r"P\2", r"P\10", r"P\69", r"P\105"])
        p69 = next(r for r in l70_grp.rows if r.part_pos == r"P\69")
        self.assertEqual(p69.qty, 8)
        self.assertEqual(p69.length_mm, 8021.0)

        ipe_grp = next(g for g in cut.groups if g.profile == "IPE200")
        self.assertEqual(len(ipe_grp.rows), 2)

    def test_profile_catalog_and_cutting_sheet_pdf(self) -> None:
        from ferrocore.exporters.pdf_cutting_sheet import export_cutting_sheet_to_pdf
        from ferrocore.core.profile_catalog import resolve_profile_geometry

        # EN/ISO Standard tables
        ipe240 = resolve_profile_geometry("IPE240")
        self.assertEqual(ipe240.family, "I")
        self.assertEqual((ipe240.h, ipe240.b), (240.0, 120.0))

        hea300 = resolve_profile_geometry("HEA300")
        self.assertEqual(hea300.family, "I")
        self.assertEqual((hea300.h, hea300.b), (290.0, 300.0))

        upn160 = resolve_profile_geometry("UPN160")
        self.assertEqual(upn160.family, "U")
        self.assertEqual((upn160.h, upn160.b), (160.0, 65.0))

        # Parametric profiles (including Turkish P120*60*2 and []120*60*2 hollow boxes!)
        rhs = resolve_profile_geometry("RHS100*100*5")
        self.assertEqual(rhs.family, "RHS")
        self.assertEqual((rhs.h, rhs.b, rhs.tw), (100.0, 100.0, 5.0))

        pbox = resolve_profile_geometry("P120*60*2")
        self.assertEqual(pbox.family, "RHS")
        self.assertEqual((pbox.h, pbox.b, pbox.tw), (120.0, 60.0, 2.0))

        bbox = resolve_profile_geometry("[]120*60*2")
        self.assertEqual(bbox.family, "RHS")
        self.assertEqual((bbox.h, bbox.b, bbox.tw), (120.0, 60.0, 2.0))

        bbox_sq = resolve_profile_geometry("[]80*4")
        self.assertEqual(bbox_sq.family, "RHS")
        self.assertEqual((bbox_sq.h, bbox_sq.b, bbox_sq.tw), (80.0, 80.0, 4.0))

        plate_chk = resolve_profile_geometry("PL20*400")
        self.assertEqual(plate_chk.family, "FLAT")

        pipe = resolve_profile_geometry("D114.3*4")
        self.assertEqual(pipe.family, "CHS")
        self.assertAlmostEqual(pipe.h, 114.3, places=1)

        ang = resolve_profile_geometry("L80*80*8")
        self.assertEqual(ang.family, "L")
        self.assertEqual((ang.h, ang.b, ang.tw), (80.0, 80.0, 8.0))

        purlin = resolve_profile_geometry("CC150*2.0")
        self.assertEqual(purlin.family, "C")

        rod = resolve_profile_geometry("D20")
        self.assertEqual(rod.family, "ROUND")
        self.assertEqual(rod.h, 20.0)

        # Verify chalk-marking bevel edge math (mm) against empirically proven live Tekla 3D solids
        from ferrocore.cad.cutting_drawing import compute_bevel_dims

        # 1. P60*120*3 P\88 (L=5996, H=60, E1Z=+45°, E2Z=-45°) -> YAN trapezoid \_____/ (bot_l=60, bot_r=60)
        d1, d2, tl, tr, bl, br, l_top, l_bot = compute_bevel_dims(5996.0, 60.0, 45.0, -45.0)
        self.assertEqual((d1, d2, tl, tr, bl, br, l_top, l_bot), (60, 60, 0, 0, 60, 60, 5996, 5876))

        # 2. IPE240 P\56 (L=2767, H=240, E1Z=+6.34°, E2Z=+6.34°) -> YAN parallelogram \_____\ (bot_l=27, top_r=27)
        d1, d2, tl, tr, bl, br, l_top, l_bot = compute_bevel_dims(2767.0, 240.0, 6.34, 6.34)
        self.assertEqual((d1, d2, tl, tr, bl, br, l_top, l_bot), (27, 27, 0, 27, 27, 0, 2740, 2740))

        # 3. UPN160 P\78 & P\98 (L=2582, B=65, E1Y=-10.43° / E2Y=+10.43°) -> TRUE ÜST GÖRÜNÜŞ (-Z/SIRT TOP, +Z/AĞIZ BOT)
        d1, d2, tl, tr, bl, br, l_top, l_bot = compute_bevel_dims(2582.0, 65.0, -10.43, 0.0, top_view=True)
        self.assertEqual((d1, d2, tl, tr, bl, br, l_top, l_bot), (12, 0, 0, 0, 12, 0, 2582, 2570))
        d1, d2, tl, tr, bl, br, l_top, l_bot = compute_bevel_dims(2582.0, 65.0, 0.0, 10.43, top_view=True)
        self.assertEqual((d1, d2, tl, tr, bl, br, l_top, l_bot), (0, 12, 0, 0, 0, 12, 2582, 2570))

        # 4. L100*100*10 P\48 & P\27 (L=12122, B=100, E1Y=-10.43° / E2Y=+10.43°) -> chiral-exact TRUE ÜST GÖRÜNÜŞ
        d1, d2, tl, tr, bl, br, l_top, l_bot = compute_bevel_dims(12122.0, 100.0, -10.43, 0.0, top_view=True)
        self.assertEqual((d1, d2, tl, tr, bl, br, l_top, l_bot), (18, 0, 0, 0, 18, 0, 12122, 12104))
        d1, d2, tl, tr, bl, br, l_top, l_bot = compute_bevel_dims(12122.0, 100.0, 0.0, 10.43, top_view=True)
        self.assertEqual((d1, d2, tl, tr, bl, br, l_top, l_bot), (0, 18, 0, 0, 0, 18, 12122, 12104))

        # Verify compound dual-axis (90° rotate) detection & bevel summary
        from ferrocore.exporters.pdf_cutting_sheet import _bevel_summary_for_row, _is_compound_cut

        cut = calculate_cutting_list(self.dataset, self.rules, exclude_plates=True)
        upn_comp = next(r for r in cut.angled_rows if r.profile == "UPN160" and r.part_pos == "P7")
        self.assertTrue(_is_compound_cut(upn_comp))
        comp_txt, comp_view = _bevel_summary_for_row(upn_comp)
        self.assertIn("ÇİFT AÇI", comp_txt)
        self.assertIn("90° ÇEVİR", comp_view)

        # Generate real printer-friendly Kesim Föyü PDF (only angled items get 2D drawing cards)
        cut_straight_only = calculate_cutting_list(self.dataset, self.rules, exclude_plates=True, mode="STRAIGHT")
        with tempfile.TemporaryDirectory() as tmp:
            pdf_path = Path(tmp) / "test_kesim_foyu.pdf"
            export_cutting_sheet_to_pdf(self.dataset, cut, pdf_path)
            self.assertTrue(pdf_path.exists())
            raw = pdf_path.read_bytes()
            self.assertTrue(raw.startswith(b"%PDF-"))
            self.assertGreater(len(raw), 10_000)

            pdf_straight = Path(tmp) / "test_duz_only.pdf"
            export_cutting_sheet_to_pdf(self.dataset, cut_straight_only, pdf_straight)
            raw_s = pdf_straight.read_bytes()
            self.assertTrue(raw_s.startswith(b"%PDF-"))
            # Straight-only PDF has NO 2D drawing page -> strictly smaller than full PDF with angled cards
            self.assertLess(len(raw_s), len(raw))

    def test_pyside6_headless_ui_and_stock_edit(self) -> None:
        from PySide6.QtCore import QCoreApplication
        from PySide6.QtWidgets import QApplication
        from ferrocore.ui.main_window import MainWindow

        app = QApplication.instance() or QApplication([])
        from ferrocore.data.database import FerroCoreDatabase
        _tmp_db_dir = tempfile.TemporaryDirectory()
        win = MainWindow(db=FerroCoreDatabase(Path(_tmp_db_dir.name) / 'ui_test.db'))
        # Startup MUST be clean/empty (no auto-loaded demo project!)
        self.assertEqual(len(win.dataset.parts), 0)
        self.assertEqual(len(win.result.profile_rows), 0)

        # Explicitly load sample dataset to verify stock edit, profile exclusion & PNL* cross-sync
        ds_sample = create_sample_dataset()
        ds_sample.parts.append(
            RawPartRecord("PNL40", "B", "RAL9002", "CATI_PNL", "8", "1", "PN1", "A1", 10, 6000.0, 1000.0, 120.0, 120.0, 2.0, 60000000.0)
        )
        win.load_dataset(ds_sample)
        self.assertIsNotNone(win.result)
        orig_bars = next(r for r in win.result.profile_rows if r.profile == "HEA300").bar_count
        self.assertEqual(orig_bars, 3)

        # Verify PNL* cross-sync between DB (Panel List) and Metraj Özeti
        win.db.save_panel_name_map({"PNL40": "40mm Çatı Paneli RAL9002"})
        win.recalculate_and_refresh()
        pnl_row = next(r for r in win.result.profile_rows if r.profile == "PNL40")
        self.assertEqual(pnl_row.display_name, "40mm Çatı Paneli RAL9002")

        # Verify profile exclusion (e.g. removing unwanted concrete block / dummy profile) + restore
        win._on_exclude_profile("UPN160")
        self.assertNotIn("UPN160", {r.profile for r in win.result.profile_rows})
        win._on_restore_excluded()
        self.assertIn("UPN160", {r.profile for r in win.result.profile_rows})

        # Simulate user editing HEA300 stock inline (col 0 = Profil, col 2 = Stok, col 7 = Kalite)
        hea_row = -1
        for r in range(win.tbl_main.rowCount()):
            if win.tbl_main.item(r, 0) and win.tbl_main.item(r, 0).text() == "HEA300":
                hea_row = r
                break
        self.assertGreaterEqual(hea_row, 0)
        win.tbl_main.item(hea_row, 2).setText("6,0")
        QCoreApplication.processEvents()
        new_bars = next(r for r in win.result.profile_rows if r.profile == "HEA300").bar_count
        self.assertEqual(new_bars, 2)

        # Verify Right-Side Inspector stock edit updates calculation live
        win.spn_insp_stock.setValue(18.0)
        QCoreApplication.processEvents()
        insp_bars = next(r for r in win.result.profile_rows if r.profile == "HEA300").bar_count
        self.assertEqual(insp_bars, 1)

        # Verify Stock page inspector & Plate page inspector & Cost page inspector exist and work
        win.switch_page(1)
        win.spn_sinsp_stock.setValue(12.0)
        QCoreApplication.processEvents()
        win.switch_page(2)
        win.spn_pinsp_stock.setValue(25.0)
        QCoreApplication.processEvents()
        self.assertGreater(win.result.plate_summary.stock_kg, 0.0)
        win.switch_page(4)  # Kesim Listesi (7 columns matching reference -- KesimListesi.rpt, NO Kalite!)
        self.assertGreater(win.tbl_cut.rowCount(), 0)
        self.assertEqual(win.tbl_cut.columnCount(), 7)
        cut_headers = [win.tbl_cut.horizontalHeaderItem(c).text() for c in range(win.tbl_cut.columnCount())]
        self.assertEqual(
            cut_headers,
            ["Poz", "Adet", "Profil", "Uzunluk (mm)", "Açı / Kesim", "Tekil (kg)", "Toplam (kg)"],
        )
        self.assertNotIn("Kalite", cut_headers)
        win.switch_page(5)  # Maliyet & Boya
        win.spn_minsp_price.setValue(42.0)
        QCoreApplication.processEvents()
        self.assertGreater(win.result.totals.total_estimated_cost, 0.0)

        # Verify explicit light & dark cell contrast foreground colors
        win.switch_page(0)
        self.assertEqual(win.tbl_main.item(hea_row, 0).foreground().color().name(), "#0f172a")
        self.assertEqual(win.tbl_main.item(hea_row, 2).foreground().color().name(), "#78350f")
        win.toggle_theme()
        self.assertTrue(win.is_dark_mode)
        self.assertEqual(win.tbl_main.item(hea_row, 0).foreground().color().name(), "#f8fafc")
        self.assertEqual(win.tbl_main.item(hea_row, 2).foreground().color().name(), "#fde68a")

        # Verify unified fastener table allows inline Gijon stock editing (col 2 = Stok, col 5 = Standart/Kalite)
        d20_row = -1
        for r in range(win.tbl_fasteners.rowCount()):
            t_item = win.tbl_fasteners.item(r, 0)
            n_item = win.tbl_fasteners.item(r, 1)
            if t_item and n_item and t_item.text() == "Gijon (1m)" and n_item.text().startswith("D20"):
                d20_row = r
                break
        self.assertGreaterEqual(d20_row, 0)
        win.tbl_fasteners.item(d20_row, 2).setText("2,5")
        QCoreApplication.processEvents()
        d20_bars = next(g for g in win.result.gijon_summaries if g.profile == "D20").bar_count_1m
        self.assertEqual(d20_bars, 12)

        # Verify auto-switch to Kesim Listesi when loading a KESIM report_mode dataset
        ds_kesim = create_sample_dataset()
        ds_kesim.metadata.report_mode = "KESIM"
        win.load_dataset(ds_kesim)
        self.assertEqual(win.stack.currentIndex(), 4)

        win.toggle_theme()
        win.close()



    def test_database_migrations_settings_and_history(self) -> None:
        from ferrocore.data.database import FerroCoreDatabase, SCHEMA_VERSION

        with tempfile.TemporaryDirectory() as tmp:
            db = FerroCoreDatabase(Path(tmp) / "ferrocore.db")
            self.assertEqual(db.get_schema_version(), SCHEMA_VERSION)

            rules = db.load_rules()
            rules.default_other_bar_m = 9.0
            rules.currency = "USD"
            db.save_rules(rules)

            loaded = db.load_rules()
            self.assertAlmostEqual(loaded.default_other_bar_m, 9.0, places=2)
            self.assertEqual(loaded.currency, "USD")

            db.record_recent_project(Path(tmp) / "p1.tmetraj", "Proje A", "Aşama 1", "KESIM", "2026.0")
            recents = db.list_recent_projects()
            self.assertEqual(len(recents), 1)
            self.assertEqual(recents[0]["project_name"], "Proje A")

            db.record_export("KESIM_PDF_HEADLESS", "Proje A", Path(tmp) / "out.pdf", piece_count=42, total_weight_kg=1234.5)
            hist = db.list_export_history()
            self.assertEqual(len(hist), 1)
            self.assertEqual(hist[0]["piece_count"], 42)

    def test_headless_kesim_pdf_mode_writes_to_source_dir(self) -> None:
        from ferrocore.data.database import FerroCoreDatabase
        from ferrocore.main import run_headless_kesim_pdf

        with tempfile.TemporaryDirectory() as tmp:
            reports_dir = Path(tmp) / "Reports"
            reports_dir.mkdir()
            ds = create_sample_dataset()
            ds.metadata.report_mode = "KESIM"
            tmetraj = reports_dir / "Kesim_Listesi.tmetraj"
            write_tmetraj(ds, tmetraj)

            db = FerroCoreDatabase(Path(tmp) / "ferrocore.db")
            pdf_out = run_headless_kesim_pdf(tmetraj, db=db, auto_open=False)
            self.assertTrue(pdf_out.exists())
            self.assertEqual(pdf_out.parent.resolve(), reports_dir.resolve())
            self.assertTrue(pdf_out.read_bytes().startswith(b"%PDF-"))
            hist = db.list_export_history()
            self.assertEqual(len(hist), 1)
            self.assertEqual(hist[0]["export_type"], "KESIM_PDF_HEADLESS")

    def test_tekla_integrator_template_selection(self) -> None:
        from ferrocore.tekla.integrator import install_tekla_integration, select_template_variant

        self.assertEqual(select_template_variant("19.0"), "v19")
        self.assertEqual(select_template_variant("21.1"), "v19")
        self.assertEqual(select_template_variant("2023.0"), "modern")
        self.assertEqual(select_template_variant("2025.0"), "modern")
        self.assertEqual(select_template_variant("2026.0"), "modern")

        with tempfile.TemporaryDirectory() as tmp:
            fake_root = Path(tmp) / "Tekla"
            r19 = fake_root / "19.0" / "Environments" / "default" / "template"
            r26 = fake_root / "2026.0" / "Environments" / "default" / "Steel" / "Detailing" / "ReportsAndTemplates"
            m26 = fake_root / "2026.0" / "Environments" / "common" / "macros" / "modeling"
            r19.mkdir(parents=True)
            r26.mkdir(parents=True)
            m26.mkdir(parents=True)

            rep = install_tekla_integration(fake_root, register_assoc=False)
            self.assertTrue((r19 / "-- Panel_Listesi.tmetraj.rpt").exists())
            self.assertTrue((r26 / "-- Panel_Listesi.tmetraj.rpt").exists())
            self.assertTrue((m26 / "FerroCore_Panel.cs").exists())
            self.assertGreaterEqual(len(rep.templates_deployed), 6)

    def test_company_profile_persistence_and_outputs(self) -> None:
        from ferrocore.core.models import CompanyProfile
        from ferrocore.data.database import FerroCoreDatabase
        from ferrocore.exporters.pdf_cutting_sheet import export_cutting_sheet_to_pdf

        with tempfile.TemporaryDirectory() as tmp:
            db = FerroCoreDatabase(Path(tmp) / "ferrocore.db")
            cp = CompanyProfile(
                company_name="ADL Çelik Yapı A.Ş.",
                address="İstanbul OSB",
                phone="+90 212 555 00 00",
                email="info@adlcelik.com",
                signatory_name="Adil Şerif ÖZDEN",
                signatory_title="Proje Müdürü",
            )
            db.save_company_profile(cp)
            loaded = db.load_company_profile()
            self.assertEqual(loaded.company_name, "ADL Çelik Yapı A.Ş.")
            self.assertEqual(loaded.signatory_name, "Adil Şerif ÖZDEN")
            self.assertIn("İstanbul OSB", loaded.contact_line)

            # 1) Excel Teklif Listesi includes company name, contact & signatory cleanly
            res = calculate_estimation(self.dataset, self.rules, self.stock)
            out_xlsx = Path(tmp) / "teklif_company.xlsx"
            export_estimation_to_xlsx(self.dataset, res, self.rules, out_xlsx, company=loaded)
            with zipfile.ZipFile(out_xlsx, "r") as zf:
                ss = zf.read("xl/sharedStrings.xml").decode("utf-8")
                self.assertIn("ADL Çelik Yapı A.Ş.", ss)
                self.assertIn("Adil Şerif ÖZDEN", ss)
                self.assertIn("İstanbul OSB", ss)

            # 2) Kesim Föyü PDF accepts company (company name only) and produces valid PDF
            cut = calculate_cutting_list(self.dataset, self.rules, exclude_plates=True)
            out_pdf = Path(tmp) / "kesim_company.pdf"
            export_cutting_sheet_to_pdf(self.dataset, cut, out_pdf, company=loaded)
            self.assertTrue(out_pdf.exists())
            self.assertTrue(out_pdf.read_bytes().startswith(b"%PDF-"))

    def test_panel_extraction_renaming_and_pdf_export(self) -> None:
        from PySide6.QtGui import QColor, QImage
        from ferrocore.core.calculator import calculate_panel_list, extract_panel_profiles
        from ferrocore.core.models import CompanyProfile, ProjectMetadata, TeklaDataset
        from ferrocore.exporters.pdf_panel_list import export_panel_list_to_pdf

        ds = TeklaDataset(
            metadata=ProjectMetadata(
                project_name="Hangar Panel",
                title2="Hangar Binası",
                title1="Çatı & Cephe Panelleri",
                report_date="20.12.2026",
                report_mode="PANEL",
            ),
            parts=[
                RawPartRecord("PNL40", "B", "RAL9002", "CATI_PNL", "1", "1", "PN1", "A1", 10, 6200.02, 1000.0),
                RawPartRecord("PNL40", "B", "RAL9002", "CATI_PNL", "1", "1", "PN2", "A1", 4, 6199.98, 1000.0),
                RawPartRecord("PNL40", "B", "RAL9002", "CATI_PNL", "1", "1", "PN3", "A1", 8, 4500.0, 1000.0),
                RawPartRecord("PNL50*1000", "B", "RAL7016", "CEPHE_PNL", "2", "1", "PN4", "A2", 12, 5000.0, 1000.0),
                RawPartRecord("HEA300", "I", "S275JR", "KOLON", "1", "1", "P1", "K1", 2, 7500.0, 300.0),
            ],
        )

        profs = extract_panel_profiles(ds)
        self.assertEqual([p[0] for p in profs], ["PNL40", "PNL50*1000"])
        self.assertEqual(profs[0][1], 22)
        self.assertEqual(profs[1][1], 12)

        rename_map = {
            "PNL40": "40mm Poliüretan Çatı Paneli RAL9002",
            "PNL50*1000": "50mm Cephe Paneli RAL7016",
        }
        panel_res = calculate_panel_list(ds, rename_map)
        self.assertEqual(len(panel_res.groups), 2)
        self.assertEqual(panel_res.total_qty, 34)
        # 14*6.2 + 8*4.5 + 12*5.0 = 86.8 + 36.0 + 60.0 = 182.8 m
        self.assertAlmostEqual(panel_res.total_length_m, 182.8, places=2)
        g_cati = next(g for g in panel_res.groups if "Çatı" in g.display_name)
        # Sub-mm 6200.02 and 6199.98 merged into 6200 mm (14 adet)
        self.assertEqual(len(g_cati.rows), 2)
        self.assertEqual(g_cati.rows[0].length_mm, 6200.0)
        self.assertEqual(g_cati.rows[0].qty, 14)

        with tempfile.TemporaryDirectory() as tmp:
            # Create dummy PNG logo & signature to verify image embedding path
            logo_p = Path(tmp) / "logo.png"
            sig_p = Path(tmp) / "sig.png"
            img = QImage(120, 40, QImage.Format.Format_ARGB32)
            img.fill(QColor("#0B4F8A"))
            img.save(str(logo_p), "PNG")
            img.save(str(sig_p), "PNG")

            cp = CompanyProfile(
                company_name="ADL Çelik Yapı A.Ş.",
                address="İstanbul",
                phone="+90 212 555 00 00",
                signatory_name="Adil Şerif ÖZDEN",
                signatory_title="İnş. Müh.",
                logo_path=str(logo_p),
                signature_path=str(sig_p),
            )
            out_pdf = Path(tmp) / "panel_listesi.pdf"
            export_panel_list_to_pdf(ds, panel_res, out_pdf, company=cp)
            self.assertTrue(out_pdf.exists())
            raw = out_pdf.read_bytes()
            self.assertTrue(raw.startswith(b"%PDF-"))
            self.assertGreater(len(raw), 5_000)

    def test_panel_rename_dialog_headless(self) -> None:
        from PySide6.QtWidgets import QApplication
        from ferrocore.ui.panel_dialog import PanelRenameDialog

        _app = QApplication.instance() or QApplication([])
        dlg = PanelRenameDialog(
            [("PNL40", 14, 86.8), ("PNL50", 12, 60.0)],
            {"PNL40": "40mm Çatı Paneli"},
            project_label="Test Hangar",
            lang="en",
        )
        rmap = dlg.get_rename_map()
        self.assertEqual(rmap["PNL40"], "40mm Çatı Paneli")
        self.assertEqual(rmap["PNL50"], "PNL50")
        dlg.close()

    def test_i18n_split_languages_norms_and_localized_rpts(self) -> None:
        from ferrocore.core.profile_catalog import resolve_profile_geometry
        from ferrocore.core.updater import parse_semver
        from ferrocore.data.database import FerroCoreDatabase
        from ferrocore.exporters.pdf_cutting_sheet import export_cutting_sheet_to_pdf
        from ferrocore.tekla.integrator import install_tekla_integration

        # DIN (DE) & BS/AISC (EN) profile geometry norms
        self.assertEqual(resolve_profile_geometry("IPB240").family, "I")
        self.assertEqual(resolve_profile_geometry("U160").family, "U")
        self.assertEqual(resolve_profile_geometry("QRO100*5").family, "RHS")
        self.assertEqual(resolve_profile_geometry("RO114.3*4").family, "CHS")
        self.assertEqual(resolve_profile_geometry("UB254*146*31").family, "I")
        self.assertEqual(resolve_profile_geometry("PFC200*75*23").family, "U")
        self.assertEqual(resolve_profile_geometry("W12X26").family, "I")
        self.assertEqual(resolve_profile_geometry("HSS100*100*6").family, "RHS")

        # Classification of DE/EN plates, nuts and rods
        self.assertEqual(classify_part(RawPartRecord("BLECH12*300"), self.rules), "PLATE")
        self.assertEqual(classify_part(RawPartRecord("PLATE15*400"), self.rules), "PLATE")
        self.assertEqual(classify_part(RawPartRecord("MUTTER_M20"), self.rules), "NUT_M")
        self.assertEqual(classify_part(RawPartRecord("RD20"), self.rules), "GIJON")

        # Semver comparator
        self.assertGreater(parse_semver("v1.2.0"), parse_semver("1.1.1"))
        self.assertEqual(parse_semver("1.2.0"), (1, 2, 0))

        with tempfile.TemporaryDirectory() as tmp:
            # Independent UI lang vs Report lang persistence
            db = FerroCoreDatabase(Path(tmp) / "i18n.db")
            db.save_languages("tr", "de")
            self.assertEqual(db.load_languages(), ("tr", "de"))

            # Localized Tekla .rpt deployment + stale language cleanup
            fake_root = Path(tmp) / "Tekla"
            r26 = fake_root / "2026.0" / "Environments" / "default" / "Steel" / "Detailing" / "ReportsAndTemplates"
            r26.mkdir(parents=True)
            install_tekla_integration(fake_root, register_assoc=False, lang="en")
            self.assertTrue((r26 / "-- Cutting_List.tmetraj.rpt").exists())
            self.assertTrue((r26 / "-- Proposal_List.tmetraj.rpt").exists())
            install_tekla_integration(fake_root, register_assoc=False, lang="de")
            self.assertTrue((r26 / "-- Schnittliste.tmetraj.rpt").exists())
            self.assertTrue((r26 / "-- Paneelliste.tmetraj.rpt").exists())
            self.assertFalse((r26 / "-- Cutting_List.tmetraj.rpt").exists())

            # EN & DE Cutting List PDF generation
            cut = calculate_cutting_list(self.dataset, self.rules, exclude_plates=True)
            for lc in ("en", "de"):
                pdf_p = Path(tmp) / f"cut_{lc}.pdf"
                export_cutting_sheet_to_pdf(self.dataset, cut, pdf_p, lang=lc)
                self.assertTrue(pdf_p.exists() and pdf_p.read_bytes().startswith(b"%PDF-"))

    def test_ui_en_de_localization_and_cad_number_format(self) -> None:
        from PySide6.QtCore import QCoreApplication
        from PySide6.QtWidgets import QApplication
        from ferrocore.cad.cutting_drawing import _fmt_mm, _fmt_t
        from ferrocore.data.database import FerroCoreDatabase
        from ferrocore.ui.main_window import MainWindow

        # CAD number formatting consistency across TR / EN / DE
        self.assertEqual(_fmt_mm(4200.0, "en"), "4,200")
        self.assertEqual(_fmt_mm(4200.0, "tr"), "4.200")
        self.assertEqual(_fmt_mm(4200.0, "de"), "4.200")
        self.assertEqual(_fmt_t(7.5, "en"), "7.5")
        self.assertEqual(_fmt_t(7.5, "tr"), "7,5")
        self.assertEqual(_fmt_t(7.5, "de"), "7,5")

        _app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as tmp:
            db = FerroCoreDatabase(Path(tmp) / "ui_i18n.db")
            for lang_code, expected_grand, expected_plate, expected_mat, expected_bd_need in (
                ("en", "GRAND TOTAL", "Plate Cuts", "All Grades", "Required Length:"),
                ("de", "GESAMTSUMME", "Blechzuschnitte", "Alle Güten", "Bedarfslänge:"),
            ):
                db.save_languages(lang_code, lang_code)
                win = MainWindow(db=db)
                win.load_dataset(create_sample_dataset())
                QCoreApplication.processEvents()

                self.assertEqual(win.cmb_material.itemText(0), expected_mat)
                self.assertEqual(win.bd_key_labels["need"].text(), expected_bd_need)
                row_texts = [
                    win.tbl_main.item(r, 0).text()
                    for r in range(win.tbl_main.rowCount())
                    if win.tbl_main.item(r, 0)
                ]
                self.assertIn(expected_plate, row_texts)
                self.assertIn(expected_grand, row_texts)

                # Ensure no leftover Turkish strings remain in filter bar, KPIs, table or inspector
                all_texts = " | ".join(
                    [
                        win.txt_search.placeholderText(),
                        win.cmb_material.itemText(0),
                        win.cmb_class.itemText(0),
                        win.cmb_phase.itemText(0),
                        win.chk_split_mat.text(),
                        win.btn_reset_filter.text(),
                        win.kpi_net.lbl_sub.text(),
                        win.kpi_gross.lbl_sub.text(),
                        win.kpi_plate.lbl_sub.text(),
                        win.kpi_stock_paint.lbl_sub.text(),
                        win.lbl_insp_stock_hdr.text(),
                        win.btn_q0.text(),
                        win.lbl_insp_bar_hdr.text(),
                        *[kl.text() for kl in win.bd_key_labels.values()],
                        *row_texts,
                    ]
                )
                for forbidden_tr in (
                    "Tüm Kaliteler",
                    "Tüm Class",
                    "Tüm Fazlar",
                    "Kaliteye Göre Ayır",
                    "Filtreyi Temizle",
                    "Plaka Kesimleri",
                    "GENEL TOPLAM",
                    "ELDEKİ STOK DÜŞÜMÜ",
                    "TİCARİ BOY SEÇİMİ",
                    "Gereken Boy:",
                    "Eldeki Stok:",
                    "Net İhtiyaç:",
                    "Ticari Sipariş:",
                    "Birim Brüt:",
                    "Proje Net:",
                    "Sipariş Brüt:",
                    "Boya Alanı:",
                    "ton proje neti",
                ):
                    self.assertNotIn(forbidden_tr, all_texts, f"Found '{forbidden_tr}' in {lang_code} UI!")
                win.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
