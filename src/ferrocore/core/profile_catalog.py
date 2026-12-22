"""EN / ISO standard steel profile geometry catalog and parametric parser."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ProfileGeometry:
    """2D cross-section geometry in millimeters for CAD cutting-sheet drawings."""

    raw_name: str
    family: str  # "I", "U", "RHS", "CHS", "L", "C", "Z", "ROUND", "T", "FLAT", "GENERIC"
    h: float
    b: float
    tw: float
    tf: float
    r: float = 0.0
    lip: float = 0.0
    dim_label: str = ""


# Standard EN 10365 / DIN 1025 / DIN 1026 tables: size -> (h, b, tw, tf, r) in mm
_IPE_TABLE: dict[int, tuple[float, float, float, float, float]] = {
    80: (80, 46, 3.8, 5.2, 5),
    100: (100, 55, 4.1, 5.7, 7),
    120: (120, 64, 4.4, 6.3, 7),
    140: (140, 73, 4.7, 6.9, 7),
    160: (160, 82, 5.0, 7.4, 9),
    180: (180, 91, 5.3, 8.0, 9),
    200: (200, 100, 5.6, 8.5, 12),
    220: (220, 110, 5.9, 9.2, 12),
    240: (240, 120, 6.2, 9.8, 15),
    270: (270, 135, 6.6, 10.2, 15),
    300: (300, 150, 7.1, 10.7, 15),
    330: (330, 160, 7.5, 11.5, 18),
    360: (360, 170, 8.0, 12.7, 18),
    400: (400, 180, 8.6, 13.5, 21),
    450: (450, 190, 9.4, 14.6, 21),
    500: (500, 200, 10.2, 16.0, 21),
    550: (550, 210, 11.1, 17.2, 24),
    600: (600, 220, 12.0, 19.0, 24),
}

_HEA_TABLE: dict[int, tuple[float, float, float, float, float]] = {
    100: (96, 100, 5.0, 8.0, 12),
    120: (114, 120, 5.0, 8.0, 12),
    140: (133, 140, 5.5, 8.5, 12),
    160: (152, 160, 6.0, 9.0, 15),
    180: (171, 180, 6.0, 9.5, 15),
    200: (190, 200, 6.5, 10.0, 18),
    220: (210, 220, 7.0, 11.0, 18),
    240: (230, 240, 7.5, 12.0, 21),
    260: (250, 260, 7.5, 12.5, 24),
    280: (270, 280, 8.0, 13.0, 24),
    300: (290, 300, 8.5, 14.0, 27),
    320: (310, 300, 9.0, 15.5, 27),
    340: (330, 300, 9.5, 16.5, 27),
    360: (350, 300, 10.0, 17.5, 27),
    400: (390, 300, 11.0, 19.0, 27),
    450: (440, 300, 11.5, 21.0, 27),
    500: (490, 300, 12.0, 23.0, 27),
    550: (540, 300, 12.5, 24.0, 27),
    600: (590, 300, 13.0, 25.0, 27),
    650: (640, 300, 13.5, 26.0, 27),
    700: (690, 300, 14.5, 27.0, 27),
    800: (790, 300, 15.0, 28.0, 30),
    900: (890, 300, 16.0, 30.0, 30),
    1000: (990, 300, 16.5, 31.0, 30),
}

_HEB_TABLE: dict[int, tuple[float, float, float, float, float]] = {
    100: (100, 100, 6.0, 10.0, 12),
    120: (120, 120, 6.5, 11.0, 12),
    140: (140, 140, 7.0, 12.0, 12),
    160: (160, 160, 8.0, 13.0, 15),
    180: (180, 180, 8.5, 14.0, 15),
    200: (200, 200, 9.0, 15.0, 18),
    220: (220, 220, 9.5, 16.0, 18),
    240: (240, 240, 10.0, 17.0, 21),
    260: (260, 260, 10.0, 17.5, 24),
    280: (280, 280, 10.5, 18.0, 24),
    300: (300, 300, 11.0, 19.0, 27),
    320: (320, 300, 11.5, 20.5, 27),
    340: (340, 300, 12.0, 21.5, 27),
    360: (360, 300, 12.5, 22.5, 27),
    400: (400, 300, 13.5, 24.0, 27),
    450: (450, 300, 14.0, 26.0, 27),
    500: (500, 300, 14.5, 28.0, 27),
    550: (550, 300, 15.0, 29.0, 27),
    600: (600, 300, 15.5, 30.0, 27),
    650: (650, 300, 16.0, 31.0, 27),
    700: (700, 300, 17.0, 32.0, 27),
    800: (800, 300, 17.5, 33.0, 30),
    900: (900, 300, 18.5, 35.0, 30),
    1000: (1000, 300, 19.0, 36.0, 30),
}

_HEM_TABLE: dict[int, tuple[float, float, float, float, float]] = {
    100: (120, 106, 12.0, 20.0, 12),
    120: (140, 126, 12.5, 21.0, 12),
    140: (160, 146, 13.0, 22.0, 12),
    160: (180, 166, 14.0, 23.0, 15),
    180: (200, 186, 14.5, 24.0, 15),
    200: (220, 206, 15.0, 25.0, 18),
    220: (240, 226, 15.5, 26.0, 18),
    240: (270, 248, 18.0, 32.0, 21),
    260: (290, 268, 18.0, 32.5, 24),
    280: (310, 288, 18.5, 33.0, 24),
    300: (340, 310, 21.0, 39.0, 27),
    320: (359, 309, 21.0, 40.0, 27),
    340: (377, 309, 21.0, 40.0, 27),
    360: (395, 308, 21.0, 40.0, 27),
    400: (432, 307, 21.0, 40.0, 27),
    450: (478, 307, 21.0, 40.0, 27),
    500: (524, 306, 21.0, 40.0, 27),
    550: (572, 306, 21.0, 40.0, 27),
    600: (620, 305, 21.0, 40.0, 27),
    650: (668, 305, 21.0, 40.0, 27),
    700: (716, 304, 21.0, 40.0, 27),
    800: (814, 303, 21.0, 40.0, 30),
    900: (910, 302, 21.0, 40.0, 30),
    1000: (1008, 302, 21.0, 40.0, 30),
}

_INP_TABLE: dict[int, tuple[float, float, float, float, float]] = {
    80: (80, 42, 3.9, 5.9, 3.9),
    100: (100, 50, 4.5, 6.8, 4.5),
    120: (120, 58, 5.1, 7.7, 5.1),
    140: (140, 66, 5.7, 8.6, 5.7),
    160: (160, 74, 6.3, 9.5, 6.3),
    180: (180, 82, 6.9, 10.4, 6.9),
    200: (200, 90, 7.5, 11.3, 7.5),
    220: (220, 98, 8.1, 12.2, 8.1),
    240: (240, 106, 8.7, 13.1, 8.7),
    260: (260, 113, 9.4, 14.1, 9.4),
    280: (280, 119, 10.1, 15.2, 10.1),
    300: (300, 125, 10.8, 16.2, 10.8),
    320: (320, 131, 11.5, 17.3, 11.5),
    340: (340, 137, 12.2, 18.3, 12.2),
    360: (360, 143, 13.0, 19.5, 13.0),
    380: (380, 149, 13.7, 20.5, 13.7),
    400: (400, 155, 14.4, 21.6, 14.4),
    450: (450, 170, 16.2, 24.3, 16.2),
    500: (500, 185, 18.0, 27.0, 18.0),
    550: (550, 200, 19.0, 30.0, 19.0),
    600: (600, 215, 21.6, 32.4, 21.6),
}

_UPN_TABLE: dict[int, tuple[float, float, float, float, float]] = {
    50: (50, 38, 5.0, 7.0, 7.0),
    65: (65, 42, 5.5, 7.5, 7.5),
    80: (80, 45, 6.0, 8.0, 8.0),
    100: (100, 50, 6.0, 8.5, 8.5),
    120: (120, 55, 7.0, 9.0, 9.0),
    140: (140, 60, 7.0, 10.0, 10.0),
    160: (160, 65, 7.5, 10.5, 10.5),
    180: (180, 70, 8.0, 11.0, 11.0),
    200: (200, 75, 8.5, 11.5, 11.5),
    220: (220, 80, 9.0, 12.5, 12.5),
    240: (240, 85, 9.5, 13.0, 13.0),
    260: (260, 90, 10.0, 14.0, 14.0),
    280: (280, 95, 10.0, 15.0, 15.0),
    300: (300, 100, 10.0, 16.0, 16.0),
    320: (320, 100, 14.0, 17.5, 17.5),
    350: (350, 100, 14.0, 16.0, 16.0),
    380: (380, 102, 13.5, 16.0, 16.0),
    400: (400, 110, 14.0, 18.0, 18.0),
}

_UPE_TABLE: dict[int, tuple[float, float, float, float, float]] = {
    80: (80, 50, 4.0, 7.0, 10),
    100: (100, 55, 4.5, 7.5, 10),
    120: (120, 60, 5.0, 8.0, 12),
    140: (140, 65, 5.0, 9.0, 12),
    160: (160, 70, 5.5, 9.5, 12),
    180: (180, 75, 5.5, 10.5, 12),
    200: (200, 80, 6.0, 11.0, 13),
    220: (220, 85, 6.5, 12.0, 13),
    240: (240, 90, 7.0, 12.5, 15),
    270: (270, 95, 7.5, 13.5, 15),
    300: (300, 100, 9.5, 15.0, 15),
    330: (330, 105, 11.0, 16.0, 18),
    360: (360, 110, 12.0, 17.0, 18),
    400: (400, 115, 13.5, 18.0, 18),
}

_RE_NUMS = re.compile(r"\d+(?:[.,]\d+)?")


def _nums(text: str) -> list[float]:
    return [float(m.replace(",", ".")) for m in _RE_NUMS.findall(text)]


def _g(val: float) -> str:
    if abs(val - round(val)) < 1e-6:
        return str(int(round(val)))
    return f"{val:g}".replace(".", ",")


def resolve_profile_geometry(
    profile: str,
    fallback_h: float = 0.0,
    fallback_b: float = 0.0,
) -> ProfileGeometry:
    """Resolve EN/ISO standard table or parametric profile name into exact 2D mm geometry."""
    raw = (profile or "").strip()
    up = raw.upper().replace(" ", "")

    # 1. Standard EN / DIN / BS / AISC I, H & U Beams
    for prefix, table, family in (
        ("IPEAA", _IPE_TABLE, "I"),
        ("IPEA", _IPE_TABLE, "I"),
        ("IPEO", _IPE_TABLE, "I"),
        ("IPE", _IPE_TABLE, "I"),
        ("HEAA", _HEA_TABLE, "I"),
        ("HEA", _HEA_TABLE, "I"),
        ("HEB", _HEB_TABLE, "I"),
        ("HEM", _HEM_TABLE, "I"),
        ("IPBL", _HEA_TABLE, "I"),
        ("IPBV", _HEM_TABLE, "I"),
        ("IPB", _HEB_TABLE, "I"),
        ("INP", _INP_TABLE, "I"),
        ("IPN", _INP_TABLE, "I"),
        ("NPI", _INP_TABLE, "I"),
        ("UPE", _UPE_TABLE, "U"),
        ("UPN", _UPN_TABLE, "U"),
        ("UNP", _UPN_TABLE, "U"),
        ("NPU", _UPN_TABLE, "U"),
    ):
        if up.startswith(prefix):
            ns = _nums(up[len(prefix) :])
            if ns:
                sz = int(round(ns[0]))
                if sz in table:
                    h, b, tw, tf, r = table[sz]
                    return ProfileGeometry(raw, family, h, b, tw, tf, r, 0.0, f"{_g(h)}×{_g(b)}")
                # Interpolate/scale gracefully if non-table nominal size
                h = float(sz)
                b = max(40.0, h * (0.5 if prefix.startswith(("IPE", "INP", "IPN", "NPI", "U")) else 0.9))
                tw = max(4.0, h * 0.03)
                tf = max(6.0, h * 0.05)
                return ProfileGeometry(raw, family, h, b, tw, tf, 8.0, 0.0, f"{_g(h)}×{_g(b)}")

    # 1b. German short U-channels (U100, U160, U200) -> DIN 1026 UPN table
    if re.match(r"^U\d", up):
        ns = _nums(up[1:])
        if ns:
            sz = int(round(ns[0]))
            if sz in _UPN_TABLE:
                h, b, tw, tf, r = _UPN_TABLE[sz]
                return ProfileGeometry(raw, "U", h, b, tw, tf, r, 0.0, f"{_g(h)}×{_g(b)}")
            h = float(sz)
            b = max(40.0, h * 0.42)
            return ProfileGeometry(raw, "U", h, b, max(5.0, h * 0.045), max(7.0, h * 0.065), 8.0, 0.0, f"{_g(h)}×{_g(b)}")

    # 1c. UK BS (UB, UC, PFC) & US AISC (W, WT, MC) beams and channels
    for prefix, family in (("UB", "I"), ("UC", "I"), ("PFC", "U"), ("MC", "U")):
        if up.startswith(prefix):
            ns = _nums(up[len(prefix) :])
            if len(ns) >= 2:
                h, b = ns[0], ns[1]
                # Convert imperial inches to mm if AISC MC (e.g. MC10X22)
                if prefix == "MC" and h < 45.0:
                    h *= 25.4
                    b = max(50.0, h * 0.35)
                tw = max(4.5, h * 0.032)
                tf = max(7.0, h * 0.052)
                return ProfileGeometry(raw, family, h, b, tw, tf, 10.0, 0.0, f"{_g(h)}×{_g(b)}")

    if re.match(r"^WT\d", up) or re.match(r"^W\d", up):
        is_tee = up.startswith("WT")
        ns = _nums(up[2:] if is_tee else up[1:])
        if ns:
            h = ns[0]
            # US imperial W12X26 (h < 50 inches) vs metric W310X38.7 (mm)
            if h < 50.0:
                h = round(h * 25.4, 1)
            b = round(h * (0.65 if not is_tee else 1.0), 1)
            tw = max(5.0, h * 0.032)
            tf = max(8.0, h * 0.052)
            return ProfileGeometry(raw, "T" if is_tee else "I", h, b, tw, tf, 10.0, 0.0, f"{_g(h)}×{_g(b)}")

    # 2. Hollow Rectangular / Square Sections (EN/TR: RHS, SHS, []120*60*2, P120*60*2; DE: QRO, RRW, RHP; US: HSS)
    rhs_rest: str | None = None
    for prefix in ("CFRHS", "HFRHS", "CFSHS", "HFSHS", "RHS", "SHS", "HSS", "QRO", "RRW", "RHP", "KUTU", "BOX", "[]"):
        if up.startswith(prefix):
            rhs_rest = up[len(prefix) :]
            break
    if rhs_rest is None and re.match(r"^P\d", up):
        # Turkish Tekla hollow box shorthand like P120*60*2 or P80*4 (never matches PL*, PLT*, PD*, PIPE*, PNL*)
        rhs_rest = up[1:]

    if rhs_rest is not None:
        ns = _nums(rhs_rest)
        if len(ns) >= 3:
            h, b, t = ns[0], ns[1], ns[2]
        elif len(ns) == 2:
            h, b, t = ns[0], ns[0], ns[1]
        elif len(ns) == 1:
            h, b, t = ns[0], ns[0], max(3.0, ns[0] * 0.05)
        else:
            h, b, t = 100.0, 100.0, 5.0
        return ProfileGeometry(raw, "RHS", h, b, t, t, t * 1.5, 0.0, f"{_g(h)}×{_g(b)}×{_g(t)}")

    # 3. Circular Hollow Sections / Pipes (EN/TR: CHS, BORU, D114.3*4; DE: RO, ROR, RRO; US/UK: PIPE)
    for prefix in ("CFCHS", "HFCHS", "CHS", "PIPE", "BORU", "ROR", "RRO", "RO", "PD", "O"):
        if up.startswith(prefix) and not up.startswith("ROD"):
            ns = _nums(up[len(prefix) :])
            if len(ns) >= 2:
                d, t = ns[0], ns[1]
                return ProfileGeometry(raw, "CHS", d, d, t, t, 0.0, 0.0, f"Ø{_g(d)}×{_g(t)}")
            if len(ns) == 1:
                d = ns[0]
                t = max(2.5, d * 0.04)
                return ProfileGeometry(raw, "CHS", d, d, t, t, 0.0, 0.0, f"Ø{_g(d)}×{_g(t)}")

    if up.startswith("D") and ("*" in up or "X" in up):
        ns = _nums(up[1:])
        if len(ns) >= 2:
            d, t = ns[0], ns[1]
            return ProfileGeometry(raw, "CHS", d, d, t, t, 0.0, 0.0, f"Ø{_g(d)}×{_g(t)}")

    # 4. Solid Round Rods / Gijon / Rundstahl (D20, ROD20, RD20, RUND20, TIJ20, GIJON20)
    for prefix in ("GIJON", "GİJON", "ROUND", "RUND", "ROD", "RD", "TIJ", "TİJ", "D"):
        if up.startswith(prefix) and "*" not in up and "X" not in up:
            ns = _nums(up[len(prefix) :])
            if ns:
                d = ns[0]
                return ProfileGeometry(raw, "ROUND", d, d, d, d, 0.0, 0.0, f"Ø{_g(d)}")

    # 5. Cold-formed C / Z Purlins (CC150*2.0, C150*60*20*2, Z200*70*2.5)
    for prefix, fam in (("Z_ASIK", "Z"), ("C_ASIK", "C"), ("CC", "C"), ("CZ", "Z"), ("Z", "Z"), ("C", "C")):
        if up.startswith(prefix):
            ns = _nums(up[len(prefix) :])
            if ns:
                h = ns[0]
                if len(ns) >= 4:
                    b, lip, t = ns[1], ns[2], ns[3]
                elif len(ns) == 3:
                    b, t, lip = ns[1], ns[2], max(15.0, ns[1] * 0.25)
                elif len(ns) == 2:
                    b, t, lip = max(50.0, h * 0.4), ns[1], max(15.0, h * 0.12)
                else:
                    b, t, lip = max(50.0, h * 0.4), 2.0, max(15.0, h * 0.12)
                return ProfileGeometry(raw, fam, h, b, t, t, t * 2.0, lip, f"{_g(h)}×{_g(b)}×{_g(t)}")

    # 6. Angles (EN/DE/US: L50*50*5, L100*65*8; UK: RSA, EA, UA)
    for ang_pref in ("RSA", "EA", "UA", "L"):
        if up.startswith(ang_pref) and not up.startswith(("LAMA", "LEVHA")):
            ns = _nums(up[len(ang_pref) :])
            if len(ns) >= 3:
                h, b, t = ns[0], ns[1], ns[2]
                return ProfileGeometry(raw, "L", h, b, t, t, t, 0.0, f"L{_g(h)}×{_g(b)}×{_g(t)}")
            if len(ns) == 2:
                h, b, t = ns[0], ns[0], ns[1]
                return ProfileGeometry(raw, "L", h, b, t, t, t, 0.0, f"L{_g(h)}×{_g(t)}")

    # 7. Welded I (HI / WI) or T sections
    if up.startswith(("HI", "WI")):
        ns = _nums(up[2:])
        if len(ns) >= 4:
            h, tw, tf, b = ns[0], ns[1], ns[2], ns[3]
            return ProfileGeometry(raw, "I", h, b, tw, tf, 0.0, 0.0, f"{_g(h)}×{_g(b)}")

    if up.startswith("T") and not up.startswith(("TIJ", "TİJ")):
        ns = _nums(up[1:])
        if len(ns) >= 2:
            h = ns[0]
            b = ns[1] if len(ns) >= 2 else h
            t = ns[2] if len(ns) >= 3 else max(6.0, h * 0.08)
            return ProfileGeometry(raw, "T", h, b, t, t, t, 0.0, f"T{_g(h)}×{_g(b)}")

    # 8. Flat Bars & Plates (FL, FLAT, LAMA, PL, BL, BLECH, BLL, PLT, PLATE, SAC, LEVHA)
    for prefix in ("BLECH", "PLATE", "LEVHA", "LAMA", "FLAT", "BLL", "PLT", "SAC", "PL", "BL", "FL"):
        if up.startswith(prefix):
            ns = _nums(up[len(prefix) :])
            if len(ns) >= 2:
                t, w = ns[0], ns[1]
                return ProfileGeometry(raw, "FLAT", w, t, t, t, 0.0, 0.0, f"{_g(t)}×{_g(w)}")
            if len(ns) == 1:
                t = ns[0]
                w = fallback_b if fallback_b > 0 else max(100.0, t * 10.0)
                return ProfileGeometry(raw, "FLAT", w, t, t, t, 0.0, 0.0, f"{_g(t)}×{_g(w)}")

    # 9. Generic fallback using Tekla height/width
    h = fallback_h if fallback_h > 0 else 120.0
    b = fallback_b if fallback_b > 0 else max(60.0, h * 0.6)
    return ProfileGeometry(raw, "GENERIC", h, b, max(5.0, h * 0.06), max(6.0, h * 0.08), 0.0, 0.0, f"{_g(h)}×{_g(b)}")
