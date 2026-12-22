"""Saw cutting plan for shops that weld every remnant to the next stock bar.

Lengths run along the profile centre line, where a cut plane sits at the middle of its bevel.
Two parallel cut planes therefore share one saw cut, and a part takes less bar than its overall
(tip to tip) length. Cut planes use the sign rules of docs/TEKLA_ANGLES_SPEC.md: at both ends the
plane is ``x = x0 - tan(angle_z) * Y - tan(angle_y) * Z``, so equal signed angles mean parallel.

When the last cut before a remnant was angled, the saw stays at that angle: the new bar is trimmed
to it and welded to the angled end of the remnant, which leaves the remnant's mill end in front.
"""

from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from ferrocore.core.calculator import (
    _natural_pos_key,
    calculate_cutting_list,
    default_commercial_bar_m,
    is_panel_part,
)
from ferrocore.core.models import CuttingListRow, FilterCriteria, RuleSettings, TeklaDataset
from ferrocore.core.profile_catalog import ProfileGeometry, resolve_profile_geometry
from ferrocore.data.stock_repository import BaseStockRepository

Face = tuple[float, float]  # signed (angle_y, angle_z) in degrees
SQUARE: Face = (0.0, 0.0)

_TOL = 0.05
_EPS = 1e-6
# Relative weights in mm of wasted bar; they only rank otherwise valid choices
_COST_SAW_TURN = 150.0
_COST_NEW_LENGTH = 20.0
_COST_BAD_SPLICE = 1.0e6


@dataclass
class PlacedPart:
    """One finished part on the material row, in centre-line coordinates."""

    row: CuttingListRow
    start: float
    end: float
    left: Face
    right: Face


@dataclass
class Splice:
    pos: float
    face: Face


@dataclass
class MaterialRow:
    """Material lying on the saw: carried remnant (if any) plus the new bars welded to it."""

    first_bar: int
    last_bar: int
    carry_mm: float  # overall length of the remnant taken over, 0 = none
    total: float
    front: Face = SQUARE  # angled only for remnants that cannot be turned end for end
    splices: list[Splice] = field(default_factory=list)
    parts: list[PlacedPart] = field(default_factory=list)
    remnant_mm: float = 0.0  # overall length left after the last cut
    remnant_face: Face = SQUARE
    remnant_used: bool = False
    trim_mm: float = 0.0  # cut off the first piece so the weld does not end up near a part end
    short_splice: bool = False
    repeat: int = 1


@dataclass
class ProfilePlan:
    profile: str
    material: str
    bar_mm: float
    geom: ProfileGeometry
    rows: list[MaterialRow] = field(default_factory=list)
    part_count: int = 0
    parts_mm: float = 0.0
    bar_count: int = 0
    splice_count: int = 0
    saw_turns: int = 0
    scrap_mm: float = 0.0
    final_remnant_mm: float = 0.0


@dataclass
class CutPlan:
    groups: list[ProfilePlan] = field(default_factory=list)
    skipped: list[CuttingListRow] = field(default_factory=list)
    kerf_mm: float = 0.0
    min_splice_mm: float = 0.0


def _norm(face: Face) -> Face:
    return tuple(0.0 if abs(a) <= _TOL else round(a, 2) for a in face)  # type: ignore[return-value]


def _parallel(f: Face, g: Face) -> bool:
    return abs(f[0] - g[0]) <= _TOL and abs(f[1] - g[1]) <= _TOL


def saw_setting(face: Face) -> Face:
    """Saw position for a cut plane; the side it leans to only needs the bar to be turned over."""
    return (round(abs(face[0]), 1), round(abs(face[1]), 1))


def face_label(face: Face, lang: str = "tr") -> str:
    """'45°' or '30° / 45°'; empty for a square cut."""
    out = []
    for a in face:
        if abs(a) > _TOL:
            s = f"{abs(a):.1f}".removesuffix(".0")
            out.append((s if lang == "en" else s.replace(".", ",")) + "°")
    return " / ".join(out)


def _orientations(left: Face, right: Face, geom: ProfileGeometry) -> list[tuple[Face, Face]]:
    """Ways to lay the part in the bar: rotations that map the cross-section onto itself."""

    def neg(f: Face, y: bool, z: bool) -> Face:
        return _norm((-f[0] if y else f[0], -f[1] if z else f[1]))

    fam = geom.family
    out = [(left, right)]
    if fam in ("I", "RHS", "CHS", "ROUND", "Z"):  # half turn about the bar axis
        out.append((neg(left, True, True), neg(right, True, True)))
    if fam in ("I", "RHS", "CHS", "ROUND", "U", "C"):  # end for end about Z
        out.append((neg(right, True, False), neg(left, True, False)))
    if fam in ("I", "RHS", "CHS", "ROUND", "T"):  # end for end about Y
        out.append((neg(right, False, True), neg(left, False, True)))
    if fam == "L" and abs(geom.h - geom.b) < 0.1:  # equal angle, about the bisector of the legs
        out.append((_norm((-right[1], -right[0])), _norm((-left[1], -left[0]))))
    return list(dict.fromkeys(out))


