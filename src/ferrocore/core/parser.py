"""Parser and writer for .tmetraj Tekla exchange files + realistic sample dataset."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from ferrocore.core.models import ProjectMetadata, RawFastenerRecord, RawPartRecord, TeklaDataset


def _to_float(value: str, default: float = 0.0) -> float:
    text = value.strip()
    if not text:
        return default
    # Handle European decimal commas without breaking dot decimals
    if "," in text and "." not in text:
        text = text.replace(",", ".")
    elif "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    try:
        return float(text)
    except ValueError:
        return default


def _to_int(value: str, default: int = 0) -> int:
    text = value.strip()
    if not text:
        return default
    try:
        return int(round(_to_float(text, float(default))))
    except ValueError:
        return default


def _read_text_with_fallback(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "cp1254", "latin1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def parse_tmetraj(path: str | Path) -> TeklaDataset:
    """Parse a .tmetraj file emitted by TeklaBridge.exe or Tekla .tmetraj.rpt."""
    file_path = Path(path)
    content = _read_text_with_fallback(file_path)

    metadata = ProjectMetadata(source_file=str(file_path))
    parts: list[RawPartRecord] = []
    fasteners: list[RawFastenerRecord] = []

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line or "|" not in line:
            continue
        fields = [col.strip() for col in line.split("|")]
        tag = fields[0].upper()

        if tag == "H":
            # H|ProjectOrTitle2|ProjectNumber|Title1|Date|[ModelPath|TeklaVersion|Scope|ReportMode|Title2]|END
            payload = fields[1:-1] if fields[-1].upper() == "END" else fields[1:]
            if len(payload) >= 1 and payload[0]:
                metadata.project_name = payload[0]
            if len(payload) >= 2 and payload[1]:
                metadata.project_number = payload[1]
            if len(payload) >= 3 and payload[2]:
                metadata.title1 = payload[2]
            if len(payload) >= 4 and payload[3]:
                metadata.report_date = payload[3]
            if len(payload) >= 5 and payload[4]:
                metadata.model_path = payload[4]
            if len(payload) >= 6 and payload[5]:
                metadata.tekla_version = payload[5]
            if len(payload) >= 7 and payload[6]:
                metadata.scope = payload[6]
            if len(payload) >= 8 and payload[7]:
                mode_up = payload[7].strip().upper()
                if mode_up in ("KESIM", "TEKLIF"):
                    metadata.report_mode = mode_up
            if len(payload) >= 9 and payload[8]:
                metadata.title2 = payload[8]
                if not metadata.project_name or metadata.project_name == "Tekla Projesi":
                    metadata.project_name = payload[8]

        elif tag == "P":
            # P|PROFILE|PROFILE_TYPE|MATERIAL|NAME|CLASS|PHASE|PART_POS|ASSEMBLY_POS|LENGTH|WIDTH|WEIGHT_NET|WEIGHT_GROSS|WEIGHT_M|AREA|[QTY]|[E1Y|E1Z|E2Y|E2Z]|END
            payload = fields[1:-1] if fields[-1].upper() == "END" else fields[1:]
            if len(payload) < 14:
                continue
            profile = payload[0]
            if not profile:
                continue
            qty = _to_int(payload[14], 1) if len(payload) >= 15 else 1
            if qty <= 0:
                qty = 1
            e1y = _to_float(payload[15]) if len(payload) >= 16 else 0.0
            e1z = _to_float(payload[16]) if len(payload) >= 17 else 0.0
            e2y = _to_float(payload[17]) if len(payload) >= 18 else 0.0
            e2z = _to_float(payload[18]) if len(payload) >= 19 else 0.0
            parts.append(
                RawPartRecord(
                    profile=profile,
                    profile_type=payload[1],
                    material=payload[2],
                    name=payload[3],
                    part_class=payload[4],
                    phase=payload[5],
                    part_pos=payload[6],
                    assembly_pos=payload[7],
                    length_mm=_to_float(payload[8]),
                    width_mm=_to_float(payload[9]),
                    weight_net_kg=_to_float(payload[10]),
                    weight_gross_kg=_to_float(payload[11]),
                    weight_m=_to_float(payload[12]),
                    area_mm2=_to_float(payload[13]),
                    qty=qty,
                    end1_angle_y=e1y,
                    end1_angle_z=e1z,
                    end2_angle_y=e2y,
                    end2_angle_z=e2z,
                )
            )

        elif tag == "B":
            # B|DIAMETER|LENGTH|STANDARD|SITE_WORKSHOP|NUMBER|WEIGHT|END
            payload = fields[1:-1] if fields[-1].upper() == "END" else fields[1:]
            if len(payload) < 5:
                continue
            qty = _to_int(payload[4], 0)
            if qty <= 0:
                continue
            fasteners.append(
                RawFastenerRecord(
                    record_type="BOLT",
                    diameter_mm=_to_float(payload[0]),
                    length_mm=_to_float(payload[1]),
                    standard=payload[2],
                    site_workshop=payload[3],
                    qty=qty,
                    weight_kg=_to_float(payload[5]) if len(payload) >= 6 else 0.0,
                )
            )

        elif tag in ("N", "W"):
            # N|DIAMETER|STANDARD|NUMBER|WEIGHT|END
            payload = fields[1:-1] if fields[-1].upper() == "END" else fields[1:]
            if len(payload) < 3:
                continue
            qty = _to_int(payload[2], 0)
            if qty <= 0:
                continue
            fasteners.append(
                RawFastenerRecord(
                    record_type="NUT" if tag == "N" else "WASHER",
                    diameter_mm=_to_float(payload[0]),
                    length_mm=0.0,
                    standard=payload[1],
                    site_workshop="",
                    qty=qty,
                    weight_kg=_to_float(payload[3]) if len(payload) >= 4 else 0.0,
                )
            )

    if not metadata.project_name and metadata.title1:
        metadata.project_name = metadata.title1
    if not metadata.report_date:
        metadata.report_date = datetime.now().strftime("%d.%m.%Y")

    return TeklaDataset(metadata=metadata, parts=parts, fasteners=fasteners)


def write_tmetraj(dataset: TeklaDataset, path: str | Path) -> Path:
    """Write a TeklaDataset in canonical .tmetraj format."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    m = dataset.metadata

    def clean(val: str) -> str:
        return (val or "").replace("|", "/").replace("\r", " ").replace("\n", " ").strip()

    lines = [
        "|".join(
            [
                "H",
                clean(m.project_name),
                clean(m.project_number),
                clean(m.title1),
                clean(m.report_date),
                clean(m.model_path),
                clean(m.tekla_version),
                clean(m.scope),
                clean(m.report_mode or "TEKLIF"),
                clean(m.title2),
                "END",
            ]
        )
    ]

    for p in dataset.parts:
        lines.append(
            "|".join(
                [
                    "P",
                    clean(p.profile),
                    clean(p.profile_type),
                    clean(p.material),
                    clean(p.name),
                    clean(p.part_class),
                    clean(p.phase),
                    clean(p.part_pos),
                    clean(p.assembly_pos),
                    f"{p.length_mm:.3f}",
                    f"{p.width_mm:.3f}",
                    f"{p.weight_net_kg:.4f}",
                    f"{p.weight_gross_kg:.4f}",
                    f"{p.weight_m:.4f}",
                    f"{p.area_mm2:.2f}",
                    str(p.qty),
                    f"{p.end1_angle_y:.2f}",
                    f"{p.end1_angle_z:.2f}",
                    f"{p.end2_angle_y:.2f}",
                    f"{p.end2_angle_z:.2f}",
                    "END",
                ]
            )
        )

    for f in dataset.fasteners:
        if f.record_type == "BOLT":
            lines.append(
                "|".join(
                    [
                        "B",
                        f"{f.diameter_mm:.2f}",
                        f"{f.length_mm:.2f}",
                        clean(f.standard),
                        clean(f.site_workshop),
                        str(f.qty),
                        f"{f.weight_kg:.4f}",
                        "END",
                    ]
                )
            )
        else:
            tag = "N" if f.record_type == "NUT" else "W"
            lines.append(
                "|".join(
                    [
                        tag,
                        f"{f.diameter_mm:.2f}",
                        clean(f.standard),
                        str(f.qty),
                        f"{f.weight_kg:.4f}",
                        "END",
                    ]
                )
            )

    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out_path


