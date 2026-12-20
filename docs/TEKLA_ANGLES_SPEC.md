# Tekla Structures 3D Cut-Angle & Chirality Engineering Specification

> **SAFETY-CRITICAL SPECIFICATION:** Steel fabrication errors on angled cuts cause irreversible material scrap. Any modification to `src/ferrocore/cad/cutting_drawing.py` or `src/ferrocore/exporters/pdf_cutting_sheet.py` **MUST** preserve every rule documented below and pass all regression assertions in `tests/test_suite.py`.

---

## 1. Empirical Verification Method
All axis mappings, sign conventions, and asymmetric cross-section orientations were empirically verified against **22 live angled beams** inside real **Tekla Structures 2025 & 2026** models by transforming `Part.GetSolid(Solid.SolidCreationTypeEnum.NORMAL)` vertices into `Part.GetCoordinateSystem()` local `(X, Y, Z)` coordinates and comparing them against Tekla's `GetReportProperty("END1_ANGLE_Y/Z")` and `GetReportProperty("END2_ANGLE_Y/Z")`.

---

## 2. Axis Mapping (Tekla Local Right-Handed Frame `X × Y = Z`)

- **`+X`**: Beam axis from **End 1 (`X = 0`, left)** to **End 2 (`X = L`, right)**.
- **`+Y`**: Profile height direction (`ÜST BAŞLIK`), **`-Y`**: (`ALT BAŞLIK`). Span = `geom.h` (`HEIGHT`).
- **`+Z`**: Profile width open side (`AĞIZ`), **`-Z`**: Profile width back/web side (`SIRT`). Span = `geom.b` (`WIDTH`).

| Tekla Attribute | Rotation Axis | Affected Cross-Section Span | 2D Drawing View | Chalk Setback Formula (`Δ`) |
| :--- | :--- | :--- | :--- | :--- |
| `END1_ANGLE_Z`, `END2_ANGLE_Z` | Around local **Z** | Local **Y** (`HEIGHT = geom.h`) | **YAN GÖRÜNÜŞ (Gövde)** | `Δ = round(geom.h · tan(|α|))` |
| `END1_ANGLE_Y`, `END2_ANGLE_Y` | Around local **Y** | Local **Z** (`WIDTH = geom.b`) | **ÜST GÖRÜNÜŞ (Başlık)** | `Δ = round(geom.b · tan(|α|))` |

---

## 3. Exact 3D Solid Vertex Sign Law

Verified 22/22 on live Tekla solids:
- **Local Y (`END1_ANGLE_Z`, `END2_ANGLE_Z`):**
  - `E1Z > 0` → `-Y` (`Ymin`) is shortened by `d1`; `+Y` (`Ymax`) is full length.
  - `E1Z < 0` → `+Y` (`Ymax`) is shortened by `d1`; `-Y` (`Ymin`) is full length.
  - `E2Z > 0` → `+Y` (`Ymax`) is shortened by `d2`; `-Y` (`Ymin`) is full length.
  - `E2Z < 0` → `-Y` (`Ymin`) is shortened by `d2`; `+Y` (`Ymax`) is full length.
- **Local Z (`END1_ANGLE_Y`, `END2_ANGLE_Y`):**
  - `E1Y > 0` → `-Z` (`Zmin`, `SIRT`) is shortened by `d1`; `+Z` (`Zmax`, `AĞIZ`) is full length.
  - `E1Y < 0` → `+Z` (`Zmax`, `AĞIZ`) is shortened by `d1`; `-Z` (`Zmin`, `SIRT`) is full length.
  - `E2Y > 0` → `+Z` (`Zmax`, `AĞIZ`) is shortened by `d2`; `-Z` (`Zmin`, `SIRT`) is full length.
  - `E2Y < 0` → `-Z` (`Zmin`, `SIRT`) is shortened by `d2`; `+Z` (`Zmax`, `AĞIZ`) is full length.

---

## 4. Right-Handed 2D Orthographic Projection & Chirality Proof