def _reversible(geom: ProfileGeometry) -> bool:
    fam = geom.family
    return fam in ("I", "RHS", "CHS", "ROUND", "U", "C", "T") or (
        fam == "L" and abs(geom.h - geom.b) < 0.1
    )


class _Saw:
    """Wedge and kerf losses for one profile."""

    def __init__(self, geom: ProfileGeometry, kerf: float) -> None:
        self.h, self.b, self.kerf = float(geom.h), float(geom.b), float(kerf)
        self._wedges: dict[tuple[Face, Face], float] = {}
        self._kerfs: dict[Face, float] = {}

    def wedge(self, f: Face, g: Face) -> float:
        """Centre-line distance between two planes that just touch."""
        val = self._wedges.get((f, g))
        if val is None:
            ty, tz = ([math.tan(math.radians(max(-80.0, min(80.0, a)))) for a in x] for x in (f, g))
            val = 0.0 if _parallel(f, g) else (
                self.b * abs(ty[0] - tz[0]) + self.h * abs(ty[1] - tz[1])
            ) / 2.0
            self._wedges[(f, g)] = val
        return val

    def cut(self, f: Face) -> float:
        val = self._kerfs.get(f)
        if val is None:
            t = math.hypot(*(math.tan(math.radians(min(80.0, abs(a)))) for a in f))
            val = self._kerfs[f] = self.kerf * math.hypot(1.0, t)
        return val

    def lead(self, f: Face, g: Face) -> float:
        """Bar used up to turn free end f into the first face g of the next part."""
        return 0.0 if _parallel(f, g) else self.wedge(f, g) + self.cut(g)


@dataclass
class _State:
    pos: float  # start of free material on the current row
    face: Face
    total: float
    setting: Face = SQUARE
    last_key: str = ""


@dataclass
class _Move:
    kind: str  # "FIT" | "SPLICE" | "FRESH"
    row: CuttingListRow
    left: Face
    right: Face
    start: float
    end: float
    total: float
    splices: list[Splice]
    trim: float
    bars: int
    bad: bool
    turns: int
    cost: float
    front: Face = SQUARE