def create_sample_dataset() -> TeklaDataset:
    """Create a realistic sample project containing profiles, plates, purlins, gijon, and Nut_m."""
    meta = ProjectMetadata(
        project_name="Örnek Endüstriyel Çelik Hangar",
        project_number="PRJ-2026-01",
        title1="Ana Taşıyıcı Kolon & Makaslar",
        title2="Örnek Endüstriyel Çelik Hangar",
        model_path=r"C:\TeklaStructuresModels\Ornek_Hangar",
        tekla_version="2026.0 (Örnek)",
        scope="ÖRNEK VERİ",
        report_mode="TEKLIF",
        report_date=datetime.now().strftime("%d.%m.%Y"),
    )

    parts = [
        # HEA300 columns (12m commercial) - net < gross due to copes/holes
        RawPartRecord("HEA300", "I", "S275JR", "KOLON", "1", "1", "P1", "K1", 1, 7500.0, 300.0, 650.0, 662.25, 88.3, 13_200_000.0),
        RawPartRecord("HEA300", "I", "S275JR", "KOLON", "1", "1", "P1", "K1", 1, 7500.0, 300.0, 650.0, 662.25, 88.3, 13_200_000.0),
        RawPartRecord("HEA300", "I", "S275JR", "KOLON", "1", "1", "P2", "K2", 1, 7500.0, 300.0, 651.0, 662.25, 88.3, 13_200_000.0),
        RawPartRecord("HEA300", "I", "S275JR", "KOLON", "1", "1", "P2", "K2", 1, 7500.0, 300.0, 651.0, 662.25, 88.3, 13_200_000.0),
        # IPE240 rafters (12m commercial) - angled 15 deg ends (YAN GÖRÜNÜŞ / local Z rotation -> trapezoid)
        RawPartRecord("IPE240", "I", "S235JR", "MAKAS_KİRİŞ", "2", "1", "P3", "MK1", 4, 8200.0, 120.0, 995.0, 1006.96, 30.7, 29_900_000.0, 0.0, 15.0, 0.0, -15.0),
        # RHS100*100*5 braces (6m commercial) - 45 deg mitre cuts (ÜST GÖRÜNÜŞ / local Y rotation -> trapezoid)
        RawPartRecord("RHS100*100*5", "M", "S235JR", "ÇAPRAZ", "3", "1", "P4", "C1", 6, 4200.0, 100.0, 360.0, 362.88, 14.4, 9_900_000.0, -45.0, 0.0, 45.0, 0.0),
        # UPN160 compound dual-axis cut (requires 90° rotation on saw: End 1 in ÜST -45° + End 2 in YAN +30°!)
        RawPartRecord("UPN160", "U", "S235JR", "KUŞAK_ÇİFT_AÇI", "3", "1", "P7", "C2", 4, 2400.0, 65.0, 180.5, 180.5, 18.8, 4_200_000.0, -45.0, 0.0, 0.0, 30.0),
        # Hollow pipe D114.3*4 -> MUST stay in steel profiles, NOT Gijon!
        RawPartRecord("D114.3*4", "C", "S235JR", "STABILITE_BORU", "3", "1", "P5", "B1", 4, 5500.0, 114.3, 238.0, 239.58, 10.89, 7_850_000.0),
        # Cold-formed purlins CC150*2.0 (custom length by default)
        RawPartRecord("CC150*2.0", "U", "S350GD", "AŞIK", "4", "1", "P6", "A1", 10, 6250.0, 150.0, 252.0, 253.75, 4.06, 23_750_000.0),
        # Plates of varying thickness & material (PL, BL, BLL)
        RawPartRecord("PL20*400", "B", "S275JR", "TABAN_PLAKASI", "11", "1", "P10", "K1", 4, 400.0, 400.0, 96.5, 100.48, 0.0, 1_408_000.0),
        RawPartRecord("BLL12*250", "B", "S275JR", "ALIN_PLAKASI", "11", "1", "P13", "MK1", 8, 320.0, 250.0, 56.8, 60.29, 0.0, 1_390_000.0),
        RawPartRecord("PL10*250", "B", "S235JR", "BAYRAK_LEVHA", "12", "1", "P11", "MK1", 16, 300.0, 250.0, 88.2, 94.2, 0.0, 2_576_000.0),
        RawPartRecord("BL8*180", "B", "S235JR", "BERKİTME", "12", "1", "P12", "K1", 24, 240.0, 180.0, 62.4, 65.14, 0.0, 2_192_000.0),
        # Solid threaded rods (Gijon / Tij) -> Project kg'a dahil, Bağlantı Elemanlarında 1m & kesim adet!
        RawPartRecord("D20", "R", "8.8", "ANKRAJ_GIJON", "99", "1", "G1", "K1", 16, 650.0, 20.0, 25.66, 25.66, 2.467, 653_451.0),
        RawPartRecord("D20", "R", "8.8", "ANKRAJ_GIJON", "99", "1", "G2", "K2", 8, 450.0, 20.0, 8.88, 8.88, 2.467, 226_195.0),
        RawPartRecord("D16", "R", "8.8", "GİRGİN_TİJ", "99", "1", "G3", "A1", 12, 350.0, 16.0, 6.64, 6.64, 1.580, 211_115.0),
        # Modeled nuts Nut_m20 / Nut_m16 -> Project kg'a dahil, profilde yok, Cıvata/Somun tablosunda!
        RawPartRecord("Nut_m20", "B", "8", "ANKRAJ_SOMUN", "99", "1", "S1", "K1", 48, 18.0, 32.0, 3.12, 3.12, 0.0, 82_000.0),
        RawPartRecord("Nut_m16", "B", "8", "TİJ_SOMUN", "99", "1", "S2", "A1", 24, 14.0, 26.0, 0.84, 0.84, 0.0, 28_000.0),
    ]

    fasteners = [
        RawFastenerRecord("BOLT", 20.0, 60.0, "8.8", "Şantiye", 64, 14.72),
        RawFastenerRecord("BOLT", 16.0, 45.0, "8.8", "Şantiye", 96, 12.48),
        RawFastenerRecord("NUT", 20.0, 0.0, "8", "Şantiye", 64, 4.16),
        RawFastenerRecord("NUT", 16.0, 0.0, "8", "Şantiye", 96, 3.36),
        RawFastenerRecord("WASHER", 20.0, 0.0, "DIN125", "Şantiye", 128, 2.56),
        RawFastenerRecord("WASHER", 16.0, 0.0, "DIN125", "Şantiye", 192, 2.11),
    ]

    return TeklaDataset(metadata=meta, parts=parts, fasteners=fasteners)
