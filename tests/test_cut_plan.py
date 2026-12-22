"""Cutting plan tests: geometry is checked from 3D corner points, independent of the planner."""

from __future__ import annotations

import itertools
import math
import os
import random
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from ferrocore.core.cut_plan import _orientations, build_cut_plan
from ferrocore.core.models import RawPartRecord, RuleSettings, TeklaDataset
from ferrocore.core.parser import create_sample_dataset
from ferrocore.core.profile_catalog import resolve_profile_geometry
from ferrocore.data.stock_repository import create_stock_repository


def part(profile: str, pos: str, length: float, qty: int, angles=(0.0, 0.0, 0.0, 0.0), material="S235JR") -> RawPartRecord:
    return RawPartRecord(
        profile=profile, material=material, part_pos=pos, length_mm=length, qty=qty,
        weight_net_kg=length * qty * 0.01, weight_gross_kg=length * qty * 0.01, weight_m=10.0,
        end1_angle_y=angles[0], end1_angle_z=angles[1], end2_angle_y=angles[2], end2_angle_z=angles[3],
    )


def tan(deg: float) -> float:
    return math.tan(math.radians(deg))


def corners(geom):
    return [(sy * geom.h / 2, sz * geom.b / 2) for sy in (-1, 1) for sz in (-1, 1)]


def plane_x(center: float, face, y: float, z: float) -> float:
    return center - tan(face[1]) * y - tan(face[0]) * z