### A. `YAN GÖRÜNÜŞ` (`top_view=False`, observer at `+Z` looking toward `-Z`)
- Screen axes: `+X` = RIGHT, **`+Y (ÜST)` = UP**, **`-Y (ALT)` = DOWN**.
- Right-hand check: `(+X) × (+Y) = +Z` (out of page toward observer ✔).
- `compute_bevel_dims(..., top_view=False)`:
  ```python
  top_l = d1 if ang1 < -0.05 else 0   # +Y shorter
  bot_l = d1 if ang1 >  0.05 else 0   # -Y shorter
  top_r = d2 if ang2 >  0.05 else 0   # +Y shorter
  bot_r = d2 if ang2 < -0.05 else 0   # -Y shorter
  ```
- Synchronized **`KESİT A-A`** (observer looking RIGHT `→` along `+X`): `+Y` UP, `-Y` DOWN, `-Z (SIRT)` LEFT, `+Z (AĞIZ)` RIGHT.

### B. TRUE `ÜST GÖRÜNÜŞ` (`top_view=True`, observer at `+Y` looking DOWN toward `-Y`)
- Screen axes: `+X` = RIGHT, **`-Z (SIRT)` = UP**, **`+Z (AĞIZ)` = DOWN**.
- Right-hand check: `(+X) × (-Z) = +Y` (out of page toward observer ✔).
- **Why this is critical for chiral `L` angles:** Putting `+Z` at the top with `+X` pointing right is actually a **bottom view** (`-Y` toward observer), which mirrors an asymmetric `L`-profile into its opposite chiral twin! Keeping `-Z (SIRT)` UP and `+Z (AĞIZ)` DOWN preserves 100% 3D rigid-body chirality for `L`, `U`, `C`, and `Z` sections.
- `compute_bevel_dims(..., top_view=True)`:
  ```python
  top_l = d1 if ang1 >  0.05 else 0   # -Z (SIRT, TOP) shorter
  bot_l = d1 if ang1 < -0.05 else 0   # +Z (AĞIZ, BOT) shorter
  top_r = d2 if ang2 < -0.05 else 0   # -Z (SIRT, TOP) shorter
  bot_r = d2 if ang2 >  0.05 else 0   # +Z (AĞIZ, BOT) shorter
  ```
- Synchronized **`KESİT A-A` / `KESİT B-B`** (observer looking RIGHT `→` along `+X`): exact **`+90°` clockwise rotation** of the `(Z, Y)` cross-section so `-Z (SIRT)` is TOP, `+Z (AĞIZ)` is BOTTOM, `-Y (ALT)` is LEFT, `+Y (ÜST)` is RIGHT (`L` → `┌`, `UPN` → `⊓`, `I` → `H`).

---

## 5. Verified Reference Regression Cases (`tests/test_suite.py`)

| Profile & Pos | Tekla Angles | View | `Δ` (mm) | Top Edge (mm) | Bottom Edge (mm) | Shape |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `P60*120*3 P\88` (`L=5996, H=60`) | `E1Z=+45°, E2Z=-45°` | `YAN` | `60 / 60` | `5996 (TAM BOY)` | `5876` | Trapezoid `\_____/` |
| `IPE240 P\56` (`L=2767, H=240`) | `E1Z=+6.34°, E2Z=+6.34°` | `YAN` | `27 / 27` | `2740` | `2740` | Parallelogram `\_____\` |
| `UPN160 P\78` (`L=2582, B=65`) | `E1Y=-10.43°` | `ÜST` | `12` | `2582 (TAM BOY, SIRT)` | `2570 (AĞIZ)` | Left-bottom cut `\` |
| `UPN160 P\98` (`L=2582, B=65`) | `E2Y=+10.43°` | `ÜST` | `12` | `2582 (TAM BOY, SIRT)` | `2570 (AĞIZ)` | Right-bottom cut `/` |
| `L100*100*10 P\48` (`L=12122, B=100`) | `E1Y=-10.43°` | `ÜST` | `18` | `12122 (TAM BOY, SIRT)` | `12104 (AĞIZ)` | Chiral twin (left `\`) |
| `L100*100*10 P\27` (`L=12122, B=100`) | `E2Y=+10.43°` | `ÜST` | `18` | `12122 (TAM BOY, SIRT)` | `12104 (AĞIZ)` | Chiral twin (right `/`) |