class _Planner:
    def __init__(self, geom: ProfileGeometry, bar: float, kerf: float, min_splice: float) -> None:
        self.geom, self.bar, self.min_splice = geom, bar, min_splice
        self.saw = _Saw(geom, kerf)
        self.reversible = _reversible(geom)

    # ------------------------------------------------------------------ geometry
    def center_length(self, row: CuttingListRow, left: Face, right: Face) -> float:
        return max(1.0, row.length_mm - self.saw.wedge(left, SQUARE) - self.saw.wedge(right, SQUARE))

    def _turns(self, setting: Face, cuts: list[Face]) -> int:
        n = 0
        for face in cuts:
            s = saw_setting(face)
            if s != setting:
                n, setting = n + 1, s
        return n

    def _onto(self, st: _State, row: CuttingListRow, left: Face, right: Face, carry: float) -> _Move:
        """Lay the part on new bars, welded to the remnant when carry > 0."""
        saw, m = self.saw, self.min_splice
        clen = self.center_length(row, left, right)
        angled = carry > 0 and self.reversible and not _parallel(st.face, SQUARE)
        front = SQUARE if (carry <= 0 or angled) else st.face
        joint_face = st.face if angled else SQUARE
        bar_loss = saw.wedge(st.face, SQUARE) + saw.cut(st.face) if angled else 0.0

        start = saw.lead(front, left)
        end = start + clen
        first = carry if carry > 0 else self.bar
        pieces = [first]
        if carry > 0:
            pieces.append(self.bar - bar_loss)
        tail = saw.wedge(right, SQUARE)
        while end + tail > sum(pieces) + _EPS:
            pieces.append(self.bar)

        # Last weld inside this part must keep the minimum distance to the part end
        trim = 0.0
        joints = [sum(pieces[: i + 1]) for i in range(len(pieces) - 1)]
        inside = [j for j in joints if j < end - _EPS]
        if inside and end - inside[-1] < m:
            trim = m - (end - inside[-1])
            if pieces[0] - trim - start < m:
                trim = 0.0
            else:
                pieces[0] -= trim
                if end + tail > sum(pieces) + _EPS:
                    pieces.append(self.bar)
        joints = [sum(pieces[: i + 1]) for i in range(len(pieces) - 1)]
        splices = [Splice(j, joint_face if (i == 0 and carry > 0) else SQUARE) for i, j in enumerate(joints)]
        bad = any(j - start < m - 0.5 or end - j < m - 0.5 for j in joints)

        cuts = ([] if _parallel(front, left) else [left]) + [right]
        turns = self._turns(st.setting, cuts)
        cost = trim + bar_loss + (start if carry > 0 or left != SQUARE else 0.0)
        return _Move(
            "SPLICE" if carry > 0 else "FRESH", row, left, right, start, end, sum(pieces), splices, trim,
            len(pieces) - (1 if carry > 0 else 0), bad, turns, cost + (_COST_BAD_SPLICE if bad else 0.0), front,
        )

    def moves(self, st: _State, row: CuttingListRow, faces: list[tuple[Face, Face]], fresh_row: bool) -> list[_Move]:
        saw, out = self.saw, []
        free = max(0.0, st.total - st.pos)
        for left, right in faces:
            if not fresh_row:
                lead = saw.lead(st.face, left)
                start, clen = st.pos + lead, self.center_length(row, left, right)
                end = start + clen
                if end + saw.wedge(right, SQUARE) <= st.total + _EPS:
                    cuts = ([] if _parallel(st.face, left) else [left]) + [right]
                    left_over = max(0.0, st.total - end - saw.cut(right))
                    lost = left_over if left_over < self.min_splice else 0.0
                    out.append(_Move("FIT", row, left, right, start, end, st.total, [], 0.0, 0, False,
                                     self._turns(st.setting, cuts), lead + lost * 0.5))
                    continue
                if free > _EPS:
                    out.append(self._onto(st, row, left, right, free))
            mv = self._onto(st, row, left, right, 0.0)
            mv.cost += free
            out.append(mv)
        return out

    def _score(self, st: _State, mv: _Move, longest: float) -> float:
        return (
            mv.cost
            + mv.turns * _COST_SAW_TURN
            + (0.0 if mv.row.key == st.last_key else _COST_NEW_LENGTH)
            + (longest - mv.row.length_mm) * 0.003
        )

    def _after(self, mv: _Move) -> _State:
        return _State(mv.end + self.saw.cut(mv.right), mv.right, mv.total, saw_setting(mv.right), mv.row.key)

    # ------------------------------------------------------------------ search
    def run(self, rows: list[CuttingListRow], plan: ProfilePlan) -> None:
        left_qty = {r.key: r.qty for r in rows}
        faces = {
            r.key: _orientations(
                _norm((r.end1_angle_y, r.end1_angle_z)), _norm((r.end2_angle_y, r.end2_angle_z)), self.geom
            )
            for r in rows
        }
        longest = max(r.length_mm for r in rows)
        st = _State(0.0, SQUARE, 0.0)
        current: MaterialRow | None = None

        def ranked(state: _State, skip: str = "") -> list[tuple[float, _Move]]:
            found = []
            for r in rows:
                if left_qty[r.key] - (1 if r.key == skip else 0) <= 0:
                    continue
                for mv in self.moves(state, r, faces[r.key], state.total <= 0):
                    found.append((self._score(state, mv, longest), mv))
            found.sort(key=lambda x: x[0])
            return found

        while any(left_qty.values()):
            options = ranked(st)
            best, best_cost = options[0][1], math.inf
            # Look one part ahead: the choice decides what remnant the next part has to use
            for cost, mv in options[:6]:
                nxt = ranked(self._after(mv), mv.row.key)
                total = cost + (nxt[0][0] if nxt else 0.0)
                if total < best_cost - _EPS:
                    best, best_cost = mv, total

            mv = best
            if mv.kind != "FIT":
                if current is not None:
                    self._close(plan, current, st, mv.kind == "SPLICE")
                carry = current.remnant_mm if (current is not None and mv.kind == "SPLICE") else 0.0
                current = MaterialRow(
                    first_bar=plan.bar_count + 1,
                    last_bar=plan.bar_count + mv.bars,
                    carry_mm=carry,
                    total=mv.total,
                    front=mv.front,
                    splices=mv.splices,
                    trim_mm=mv.trim,
                    short_splice=mv.bad,
                )
                plan.rows.append(current)
                plan.bar_count += mv.bars
                plan.splice_count += len(mv.splices)
                plan.scrap_mm += mv.trim
            assert current is not None
            current.parts.append(PlacedPart(mv.row, mv.start, mv.end, mv.left, mv.right))
            plan.saw_turns += mv.turns
            left_qty[mv.row.key] -= 1
            st = self._after(mv)

        if current is not None:
            self._close(plan, current, st, None)

    def _close(self, plan: ProfilePlan, row: MaterialRow, st: _State, used: bool | None) -> None:
        free = max(0.0, st.total - st.pos)
        row.remnant_face = st.face
        row.remnant_mm = free + self.saw.wedge(st.face, SQUARE) if free > _EPS else 0.0
        row.remnant_used = bool(used)
        if used is None:
            plan.final_remnant_mm = row.remnant_mm
        elif not used:
            plan.scrap_mm += row.remnant_mm