class CutPlanTests(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = RuleSettings()

    def plan(self, parts, **kw):
        return build_cut_plan(TeklaDataset(parts=parts), self.rules, **kw)

    def check(self, plan, parts) -> None:
        """No overlap, everything inside the material, all parts present, remnants carried on."""
        placed: Counter = Counter()
        for g in plan.groups:
            pts = corners(g.geom)
            prev = None
            bars = 0
            for row in g.rows:
                self.assertEqual(row.first_bar, bars + 1)
                bars = row.last_bar
                if row.carry_mm > 0:
                    self.assertTrue(prev.remnant_used)
                    self.assertAlmostEqual(row.carry_mm, prev.remnant_mm, delta=0.5)
                    self.assertGreaterEqual(row.carry_mm, plan.min_splice_mm - 0.5)
                for p in row.parts:
                    placed[(g.profile, p.row.part_pos)] += row.repeat
                    lo = [plane_x(p.start, p.left, *c) for c in pts]
                    hi = [plane_x(p.end, p.right, *c) for c in pts]
                    for c, x in zip(pts, lo):
                        self.assertGreaterEqual(x, plane_x(0.0, row.front, *c) - 0.01)
                    self.assertLessEqual(max(hi), row.total + 0.01)
                    self.assertAlmostEqual(max(hi) - min(lo), p.row.length_mm, delta=0.05)
                    for s in row.splices:
                        if p.start < s.pos < p.end and not row.short_splice:
                            self.assertGreaterEqual(s.pos - p.start, plan.min_splice_mm - 1)
                            self.assertGreaterEqual(p.end - s.pos, plan.min_splice_mm - 1)
                for a, b in itertools.pairwise(row.parts):
                    for c in pts:
                        gap = plane_x(b.start, b.left, *c) - plane_x(a.end, a.right, *c)
                        self.assertGreaterEqual(gap, plan.kerf_mm - 0.01)
                prev = row
            self.assertEqual(bars, g.bar_count)
            self.assertGreaterEqual(g.bar_count * g.bar_mm + 0.01, sum(
                (p.end - p.start) * r.repeat for r in g.rows for p in r.parts))
        want: Counter = Counter()
        for p in parts:
            want[(p.profile, p.part_pos)] += p.qty
        self.assertEqual(placed, want)

    def test_remnant_is_welded_to_next_bar(self) -> None:
        parts = [part("HEB300", "K1", 7210, 26)]
        plan = self.plan(parts)
        self.check(plan, parts)
        g = plan.groups[0]
        # Without welding every column needs its own 12 m bar (26); welded it is the bare minimum
        self.assertEqual(g.bar_count, math.ceil(26 * 7210 / 12000))
        self.assertEqual(g.splice_count, g.bar_count - 1)

    def test_straight_material_balance(self) -> None:
        parts = [part("IPE200", "P1", 5660, 9), part("IPE200", "P2", 3472, 7), part("IPE200", "P3", 450, 20)]
        plan = self.plan(parts)
        self.check(plan, parts)
        for r in plan.groups[0].rows:
            new = (r.last_bar - r.first_bar + 1) // r.repeat
            self.assertAlmostEqual(r.total, r.carry_mm - r.trim_mm + new * 12000, delta=0.01)
            self.assertAlmostEqual(
                r.total, sum(p.end - p.start for p in r.parts) + len(r.parts) * 3.0 + r.remnant_mm, delta=3.01
            )

    def test_angled_run_keeps_saw_angle_and_splices_at_it(self) -> None:
        parts = [part("P60*120*3", "P88", 5996, 40, (0, 45, 0, -45))]
        plan = self.plan(parts)
        self.check(plan, parts)
        g = plan.groups[0]
        self.assertEqual(g.saw_turns, 1)  # set to 45 degrees once
        carried = [r.splices[0] for r in g.rows if r.carry_mm > 0]
        self.assertTrue(carried)
        for s in carried:
            self.assertEqual({abs(a) for a in s.face}, {0.0, 45.0})
        # Neighbouring trapezoids share one cut
        parts = [part("RHS100*100*5", "C1", 1500, 12, (0, 45, 0, -45))]
        plan = self.plan(parts)
        self.check(plan, parts)
        a, b = plan.groups[0].rows[0].parts[:2]
        self.assertEqual(a.right, b.left)
        self.assertAlmostEqual(b.start - a.end, 3.0 * math.sqrt(2), places=3)

    def test_parts_longer_than_bar(self) -> None:
        parts = [part("L100*100*10", "P27", 12122, 5, (0, 0, 10.43, 0)), part("L100*100*10", "P28", 11818, 4)]
        plan = self.plan(parts)
        self.check(plan, parts)
        self.assertFalse(any(r.short_splice for r in plan.groups[0].rows))

    def test_random_lists(self) -> None:
        rng = random.Random(7)
        for profile in ("IPE240", "UPN160", "L100*100*10", "L100*50*8", "RHS100*60*5", "D114.3*4"):
            for _ in range(6):
                parts = []
                for i in range(rng.randint(1, 8)):
                    ang = [0.0] * 4
                    axis = rng.choice((0, 1, None))
                    if axis is not None:
                        ang[axis] = rng.choice((0, 10.4, -30, 45, -45))
                        ang[axis + 2] = rng.choice((0, 10.4, 30, 45, -45))
                    parts.append(part(profile, f"P{i}", rng.randint(700, 13000), rng.randint(1, 9), ang))
                with self.subTest(profile=profile, parts=[(p.length_mm, p.qty) for p in parts]):
                    self.check(self.plan(parts), parts)

    def test_orientations_are_real_rotations(self) -> None:
        """Flipped parts must stay the same solid: compare with explicit 3D rotations, never mirrors."""
        rx, ry, rz = ((1, -1, -1), (-1, 1, -1), (-1, -1, 1))
        cases = {"IPE240": (rx, ry, rz), "UPN160": (rz,), "L100*50*8": ()}
        left, right, length = (10.0, 20.0), (-15.0, 5.0), 3000.0
        for profile, rots in cases.items():
            geom = resolve_profile_geometry(profile)
            allowed = [(left, right)]
            for sx, sy, sz in rots:
                faces = []
                for center, face in ((0.0, left), (length, right)):
                    # Rotate three points of the plane and read its slopes again
                    pt = {}
                    for y, z in ((0, 0), (1, 0), (0, 1)):
                        pt[(sy * y, sz * z)] = sx * plane_x(center, face, y, z)
                    base = pt[(0, 0)]
                    slope_y = next((x - base) / k[0] for k, x in pt.items() if k[0])
                    slope_z = next((x - base) / k[1] for k, x in pt.items() if k[1])
                    faces.append((base, (round(-math.degrees(math.atan(slope_z)), 2),
                                         round(-math.degrees(math.atan(slope_y)), 2))))
                faces.sort()
                allowed.append((faces[0][1], faces[1][1]))
            self.assertEqual(set(_orientations(left, right, geom)), set(allowed), profile)

    def test_materials_bar_override_and_skipped(self) -> None:
        stock = create_stock_repository(persistent=False)
        stock.set_custom_bar_m("PRO|IPE200", 15.0)
        parts = [part("IPE200", "P1", 5000, 3), part("IPE200", "P2", 5000, 3, material="S355JR")]
        plan = self.plan(parts, stock=stock)
        self.assertEqual([(g.material, g.bar_mm, g.bar_count) for g in plan.groups],
                         [("S235JR", 15000.0, 2), ("S355JR", 15000.0, 2)])
        sample = build_cut_plan(create_sample_dataset(), self.rules)
        self.assertTrue({"D20", "D16", "CC150*2.0"} <= {r.profile for r in sample.skipped})
        self.assertFalse({"D20", "CC150*2.0"} & {g.profile for g in sample.groups})

    def test_pdf_in_all_languages(self) -> None:
        from PySide6.QtCore import QBuffer, QIODevice
        from PySide6.QtPdf import QPdfDocument

        from ferrocore.exporters.pdf_cut_plan import export_cut_plan_to_pdf

        ds = create_sample_dataset()
        ds.parts += [part("L60*60*6", f"P{i}", 600 + 37 * i, 20) for i in range(25)]
        plan = build_cut_plan(ds, self.rules)
        with tempfile.TemporaryDirectory() as tmp:
            for lang, title, weld in (("tr", "KESİM PLANI", "EK"), ("en", "CUTTING PLAN", "WELD"), ("de", "SCHNITTPLAN", "STOSS")):
                out = export_cut_plan_to_pdf(ds, plan, Path(tmp) / f"{lang}.pdf", lang=lang)
                buf = QBuffer()
                buf.setData(out.read_bytes())
                buf.open(QIODevice.OpenModeFlag.ReadOnly)
                out.unlink()  # fails if the exporter still holds the file
                doc = QPdfDocument()
                doc.load(buf)
                pages = doc.pageCount()
                self.assertGreater(pages, 2)
                text = "\n".join(doc.getAllText(i).text() for i in range(pages))
                doc.close()
                self.assertIn(title, text)
                self.assertIn(weld, text)
                self.assertIn(f"{pages} / {pages}", text)


if __name__ == "__main__":
    unittest.main()
