"""Domain models for FerroCore."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ProjectMetadata:
    """Metadata describing the loaded Tekla model or report."""

    project_name: str = "Tekla Projesi"
    project_number: str = ""
    title1: str = ""
    title2: str = ""
    model_path: str = ""
    tekla_version: str = ""
    scope: str = "RAPOR"
    report_mode: str = "TEKLIF"  # "TEKLIF" | "KESIM" | "PANEL"
    report_date: str = ""
    source_file: str = ""


@dataclass
class RawPartRecord:
    """Single ungrouped or pre-counted Tekla PART record."""

    profile: str
    profile_type: str = ""
    material: str = ""
    name: str = ""
    part_class: str = ""
    phase: str = ""
    part_pos: str = ""
    assembly_pos: str = ""
    qty: int = 1
    length_mm: float = 0.0
    width_mm: float = 0.0
    weight_net_kg: float = 0.0
    weight_gross_kg: float = 0.0
    weight_m: float = 0.0
    area_mm2: float = 0.0
    end1_angle_y: float = 0.0
    end1_angle_z: float = 0.0
    end2_angle_y: float = 0.0
    end2_angle_z: float = 0.0


@dataclass
class RawFastenerRecord:
    """Catalog BOLT, NUT, or WASHER record from Tekla."""

    record_type: str  # "BOLT", "NUT", "WASHER"
    diameter_mm: float = 0.0
    length_mm: float = 0.0
    standard: str = ""
    site_workshop: str = ""
    qty: int = 0
    weight_kg: float = 0.0


@dataclass
class TeklaDataset:
    """Complete parsed dataset containing metadata, parts, and fasteners."""

    metadata: ProjectMetadata = field(default_factory=ProjectMetadata)
    parts: list[RawPartRecord] = field(default_factory=list)
    fasteners: list[RawFastenerRecord] = field(default_factory=list)


@dataclass
class FilterCriteria:
    """Interactive filtering options applied across the UI and calculation."""

    search_text: str = ""
    materials: set[str] = field(default_factory=set)
    classes: set[str] = field(default_factory=set)
    phases: set[str] = field(default_factory=set)
    assemblies: set[str] = field(default_factory=set)
    names: set[str] = field(default_factory=set)
    excluded_profiles: set[str] = field(default_factory=set)
    split_by_material: bool = False


@dataclass
class RuleSettings:
    """Configurable engineering & procurement rules."""

    commercial_12m_prefixes: list[str] = field(
        default_factory=lambda: [
            "IPE",
            "HEA",
            "HEB",
            "HEM",
            "IPB",
            "IPBL",
            "IPBV",
            "INP",
            "IPN",
            "UPE",
            "UPN",
            "UNP",
            "NPU",
            "NPI",
            "UB",
            "UC",
            "PFC",
            "W",
        ]
    )
    default_other_bar_m: float = 6.0
    plate_prefixes: list[str] = field(
        default_factory=lambda: ["BLL", "BL", "BLECH", "PL", "PLT", "PLATE", "SAC", "LEVHA"]
    )
    purlin_prefixes: list[str] = field(
        default_factory=lambda: ["CC", "Z_ASIK", "C_ASIK"]
    )
    nut_part_prefixes: list[str] = field(
        default_factory=lambda: ["NUT_M", "NUT-M", "SOMUN_M", "SOMUN-M", "MUTTER_M", "MUTTER-M"]
    )
    rod_prefixes: list[str] = field(
        default_factory=lambda: [
            "ROD",
            "RD",
            "RUND",
            "TIJ",
            "TİJ",
            "GIJON",
            "GİJON",
            "SAPLAMA",
            "ANKRAJ",
            "ANCHOR",
            "ANKER",
            "GEWINDE",
        ]
    )
    norm_preset: str = "EN_TR"  # "EN_TR" | "DIN_DE" | "BS_UK" | "AISC_US"
    unit_gross_source: str = "AUTO_CATALOG"  # "AUTO_CATALOG" | "TEKLA_GROSS"
    extra_plate_scrap_pct: float = 0.0
    gijon_bar_length_m: float = 1.0
    saw_kerf_mm: float = 3.0
    min_splice_mm: float = 300.0
    currency: str = "TL"


@dataclass
class SteelProfileSummaryRow:
    """Aggregated steel profile or purlin row in the main estimation table."""

    key: str
    group_code: str  # "1_PROFIL" | "3_ASIK"
    profile: str
    material: str
    display_name: str
    piece_count: int
    proj_len_m: float
    stock_m: float
    net_need_m: float
    commercial_bar_m: float  # 0.0 means custom cut-to-length (no bar rounding)
    bar_count: int
    order_len_m: float
    proj_net_kg: float
    unit_gross_kg_m: float
    order_gross_kg: float
    area_m2: float
    unit_price: float = 0.0
    total_cost: float = 0.0


@dataclass
class PlateDetailRow:
    """Plate breakdown row grouped by thickness label and material grade."""

    key: str
    thickness_label: str
    thickness_mm: float
    material: str
    piece_count: int
    proj_net_kg: float
    raw_gross_kg: float
    scrap_applied_gross_kg: float
    stock_kg: float
    order_gross_kg: float
    area_m2: float
    unit_price: float = 0.0
    total_cost: float = 0.0


@dataclass
class PlateSummary:
    """Aggregated plate total row plus thickness/grade breakdown."""

    key: str = "PLT_GLOBAL"
    display_name: str = "Plaka Kesimleri"
    piece_count: int = 0
    proj_net_kg: float = 0.0
    raw_gross_kg: float = 0.0
    scrap_applied_gross_kg: float = 0.0
    stock_kg: float = 0.0
    global_stock_kg: float = 0.0
    order_gross_kg: float = 0.0
    area_m2: float = 0.0
    unit_price: float = 0.0
    total_cost: float = 0.0
    details: list[PlateDetailRow] = field(default_factory=list)


@dataclass
class GijonSummaryRow:
    """Threaded rod (Gijon/Tij) summary rounded up to commercial 1m bars."""

    key: str
    profile: str
    material: str
    total_pieces: int
    proj_len_m: float
    stock_m: float
    net_need_m: float
    bar_length_m: float
    bar_count_1m: int
    order_len_m: float
    proj_net_kg: float
    unit_gross_kg_m: float
    order_gross_kg: float
    area_m2: float
    unit_price: float = 0.0
    total_cost: float = 0.0


@dataclass
class GijonCutPieceRow:
    """Threaded rod (Gijon/Tij) piece count grouped by diameter and cut length."""

    profile: str
    material: str
    cut_length_mm: float
    piece_count: int
    total_len_m: float
    net_kg: float
    gross_kg: float


@dataclass
class NutPartRow:
    """Modeled nut part (e.g., Nut_m24) counted as fastener while preserving kg."""

    key: str
    profile: str
    material: str
    display_name: str
    piece_count: int
    proj_net_kg: float
    gross_kg: float
    unit_price: float = 0.0
    total_cost: float = 0.0


@dataclass
class FastenerRow:
    """Catalog bolt, nut, or washer aggregated row."""

    category: str  # "CIVATA" | "SOMUN" | "PUL"
    display_name: str
    diameter_mm: float
    length_mm: float
    standard: str
    site_workshop: str
    piece_count: int
    weight_kg: float


@dataclass
class ProjectTotals:
    """Reconciled project totals covering steel, plates, gijons, and Nut_m parts."""

    profiles_piece_count: int = 0
    profiles_proj_len_m: float = 0.0
    profiles_stock_m: float = 0.0
    profiles_net_need_m: float = 0.0
    profiles_bar_count: int = 0
    profiles_order_len_m: float = 0.0
    profiles_net_kg: float = 0.0
    profiles_order_gross_kg: float = 0.0

    purlins_proj_len_m: float = 0.0
    purlins_net_kg: float = 0.0
    purlins_order_gross_kg: float = 0.0

    plates_net_kg: float = 0.0
    plates_raw_gross_kg: float = 0.0
    plates_stock_kg: float = 0.0
    plates_order_gross_kg: float = 0.0

    steel_table_net_kg: float = 0.0
    steel_table_order_gross_kg: float = 0.0

    gijon_total_pieces: int = 0
    gijon_proj_len_m: float = 0.0
    gijon_stock_m: float = 0.0
    gijon_bars_1m: int = 0
    gijon_order_len_m: float = 0.0
    gijon_net_kg: float = 0.0
    gijon_order_gross_kg: float = 0.0

    nut_m_pieces: int = 0
    nut_m_net_kg: float = 0.0
    nut_m_gross_kg: float = 0.0

    fastener_parts_net_kg: float = 0.0
    fastener_parts_order_gross_kg: float = 0.0

    project_total_net_kg: float = 0.0
    project_total_order_gross_kg: float = 0.0

    bolt_catalog_pieces: int = 0
    bolt_catalog_weight_kg: float = 0.0

    stock_saved_m: float = 0.0
    stock_saved_kg: float = 0.0

    total_area_m2: float = 0.0
    steel_area_m2: float = 0.0
    plate_area_m2: float = 0.0

    total_estimated_cost: float = 0.0


@dataclass
class CalculationResult:
    """Complete output of the estimation calculation engine."""

    filtered_parts: list[RawPartRecord]
    profile_rows: list[SteelProfileSummaryRow]
    purlin_rows: list[SteelProfileSummaryRow]
    plate_summary: PlateSummary
    gijon_summaries: list[GijonSummaryRow]
    gijon_cut_pieces: list[GijonCutPieceRow]
    nut_m_rows: list[NutPartRow]
    fastener_rows: list[FastenerRow]
    totals: ProjectTotals


@dataclass
class CuttingListRow:
    """Single grouped saw-cutting item (straight or angled cut)."""

    key: str
    profile: str
    part_pos: str
    assembly_pos: str
    material: str
    name: str
    length_mm: float
    qty: int
    unit_weight_kg: float
    total_weight_kg: float
    is_angled: bool
    angle_summary: str
    end1_angle_y: float = 0.0
    end1_angle_z: float = 0.0
    end2_angle_y: float = 0.0
    end2_angle_z: float = 0.0
    category: str = "PROFIL"


@dataclass
class CuttingProfileGroup:
    """Profile-level cutting group with subtotals (longest cuts first)."""

    profile: str
    material: str
    rows: list[CuttingListRow] = field(default_factory=list)
    total_qty: int = 0
    total_length_mm: float = 0.0
    total_weight_kg: float = 0.0
    angled_qty: int = 0
    straight_qty: int = 0


@dataclass
class CuttingListResult:
    """Complete cutting list separated into straight (DÜZ) and angled (AÇILI) cuts."""

    groups: list[CuttingProfileGroup] = field(default_factory=list)
    all_rows: list[CuttingListRow] = field(default_factory=list)
    straight_rows: list[CuttingListRow] = field(default_factory=list)
    angled_rows: list[CuttingListRow] = field(default_factory=list)
    total_qty: int = 0
    total_weight_kg: float = 0.0
    angled_qty: int = 0
    straight_qty: int = 0
    total_length_mm: float = 0.0


@dataclass
class CompanyProfile:
    """User-configured company branding, contact details, logo and signature."""

    company_name: str = ""
    address: str = ""
    phone: str = ""
    email: str = ""
    website: str = ""
    tax_info: str = ""
    signatory_name: str = ""
    signatory_title: str = ""
    logo_path: str = ""
    signature_path: str = ""

    @property
    def has_any_info(self) -> bool:
        return any(
            bool((getattr(self, f) or "").strip())
            for f in (
                "company_name",
                "address",
                "phone",
                "email",
                "website",
                "tax_info",
                "signatory_name",
                "signatory_title",
                "logo_path",
                "signature_path",
            )
        )

    @property
    def contact_line(self) -> str:
        parts = [
            (v or "").strip()
            for v in (self.address, self.phone, self.email, self.website, self.tax_info)
            if (v or "").strip()
        ]
        return "  •  ".join(parts)


@dataclass
class PanelLengthRow:
    """Single length grouping inside a renamed panel type."""

    length_mm: float
    qty: int
    total_length_m: float
    total_area_m2: float = 0.0


@dataclass
class PanelTypeGroup:
    """Renamed panel group (e.g. PNL40 -> '40mm Çatı Paneli RAL9002') with Yekün totals."""

    original_profiles: list[str] = field(default_factory=list)
    display_name: str = ""
    width_mm: float = 0.0
    rows: list[PanelLengthRow] = field(default_factory=list)
    total_qty: int = 0
    total_length_m: float = 0.0
    total_area_m2: float = 0.0


@dataclass
class PanelListResult:
    """Complete panel order list grouped by user-renamed PNL* profiles."""

    groups: list[PanelTypeGroup] = field(default_factory=list)
    total_qty: int = 0
    total_length_m: float = 0.0
    total_area_m2: float = 0.0