def _same_layout(a: MaterialRow, b: MaterialRow) -> bool:
    if (len(a.parts), len(a.splices), a.remnant_used, a.last_bar - a.first_bar) != (
        len(b.parts), len(b.splices), b.remnant_used, b.last_bar - b.first_bar,
    ):
        return False
    near = all(abs(x - y) < 0.5 for x, y in (
        (a.carry_mm, b.carry_mm), (a.total, b.total), (a.remnant_mm, b.remnant_mm), (a.trim_mm, b.trim_mm),
    ))
    return (
        near
        and all(p.row.key == q.row.key and p.left == q.left and p.right == q.right for p, q in zip(a.parts, b.parts))
        and all(abs(s.pos - u.pos) < 0.5 and s.face == u.face for s, u in zip(a.splices, b.splices))
    )


def _merge_repeats(rows: list[MaterialRow]) -> list[MaterialRow]:
    out: list[MaterialRow] = []
    for row in rows:
        if out and _same_layout(out[-1], row):
            out[-1].repeat += 1
            out[-1].last_bar = row.last_bar
        else:
            out.append(row)
    return out


def bar_length_mm(row: CuttingListRow, rules: RuleSettings, stock: BaseStockRepository | None) -> float:
    """Commercial bar length: the value entered for the profile, else the general rule."""
    if stock is not None:
        for key in (f"PRO|{row.profile}|{row.material}", f"PRO|{row.profile}"):
            custom = stock.get_entry(key).custom_bar_m
            if custom is not None:
                return custom * 1000.0
    return default_commercial_bar_m(row.profile, row.category, rules) * 1000.0


def build_cut_plan(
    dataset: TeklaDataset,
    rules: RuleSettings,
    filters: FilterCriteria | None = None,
    *,
    stock: BaseStockRepository | None = None,
    profile_filter: str = "",
) -> CutPlan:
    """Plan every bar profile as one continuous run of bars welded end to end."""
    kerf = max(0.0, float(rules.saw_kerf_mm))
    min_splice = max(0.0, float(rules.min_splice_mm))
    plan = CutPlan(kerf_mm=kerf, min_splice_mm=min_splice)

    panels = {p.profile.strip() for p in dataset.parts if is_panel_part(p)}
    grouped: dict[tuple[str, str], list[CuttingListRow]] = defaultdict(list)
    for row in calculate_cutting_list(dataset, rules, filters, profile_filter=profile_filter).all_rows:
        bar = bar_length_mm(row, rules, stock)
        # Rods are not welded, purlins and panels come cut to length, weightless parts are not steel
        if (
            row.category != "PROFIL"
            or row.profile in panels
            or bar <= 2 * min_splice
            or row.length_mm <= 0
            or row.total_weight_kg <= 0
        ):
            plan.skipped.append(row)
        else:
            grouped[(row.profile, row.material)].append(row)

    for (profile, material), rows in sorted(grouped.items(), key=lambda kv: (kv[0][0].upper(), kv[0][1])):
        rows.sort(key=lambda r: (-r.length_mm, _natural_pos_key(r.part_pos)))
        geom = resolve_profile_geometry(profile)
        grp = ProfilePlan(
            profile, material, bar_length_mm(rows[0], rules, stock), geom,
            part_count=sum(r.qty for r in rows),
            parts_mm=sum(r.length_mm * r.qty for r in rows),
        )
        _Planner(geom, grp.bar_mm, kerf, min_splice).run(rows, grp)
        placed = Counter(p.row.key for mr in grp.rows for p in mr.parts)
        if placed != Counter({r.key: r.qty for r in rows}):
            raise RuntimeError(f"Cut plan does not match the part list: {profile}")
        grp.rows = _merge_repeats(grp.rows)
        plan.groups.append(grp)
    return plan
