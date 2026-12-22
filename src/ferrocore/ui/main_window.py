"""Modern, sector-standard PySide6 desktop application for FerroCore."""

from __future__ import annotations

from datetime import datetime
import os
from pathlib import Path
import shutil
from typing import Optional

from PySide6.QtCore import Qt, QThread, QUrl, Signal
from PySide6.QtGui import QBrush, QColor, QDesktopServices, QFont, QIcon, QPalette, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ferrocore.core.calculator import (
    calculate_cutting_list,
    calculate_estimation,
    calculate_panel_list,
    classify_part,
    extract_panel_profiles,
    format_cut_angle_label,
    is_angled_cut,
)
from ferrocore.cad.cutting_drawing import CuttingPreviewWidget
from ferrocore.exporters.excel_exporter import export_estimation_to_xlsx
from ferrocore.exporters.pdf_cut_plan import export_cut_plan_to_pdf
from ferrocore.exporters.pdf_cutting_sheet import export_cutting_sheet_to_pdf
from ferrocore.core.cut_plan import build_cut_plan
from ferrocore.exporters.pdf_panel_list import export_panel_list_to_pdf
from ferrocore.core.profile_catalog import resolve_profile_geometry
from ferrocore.core.models import (
    CalculationResult,
    CompanyProfile,
    CuttingListResult,
    CuttingListRow,
    FilterCriteria,
    GijonSummaryRow,
    PlateDetailRow,
    PlateSummary,
    ProjectMetadata,
    RawPartRecord,
    RuleSettings,
    SteelProfileSummaryRow,
    TeklaDataset,
)
from ferrocore.core.parser import create_sample_dataset, parse_tmetraj
from ferrocore.data.stock_repository import BaseStockRepository, create_stock_repository
from ferrocore import APP_NAME, __version__
from ferrocore.core.updater import GITHUB_REPO, LATEST_RELEASE_WEB, UpdateCheckResult, check_for_updates
from ferrocore.data.database import FerroCoreDatabase
from ferrocore.i18n import LANG_LABELS, SUPPORTED_LANGS, fmt_int, fmt_num, t
from ferrocore.paths import get_branding_dir, get_resource_path
from ferrocore.ui.panel_dialog import PanelRenameDialog
from ferrocore.tekla.integrator import install_tekla_integration
from ferrocore.tekla.api_service import (
    TeklaProcessWindow,
    discover_tekla_sessions,
    extract_from_tekla_api,
)

_DASH = "—"

_CAT_TR = {
    "PROFIL": "Çelik Profil",
    "PURLIN": "Aşık",
    "PLATE": "Plaka",
    "GIJON": "Gijon (Tij)",
    "NUT_M": "Somun",
}


def _fmt(val: float, decimals: int = 1) -> str:
    s = f"{val:,.{decimals}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def _parse_num(text: str) -> float:
    cleaned = text.strip().replace(" ", "").replace("m", "").replace("kg", "")
    if not cleaned or cleaned in ("-", _DASH):
        return 0.0
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(".") > cleaned.rfind(","):
            cleaned = cleaned.replace(",", "")
        else:
            cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def _fmt_end_deg(ay: float, az: float) -> str:
    parts: list[str] = []
    if abs(ay) > 0.05:
        parts.append(f"Y: {abs(ay):g}°")
    if abs(az) > 0.05:
        parts.append(f"Z: {abs(az):g}°")
    return " / ".join(parts) if parts else "0° (Düz)"


def _theme_tokens(dark: bool) -> dict[str, str]:
    if dark:
        return {
            "bg": "#0B1120",
            "surface": "#111827",
            "surface_alt": "#1E293B",
            "card": "#162032",
            "border": "#263449",
            "border_soft": "#1E293B",
            "text": "#F8FAFC",
            "text_sec": "#94A3B8",
            "text_muted": "#64748B",
            "accent": "#3B82F6",
            "accent_hover": "#2563EB",
            "accent_soft": "#172554",
            "emerald": "#10B981",
            "emerald_hover": "#059669",
            "emerald_soft": "#064E3B",
            "emerald_text": "#6EE7B7",
            "input_bg": "#1E293B",
            "input_fg": "#F8FAFC",
            "edit_bg": "#3A2F12",
            "edit_fg": "#FDE68A",
            "warn_bg": "#451A03",
            "warn_fg": "#FDBA74",
            "total_bg": "#1E3A5F",
            "total_fg": "#F8FAFC",
            "sub_bg": "#0F172A",
            "sub_fg": "#94A3B8",
            "sel_bg": "#1D4ED8",
            "sel_fg": "#FFFFFF",
            "tbl_hdr_bg": "#1E293B",
            "tbl_hdr_fg": "#CBD5E1",
        }
    return {
        "bg": "#F1F5F9",
        "surface": "#FFFFFF",
        "surface_alt": "#F8FAFC",
        "card": "#FFFFFF",
        "border": "#CBD5E1",
        "border_soft": "#E2E8F0",
        "text": "#0F172A",
        "text_sec": "#475569",
        "text_muted": "#94A3B8",
        "accent": "#2563EB",
        "accent_hover": "#1D4ED8",
        "accent_soft": "#EFF6FF",
        "emerald": "#059669",
        "emerald_hover": "#047857",
        "emerald_soft": "#ECFDF5",
        "emerald_text": "#047857",
        "input_bg": "#FFFFFF",
        "input_fg": "#0F172A",
        "edit_bg": "#FEF9E7",
        "edit_fg": "#78350F",
        "warn_bg": "#FFF7ED",
        "warn_fg": "#C2410C",
        "total_bg": "#E2E8F0",
        "total_fg": "#0F172A",
        "sub_bg": "#F8FAFC",
        "sub_fg": "#64748B",
        "sel_bg": "#DBEAFE",
        "sel_fg": "#0F172A",
        "tbl_hdr_bg": "#F8FAFC",
        "tbl_hdr_fg": "#334155",
    }


def _build_qss(dark: bool) -> str:
    t = _theme_tokens(dark)
    return f"""
    QMainWindow, QDialog {{
        background-color: {t["bg"]};
        color: {t["text"]};
        font-family: "Segoe UI", "Calibri", sans-serif;
        font-size: 9.5pt;
    }}
    QWidget#workspaceRoot {{
        background-color: {t["bg"]};
        color: {t["text"]};
    }}
    /* Left Dark Navy Sidebar */
    QFrame#sidebar {{
        background-color: #0F172A;
        border-right: 1px solid #1E293B;
    }}
    QLabel#brandTitle {{
        color: #FFFFFF;
        font-size: 13pt;
        font-weight: 800;
        letter-spacing: 0.4px;
    }}
    QLabel#brandSub {{
        color: #94A3B8;
        font-size: 8pt;
    }}
    QFrame#projectCard {{
        background-color: #1E293B;
        border: 1px solid #334155;
        border-radius: 8px;
    }}
    QLabel#projName {{
        color: #F8FAFC;
        font-size: 9.5pt;
        font-weight: 700;
    }}
    QLabel#projStage {{
        color: #93C5FD;
        font-size: 8pt;
        font-weight: 600;
    }}
    QLabel#projMeta {{
        color: #94A3B8;
        font-size: 7.5pt;
    }}
    QPushButton#sideActionBtn {{
        background-color: #1E293B;
        color: #E2E8F0;
        border: 1px solid #334155;
        border-radius: 6px;
        padding: 7px 10px;
        font-size: 8.5pt;
        font-weight: 600;
        text-align: left;
    }}
    QPushButton#sideActionBtn:hover {{
        background-color: #2563EB;
        border-color: #3B82F6;
        color: #FFFFFF;
    }}
    QPushButton#navBtn {{
        background-color: transparent;
        color: #CBD5E1;
        border: none;
        border-left: 3px solid transparent;
        border-radius: 0px;
        padding: 8px 14px;
        font-size: 9.5pt;
        font-weight: 500;
        text-align: left;
    }}
    QPushButton#navBtn:hover {{
        background-color: #1E293B;
        color: #FFFFFF;
    }}
    QPushButton#navBtn:checked {{
        background-color: #1E293B;
        color: #FFFFFF;
        font-weight: 700;
        border-left: 3px solid #3B82F6;
    }}
    QPushButton#exportCta {{
        background-color: #059669;
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 10px 12px;
        font-size: 9pt;
        font-weight: 700;
    }}
    QPushButton#exportCta:hover {{
        background-color: #10B981;
    }}
    QPushButton#cutExportCta {{
        background-color: #1D4ED8;
        color: #FFFFFF;
        border: none;
        border-radius: 8px;
        padding: 8px 12px;
        font-size: 8.5pt;
        font-weight: 700;
    }}
    QPushButton#cutExportCta:hover {{
        background-color: #2563EB;
    }}

    /* Workspace Header & Cards */
    QLabel#pageTitle {{
        color: {t["text"]};
        font-size: 15pt;
        font-weight: 700;
    }}
    QLabel#pageSub {{
        color: {t["text_sec"]};
        font-size: 9pt;
    }}
    QFrame#kpiCard {{
        background-color: {t["card"]};
        border: 1px solid {t["border_soft"]};
        border-radius: 10px;
    }}
    QLabel#kpiTitle {{
        color: {t["text_sec"]};
        font-size: 7.5pt;
        font-weight: 700;
        letter-spacing: 0.5px;
    }}
    QLabel#kpiValue {{
        color: {t["text"]};
        font-size: 14pt;
        font-weight: 800;
    }}
    QLabel#kpiSub {{
        color: {t["text_muted"]};
        font-size: 8pt;
    }}

    /* Content Cards & Inspector */
    QFrame#panelCard {{
        background-color: {t["surface"]};
        border: 1px solid {t["border_soft"]};
        border-radius: 10px;
    }}
    QFrame#inspectorCard {{
        background-color: {t["surface"]};
        border: 1px solid {t["border_soft"]};
        border-radius: 10px;
    }}
    QFrame#breakdownBox {{
        background-color: {t["surface_alt"]};
        border: 1px solid {t["border_soft"]};
        border-radius: 8px;
    }}
    QFrame#savingsBanner {{
        background-color: {t["emerald_soft"]};
        border: 1px solid {t["emerald"]};
        border-radius: 8px;
    }}
    QLabel#savingsText {{
        color: {t["emerald_text"]};
        font-size: 9pt;
        font-weight: 700;
    }}

    /* Inputs & Buttons */
    QLineEdit, QComboBox, QDoubleSpinBox {{
        background-color: {t["input_bg"]};
        color: {t["input_fg"]};
        border: 1px solid {t["border"]};
        border-radius: 6px;
        padding: 5px 9px;
        min-height: 20px;
    }}
    QLineEdit:focus, QComboBox:focus, QDoubleSpinBox:focus {{
        border: 1.5px solid {t["accent"]};
    }}
    QComboBox QAbstractItemView {{
        background-color: {t["input_bg"]};
        color: {t["input_fg"]};
        selection-background-color: {t["accent"]};
        selection-color: #FFFFFF;
    }}
    QPushButton {{
        background-color: {t["surface"]};
        color: {t["text"]};
        border: 1px solid {t["border"]};
        border-radius: 6px;
        padding: 6px 12px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        background-color: {t["surface_alt"]};
        border-color: {t["accent"]};
    }}
    QPushButton#primaryBtn {{
        background-color: {t["accent"]};
        color: #FFFFFF;
        border: none;
    }}
    QPushButton#primaryBtn:hover {{
        background-color: {t["accent_hover"]};
    }}
    QPushButton#pillBtn {{
        background-color: {t["surface_alt"]};
        color: {t["text_sec"]};
        border: 1px solid {t["border"]};
        border-radius: 5px;
        padding: 4px 9px;
        font-size: 8.5pt;
        font-weight: 600;
    }}
    QPushButton#pillBtn:hover {{
        border-color: {t["accent"]};
        color: {t["accent"]};
    }}
    QPushButton#pillBtn:checked {{
        background-color: {t["accent"]};
        border-color: {t["accent"]};
        color: #FFFFFF;
    }}
    QCheckBox, QRadioButton {{
        color: {t["text"]};
        spacing: 6px;
    }}
    QLabel {{
        color: {t["text"]};
    }}
    QLabel#mutedLabel {{
        color: {t["text_sec"]};
        font-size: 8.5pt;
    }}
    QLabel#inspTitle {{
        color: {t["text"]};
        font-size: 12pt;
        font-weight: 800;
    }}
    QLabel#inspBadge {{
        background-color: {t["accent_soft"]};
        color: {t["accent"]};
        border-radius: 4px;
        padding: 2px 8px;
        font-size: 8pt;
        font-weight: 700;
    }}
    QLabel#inspWarnBadge {{
        background-color: {t["warn_bg"]};
        color: {t["warn_fg"]};
        border-radius: 4px;
        padding: 2px 8px;
        font-size: 8pt;
        font-weight: 700;
    }}
    QLabel#sectionLbl {{
        color: {t["text_sec"]};
        font-size: 8pt;
        font-weight: 700;
        letter-spacing: 0.4px;
    }}

    /* Modern Borderless-Grid Tables */
    QTableWidget {{
        background-color: {t["surface"]};
        alternate-background-color: {t["surface_alt"]};
        color: {t["text"]};
        border: none;
        gridline-color: transparent;
        selection-background-color: {t["sel_bg"]};
        selection-color: {t["sel_fg"]};
        outline: none;
    }}
    QTableWidget::item {{
        padding: 4px 8px;
        border-bottom: 1px solid {t["border_soft"]};
    }}
    QHeaderView::section {{
        background-color: {t["tbl_hdr_bg"]};
        color: {t["tbl_hdr_fg"]};
        font-weight: 700;
        font-size: 8.5pt;
        padding: 8px 8px;
        border: none;
        border-bottom: 2px solid {t["border"]};
    }}
    QStatusBar {{
        background-color: {t["surface"]};
        color: {t["text_sec"]};
        border-top: 1px solid {t["border_soft"]};
        font-size: 8.5pt;
    }}
    """


def apply_theme(app: QApplication, *, dark: bool = False) -> None:
    """Force Fusion style + explicit QPalette + QSS so Windows Dark Mode never hides text."""
    app.setStyle("Fusion")
    t = _theme_tokens(dark)
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window, QColor(t["bg"]))
    pal.setColor(QPalette.ColorRole.WindowText, QColor(t["text"]))
    pal.setColor(QPalette.ColorRole.Base, QColor(t["surface"]))
    pal.setColor(QPalette.ColorRole.AlternateBase, QColor(t["surface_alt"]))
    pal.setColor(QPalette.ColorRole.ToolTipBase, QColor(t["card"]))
    pal.setColor(QPalette.ColorRole.ToolTipText, QColor(t["text"]))
    pal.setColor(QPalette.ColorRole.Text, QColor(t["text"]))
    pal.setColor(QPalette.ColorRole.Button, QColor(t["surface"]))
    pal.setColor(QPalette.ColorRole.ButtonText, QColor(t["text"]))
    pal.setColor(QPalette.ColorRole.Highlight, QColor(t["accent"]))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(t["text_muted"]))
    app.setPalette(pal)
    app.setStyleSheet(_build_qss(dark))


class KpiCard(QFrame):
    """Spacious executive metric card."""

    def __init__(self, title: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setObjectName("kpiCard")
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumHeight(80)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 11, 16, 11)
        lay.setSpacing(3)

        self.lbl_title = QLabel(title)
        self.lbl_title.setObjectName("kpiTitle")
        self.lbl_value = QLabel("0,0")
        self.lbl_value.setObjectName("kpiValue")
        self.lbl_sub = QLabel("")
        self.lbl_sub.setObjectName("kpiSub")

        lay.addWidget(self.lbl_title)
        lay.addWidget(self.lbl_value)
        lay.addWidget(self.lbl_sub)

    def set_data(self, value: str, sub: str = "") -> None:
        self.lbl_value.setText(value)
        self.lbl_sub.setText(sub)


class TeklaSessionDialog(QDialog):
    """Multi-version (19.0, 2023.0, 2025.0, 2026.0) Tekla session & selection picker."""

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Tekla Structures Canlı Bağlantı")
        self.resize(820, 440)
        self.sessions: list[TeklaProcessWindow] = []
        self.selected_version: str = ""
        self.selected_scope: str = "selected"
        self.include_part_bolts: bool = True

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(12)

        top = QHBoxLayout()
        info = QLabel(
            "Açık Tekla Structures oturumları (19.0, 2023.0, 2025.0, 2026.0) aşağıda listelenir. "
            "Yan yana iki binadan sadece birini çekmek için Tekla'da ilgili binayı seçip "
            "'Sadece Seçili Elemanlar' seçeneğini kullanın."
        )
        info.setWordWrap(True)
        info.setObjectName("mutedLabel")
        top.addWidget(info, 1)

        btn_refresh = QPushButton("Oturumları Tara")
        btn_refresh.clicked.connect(self.refresh_sessions)
        top.addWidget(btn_refresh)
        lay.addLayout(top)

        self.tbl = QTableWidget(0, 5)
        self.tbl.setHorizontalHeaderLabels(
            ["Sürüm", "Proje / Pencere Başlığı", "API Durumu", "Seçili Öğe", "PID"]
        )
        self.tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tbl.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl.setShowGrid(False)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.verticalHeader().setDefaultSectionSize(32)
        hdr = self.tbl.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        hdr.setSectionResizeMode(4, QHeaderView.ResizeMode.Fixed)
        self.tbl.setColumnWidth(0, 82)
        self.tbl.setColumnWidth(2, 130)
        self.tbl.setColumnWidth(3, 95)
        self.tbl.setColumnWidth(4, 75)
        lay.addWidget(self.tbl, 1)

        scope_card = QFrame()
        scope_card.setObjectName("panelCard")
        sl = QHBoxLayout(scope_card)
        sl.setContentsMargins(14, 10, 14, 10)
        sl.setSpacing(18)

        self.rb_selected = QRadioButton("Sadece Seçili Elemanlar (Tek Bina / Bölge)")
        self.rb_all = QRadioButton("Tüm Model")
        self.rb_selected.setChecked(True)
        self.chk_bolts = QCheckBox("Seçili parçaların cıvatalarını otomatik dahil et")
        self.chk_bolts.setChecked(True)

        sl.addWidget(self.rb_selected)
        sl.addWidget(self.rb_all)
        sl.addStretch(1)
        sl.addWidget(self.chk_bolts)
        lay.addWidget(scope_card)

        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        btns.button(QDialogButtonBox.StandardButton.Ok).setText("Modelden Veri Çek")
        btns.button(QDialogButtonBox.StandardButton.Ok).setObjectName("primaryBtn")
        btns.button(QDialogButtonBox.StandardButton.Cancel).setText("Vazgeç")
        btns.accepted.connect(self._on_accept)
        btns.rejected.connect(self.reject)
        lay.addWidget(btns)

        self.refresh_sessions()

    def refresh_sessions(self) -> None:
        self.sessions = discover_tekla_sessions()
        self.tbl.setRowCount(len(self.sessions))
        first_connected = -1
        for i, s in enumerate(self.sessions):
            status_txt = (
                "API Hazır"
                if s.api_connected
                else ("Köprü Yok" if not s.bridge_available else "İkincil Oturum")
            )
            title = s.model_name or s.window_title
            vals = [s.version, title, status_txt, str(s.selected_count), str(s.pid)]
            for c, txt in enumerate(vals):
                it = QTableWidgetItem(txt)
                if c in (0, 2, 3, 4):
                    it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tbl.setItem(i, c, it)
            if s.api_connected and first_connected < 0:
                first_connected = i
        if first_connected >= 0:
            self.tbl.selectRow(first_connected)
            if self.sessions[first_connected].selected_count == 0:
                self.rb_all.setChecked(True)
        elif self.sessions:
            self.tbl.selectRow(0)

    def _on_accept(self) -> None:
        row = self.tbl.currentRow()
        if row < 0 or row >= len(self.sessions):
            QMessageBox.warning(self, "Oturum Seçilmedi", "Lütfen açık bir Tekla oturumu seçin.")
            return
        sess = self.sessions[row]
        if not sess.bridge_available:
            QMessageBox.warning(
                self,
                "Köprü Bulunamadı",
                f"Tekla {sess.version} için API köprüsü bulunamadı.",
            )
            return
        self.selected_version = sess.version
        self.selected_scope = "selected" if self.rb_selected.isChecked() else "all"
        self.include_part_bolts = self.chk_bolts.isChecked()
        self.accept()


class _UpdateCheckWorker(QThread):
    """Non-blocking background worker to check GitHub Releases for newer versions."""

    finished_check = Signal(object)

    def __init__(self, current_version: str, parent=None) -> None:
        super().__init__(parent)
        self._current_version = current_version

    def run(self) -> None:
        res = check_for_updates(self._current_version)
        self.finished_check.emit(res)


class MainWindow(QMainWindow):
    """Modern sidebar-driven steel estimation & cutting-list studio with inspectors on every page."""

    def __init__(
        self,
        initial_file: Optional[Path] = None,
        db: Optional[FerroCoreDatabase] = None,
    ) -> None:
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{__version__}")
        self.resize(1440, 860)

        icon_path = get_resource_path("assets", "ferrocore.ico")
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.db: FerroCoreDatabase = db if db is not None else FerroCoreDatabase()
        self.is_dark_mode: bool = bool(self.db.get_setting("dark_mode", False))
        self.ui_lang, self.report_lang = self.db.load_languages()
        self.rules = self.db.load_rules()
        self.company_profile: CompanyProfile = self.db.load_company_profile()
        self._update_worker: Optional[_UpdateCheckWorker] = None
        self._latest_download_url: str = LATEST_RELEASE_WEB
        self.stock_repo: BaseStockRepository = create_stock_repository(persistent=False)
        self.filters = FilterCriteria()
        self.dataset: TeklaDataset = TeklaDataset(
            metadata=ProjectMetadata(project_name="", scope="", report_date="")
        )
        self.result: Optional[CalculationResult] = None
        self.cut_result: Optional[CuttingListResult] = None

        self._updating_ui: bool = False
        self._selected_main_key: str = ""
        self._selected_stock_tag: str = ""
        self._selected_plate_key: str = ""
        self._selected_fastener_row: int = -1
        self._selected_gijon_key: str = ""
        self._selected_cut_key: str = ""
        self._selected_cost_key: str = ""
        self._selected_raw_idx: int = -1

        self._stock_filter_mode: str = "ALL"
        self._cut_mode: str = "ALL"

        self._build_ui()

        if initial_file and initial_file.exists():
            self.load_report_file(initial_file)
        else:
            self.load_dataset(
                self.dataset,
                status_msg="Proje yüklenmedi — Tekla'dan veri çekin veya bir .tmetraj raporu açın.",
            )

    # =========================================================================
    # UI Shell Construction
    # =========================================================================

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("workspaceRoot")
        self.setCentralWidget(root)

        outer = QHBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.sidebar = self._build_sidebar()
        outer.addWidget(self.sidebar)

        right = QWidget()
        right.setObjectName("workspaceRoot")
        rlay = QVBoxLayout(right)
        rlay.setContentsMargins(20, 16, 20, 12)
        rlay.setSpacing(12)

        # Workspace Top Header
        hdr = QHBoxLayout()
        hdr.setSpacing(12)
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self.lbl_page_title = QLabel("Metraj Özeti")
        self.lbl_page_title.setObjectName("pageTitle")
        self.lbl_page_sub = QLabel("Çelik profil, aşık ve plaka sipariş metrajı")
        self.lbl_page_sub.setObjectName("pageSub")
        title_col.addWidget(self.lbl_page_title)
        title_col.addWidget(self.lbl_page_sub)
        hdr.addLayout(title_col, 1)

        self.btn_clear_stock = QPushButton("Stokları Sıfırla")
        self.btn_clear_stock.clicked.connect(self._on_clear_stock)
        hdr.addWidget(self.btn_clear_stock)

        self.btn_theme = QPushButton("Koyu Tema")
        self.btn_theme.clicked.connect(self.toggle_theme)
        hdr.addWidget(self.btn_theme)
        rlay.addLayout(hdr)

        # 4 Executive KPI Cards
        kpi_row = QHBoxLayout()
        kpi_row.setSpacing(12)
        self.kpi_net = KpiCard("PROJE NET AĞIRLIĞI")
        self.kpi_gross = KpiCard("SİPARİŞ BRÜT AĞIRLIĞI")
        self.kpi_plate = KpiCard("PLAKALAR (NET / BRÜT)")
        self.kpi_stock_paint = KpiCard("STOK TASARRUFU & BOYA")
        for c in (self.kpi_net, self.kpi_gross, self.kpi_plate, self.kpi_stock_paint):
            kpi_row.addWidget(c, 1)
        rlay.addLayout(kpi_row)

        # Stacked Pages (0..8)
        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_page_metraj())     # 0
        self.stack.addWidget(self._build_page_stock())      # 1
        self.stack.addWidget(self._build_page_plates())     # 2
        self.stack.addWidget(self._build_page_fasteners())  # 3
        self.stack.addWidget(self._build_page_cutting())    # 4
        self.stack.addWidget(self._build_page_cost())       # 5
        self.stack.addWidget(self._build_page_raw())        # 6
        self.stack.addWidget(self._build_page_settings())   # 7
        self.stack.addWidget(self._build_page_about())      # 8
        rlay.addWidget(self.stack, 1)

        outer.addWidget(right, 1)

        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self._apply_ui_language()

    def _build_sidebar(self) -> QFrame:
        sb = QFrame()
        sb.setObjectName("sidebar")
        sb.setFixedWidth(226)
        lay = QVBoxLayout(sb)
        lay.setContentsMargins(14, 16, 14, 14)
        lay.setSpacing(10)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        lbl_logo = QLabel()
        lbl_logo.setFixedSize(36, 36)
        logo_png = get_resource_path("assets", "ferrocore.png")
        if logo_png.exists():
            pm = QPixmap(str(logo_png))
            if not pm.isNull():
                lbl_logo.setPixmap(
                    pm.scaled(
                        34,
                        34,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
        brand_row.addWidget(lbl_logo)

        brand = QVBoxLayout()
        brand.setSpacing(1)
        lbl_b = QLabel(f"{APP_NAME}  v{__version__}")
        lbl_b.setObjectName("brandTitle")
        self.lbl_brand_sub = QLabel(t("brand_sub", self.ui_lang))
        self.lbl_brand_sub.setObjectName("brandSub")
        brand.addWidget(lbl_b)
        brand.addWidget(self.lbl_brand_sub)
        brand_row.addLayout(brand, 1)
        lay.addLayout(brand_row)

        # Active Project Card (TITLE2 = Proje, TITLE1 = Aşama / İçerik)
        pcard = QFrame()
        pcard.setObjectName("projectCard")
        pl = QVBoxLayout(pcard)
        pl.setContentsMargins(10, 9, 10, 9)
        pl.setSpacing(2)
        self.lbl_side_proj = QLabel(t("no_project", self.ui_lang))
        self.lbl_side_proj.setObjectName("projName")
        self.lbl_side_proj.setWordWrap(True)
        self.lbl_side_stage = QLabel("")
        self.lbl_side_stage.setObjectName("projStage")
        self.lbl_side_stage.setWordWrap(True)
        self.lbl_side_meta = QLabel("Tekla • RAPOR")
        self.lbl_side_meta.setObjectName("projMeta")
        self.lbl_side_meta.setWordWrap(True)
        pl.addWidget(self.lbl_side_proj)
        pl.addWidget(self.lbl_side_stage)
        pl.addWidget(self.lbl_side_meta)
        lay.addWidget(pcard)

        self.btn_side_tekla = QPushButton(t("btn_pull_tekla", self.ui_lang))
        self.btn_side_tekla.setObjectName("sideActionBtn")
        self.btn_side_tekla.clicked.connect(self._on_pull_from_tekla)
        lay.addWidget(self.btn_side_tekla)

        self.btn_side_open = QPushButton(t("btn_open_report", self.ui_lang))
        self.btn_side_open.setObjectName("sideActionBtn")
        self.btn_side_open.clicked.connect(self._on_open_report)
        lay.addWidget(self.btn_side_open)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("background-color: #1E293B; max-height: 1px; border: none;")
        lay.addWidget(sep)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self._page_meta: dict[int, tuple[str, str]] = {}
        self.nav_buttons: list[QPushButton] = []

        nav_box = QVBoxLayout()
        nav_box.setContentsMargins(0, 0, 0, 0)
        nav_box.setSpacing(2)
        for idx in range(9):
            label = t(f"nav_{idx}_title", self.ui_lang)
            sub = t(f"nav_{idx}_sub", self.ui_lang)
            btn = QPushButton(label)
            btn.setObjectName("navBtn")
            btn.setCheckable(True)
            if idx == 0:
                btn.setChecked(True)
            self._page_meta[idx] = (label.replace("&&", "&"), sub)
            btn.clicked.connect(lambda _checked, i=idx: self.switch_page(i))
            self.nav_group.addButton(btn, idx)
            self.nav_buttons.append(btn)
            nav_box.addWidget(btn)
        lay.addLayout(nav_box)

        lay.addStretch(1)

        self.btn_side_panel_pdf = QPushButton(t("btn_panel_pdf", self.ui_lang))
        self.btn_side_panel_pdf.setObjectName("sideActionBtn")
        self.btn_side_panel_pdf.clicked.connect(self._on_export_panel_pdf)
        lay.addWidget(self.btn_side_panel_pdf)

        self.btn_side_cut_pdf = QPushButton(t("btn_cutting_pdf", self.ui_lang))
        self.btn_side_cut_pdf.setObjectName("cutExportCta")
        self.btn_side_cut_pdf.clicked.connect(self._on_export_cutting_pdf)
        lay.addWidget(self.btn_side_cut_pdf)

        self.btn_side_cut_plan = QPushButton(t("btn_cut_plan", self.ui_lang))
        self.btn_side_cut_plan.setObjectName("cutExportCta")
        self.btn_side_cut_plan.clicked.connect(self._on_export_cut_plan)
        lay.addWidget(self.btn_side_cut_plan)

        self.btn_side_excel = QPushButton(t("btn_excel_export", self.ui_lang))
        self.btn_side_excel.setObjectName("exportCta")
        self.btn_side_excel.clicked.connect(self._on_export_excel)
        lay.addWidget(self.btn_side_excel)

        return sb

    def switch_page(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)
        if 0 <= idx < len(self.nav_buttons):
            self.nav_buttons[idx].setChecked(True)
        title, sub = self._page_meta.get(idx, ("FerroCore", ""))
        self.lbl_page_title.setText(title)
        self.lbl_page_sub.setText(sub)

    # =========================================================================
    # Page 0: Metraj Özeti (8-Col Table with Kalite LAST + Right Inspector)
    # =========================================================================

    def _build_page_metraj(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        fcard = QFrame()
        fcard.setObjectName("panelCard")
        fl = QHBoxLayout(fcard)
        fl.setContentsMargins(12, 8, 12, 8)
        fl.setSpacing(10)

        self.txt_search = QLineEdit()
        self.txt_search.setPlaceholderText("Profil, kalite veya poz ara...")
        self.txt_search.setFixedWidth(215)
        self.txt_search.textChanged.connect(self._on_filter_changed)
        fl.addWidget(self.txt_search)

        self.cmb_material = QComboBox()
        self.cmb_material.setMinimumWidth(115)
        self.cmb_material.currentIndexChanged.connect(self._on_filter_changed)
        fl.addWidget(self.cmb_material)

        self.cmb_class = QComboBox()
        self.cmb_class.setMinimumWidth(100)
        self.cmb_class.currentIndexChanged.connect(self._on_filter_changed)
        fl.addWidget(self.cmb_class)

        self.cmb_phase = QComboBox()
        self.cmb_phase.setMinimumWidth(95)
        self.cmb_phase.currentIndexChanged.connect(self._on_filter_changed)
        fl.addWidget(self.cmb_phase)

        self.chk_split_mat = QCheckBox("Kaliteye Göre Ayır")
        self.chk_split_mat.toggled.connect(self._on_filter_changed)
        fl.addWidget(self.chk_split_mat)

        fl.addStretch(1)
        self.btn_restore_excluded = QPushButton(t("btn_restore_excluded", self.ui_lang, n=0))
        self.btn_restore_excluded.setVisible(False)
        self.btn_restore_excluded.clicked.connect(self._on_restore_excluded)
        fl.addWidget(self.btn_restore_excluded)

        self.btn_reset_filter = QPushButton(t("btn_clear_filter", self.ui_lang))
        self.btn_reset_filter.clicked.connect(self._on_reset_filters)
        fl.addWidget(self.btn_reset_filter)
        lay.addWidget(fcard)

        split = QHBoxLayout()
        split.setSpacing(14)

        tcard = QFrame()
        tcard.setObjectName("panelCard")
        tl = QVBoxLayout(tcard)
        tl.setContentsMargins(8, 8, 8, 8)

        # Col 0: Profil, 1: Gereken, 2: Stok, 3: Sipariş, 4: Birim, 5: Proje Net, 6: Sipariş Brüt, 7: Kalite, 8: Sil
        self.tbl_main = QTableWidget(0, 9)
        self.tbl_main.setHorizontalHeaderLabels(
            [
                "Profil / Malzeme",
                "Gereken (m)",
                "Stok (m)",
                "Sipariş",
                "Birim (kg/m)",
                "Proje Net (kg)",
                "Sipariş Brüt (kg)",
                "Kalite",
                "",
            ]
        )
        self._configure_table(self.tbl_main, [148, 82, 74, 134, 82, 98, 106, 72, 36])
        self.tbl_main.itemChanged.connect(self._on_main_item_changed)
        self.tbl_main.currentCellChanged.connect(self._on_main_row_selected)
        tl.addWidget(self.tbl_main)
        split.addWidget(tcard, 1)

        self.main_inspector = self._build_main_inspector()
        split.addWidget(self.main_inspector)

        lay.addLayout(split, 1)
        return page

    def _build_main_inspector(self) -> QFrame:
        card = QFrame()
        card.setObjectName("inspectorCard")
        card.setFixedWidth(302)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(11)

        hdr = QHBoxLayout()
        self.lbl_insp_name = QLabel("Bir satır seçin")
        self.lbl_insp_name.setObjectName("inspTitle")
        self.lbl_insp_badge = QLabel("Profil")
        self.lbl_insp_badge.setObjectName("inspBadge")
        hdr.addWidget(self.lbl_insp_name, 1)
        hdr.addWidget(self.lbl_insp_badge)
        lay.addLayout(hdr)

        self.lbl_insp_meta = QLabel("Kalite: —  •  Parça: 0")
        self.lbl_insp_meta.setObjectName("mutedLabel")
        lay.addWidget(self.lbl_insp_meta)

        self.lbl_insp_stock_hdr = QLabel(t("insp_stock_hdr", self.ui_lang))
        self.lbl_insp_stock_hdr.setObjectName("sectionLbl")
        lay.addWidget(self.lbl_insp_stock_hdr)

        self.spn_insp_stock = QDoubleSpinBox()
        self.spn_insp_stock.setRange(0.0, 999999.0)
        self.spn_insp_stock.setDecimals(1)
        self.spn_insp_stock.setSingleStep(1.0)
        self.spn_insp_stock.setSuffix(" m")
        self.spn_insp_stock.valueChanged.connect(self._on_insp_stock_changed)
        lay.addWidget(self.spn_insp_stock)

        quick_row = QHBoxLayout()
        quick_row.setSpacing(6)
        self.btn_q1 = QPushButton("+6 m")
        self.btn_q1.setObjectName("pillBtn")
        self.btn_q1.clicked.connect(lambda: self._bump_insp_stock(6.0))
        self.btn_q2 = QPushButton("+12 m")
        self.btn_q2.setObjectName("pillBtn")
        self.btn_q2.clicked.connect(lambda: self._bump_insp_stock(12.0))
        self.btn_q0 = QPushButton(t("insp_btn_reset", self.ui_lang))
        self.btn_q0.setObjectName("pillBtn")
        self.btn_q0.clicked.connect(lambda: self.spn_insp_stock.setValue(0.0))
        quick_row.addWidget(self.btn_q1)
        quick_row.addWidget(self.btn_q2)
        quick_row.addWidget(self.btn_q0)
        lay.addLayout(quick_row)

        self.bar_section = QWidget()
        bl = QVBoxLayout(self.bar_section)
        bl.setContentsMargins(0, 4, 0, 0)
        bl.setSpacing(6)
        self.lbl_insp_bar_hdr = QLabel(t("insp_bar_hdr", self.ui_lang))
        self.lbl_insp_bar_hdr.setObjectName("sectionLbl")
        bl.addWidget(self.lbl_insp_bar_hdr)

        bar_pills = QHBoxLayout()
        bar_pills.setSpacing(5)
        self.bar_pill_btns: dict[float, QPushButton] = {}
        for val, txt in ((6.0, "6 m"), (12.0, "12 m"), (15.0, "15 m"), (0.0, t("order_custom", self.ui_lang))):
            pb = QPushButton(txt)
            pb.setObjectName("pillBtn")
            pb.setCheckable(True)
            pb.clicked.connect(lambda _c, v=val: self._on_insp_bar_pill(v))
            self.bar_pill_btns[val] = pb
            bar_pills.addWidget(pb)
        bl.addLayout(bar_pills)

        self.spn_insp_bar = QDoubleSpinBox()
        self.spn_insp_bar.setRange(0.0, 30.0)
        self.spn_insp_bar.setDecimals(1)
        self.spn_insp_bar.setSingleStep(1.0)
        self.spn_insp_bar.setSuffix(" m")
        self.spn_insp_bar.setSpecialValueText(t("insp_bar_custom", self.ui_lang))
        self.spn_insp_bar.valueChanged.connect(self._on_insp_bar_spin_changed)
        bl.addWidget(self.spn_insp_bar)
        lay.addWidget(self.bar_section)

        self.bd_key_labels: dict[str, QLabel] = {}
        self.bd_labels = self._build_breakdown_box(
            lay,
            [
                ("need", t("bd_need", self.ui_lang)),
                ("stock", t("bd_stock", self.ui_lang)),
                ("net_m", t("bd_net_m", self.ui_lang)),
                ("order", t("bd_order", self.ui_lang)),
                ("unit", t("bd_unit", self.ui_lang)),
                ("net_kg", t("bd_net_kg", self.ui_lang)),
                ("gross_kg", t("bd_gross_kg", self.ui_lang)),
                ("area", t("bd_area", self.ui_lang)),
            ],
            bold_keys={"gross_kg", "order"},
            key_labels_out=self.bd_key_labels,
        )

        # Cross-synced PNL* panel name editor (shown only when a PNL* profile is selected)
        self.pnl_rename_section = QWidget()
        prl = QVBoxLayout(self.pnl_rename_section)
        prl.setContentsMargins(0, 4, 0, 0)
        prl.setSpacing(5)
        self.lbl_insp_pnl_hdr = QLabel(t("insp_pnl_hdr", self.ui_lang))
        self.lbl_insp_pnl_hdr.setObjectName("sectionLbl")
        prl.addWidget(self.lbl_insp_pnl_hdr)
        pr_row = QHBoxLayout()
        pr_row.setSpacing(6)
        self.ed_insp_panel_name = QLineEdit()
        self.ed_insp_panel_name.setPlaceholderText(t("insp_pnl_ph", self.ui_lang))
        self.ed_insp_panel_name.returnPressed.connect(self._on_save_insp_panel_name)
        self.btn_insp_pnl_save = QPushButton(t("insp_pnl_save", self.ui_lang))
        self.btn_insp_pnl_save.setObjectName("pillBtn")
        self.btn_insp_pnl_save.clicked.connect(self._on_save_insp_panel_name)
        pr_row.addWidget(self.ed_insp_panel_name, 1)
        pr_row.addWidget(self.btn_insp_pnl_save)
        prl.addLayout(pr_row)
        self.pnl_rename_section.setVisible(False)
        lay.addWidget(self.pnl_rename_section)

        self.btn_insp_exclude = QPushButton("✕  Projeden Çıkar (Sil)")
        self.btn_insp_exclude.setStyleSheet(
            "QPushButton { color: #DC2626; border: 1px solid #FCA5A5; border-radius: 6px; padding: 6px 10px; font-weight: 600; }"
            "QPushButton:hover { background-color: #FEE2E2; }"
        )
        self.btn_insp_exclude.clicked.connect(self._on_insp_exclude_selected)
        self.btn_insp_exclude.setVisible(False)
        lay.addWidget(self.btn_insp_exclude)

        lay.addStretch(1)
        return card

    # =========================================================================
    # Page 1: Stok Düşümü (+ Right Stock Inspector!)
    # =========================================================================

    def _build_page_stock(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(8)
        self.stock_filter_group = QButtonGroup(self)
        self.stock_filter_group.setExclusive(True)
        for code, lbl in (
            ("ALL", "Tümü"),
            ("PRO", "Profiller"),
            ("PLT", "Plakalar"),
            ("GIJ", "Gijonlar"),
        ):
            b = QPushButton(lbl)
            b.setObjectName("pillBtn")
            b.setCheckable(True)
            if code == "ALL":
                b.setChecked(True)
            b.clicked.connect(lambda _c, m=code: self._set_stock_filter(m))
            self.stock_filter_group.addButton(b)
            top.addWidget(b)

        top.addStretch(1)
        banner = QFrame()
        banner.setObjectName("savingsBanner")
        bl = QHBoxLayout(banner)
        bl.setContentsMargins(12, 6, 12, 6)
        self.lbl_stock_savings = QLabel("Stoktan Düşülen: 0,0 m  •  Tasarruf: 0,0 kg")
        self.lbl_stock_savings.setObjectName("savingsText")
        bl.addWidget(self.lbl_stock_savings)
        top.addWidget(banner)
        lay.addLayout(top)

        split = QHBoxLayout()
        split.setSpacing(14)

        tcard = QFrame()
        tcard.setObjectName("panelCard")
        tl = QVBoxLayout(tcard)
        tl.setContentsMargins(8, 8, 8, 8)

        self.tbl_stock = QTableWidget(0, 7)
        self.tbl_stock.setHorizontalHeaderLabels(
            [
                "Tür",
                "Malzeme / Kalınlık",
                "İhtiyaç",
                "Eldeki Stok",
                "Kalan",
                "Ticari Sipariş",
                "Sipariş Brüt (kg)",
            ]
        )
        self._configure_table(self.tbl_stock, [72, 165, 95, 98, 95, 145, 115])
        self.tbl_stock.itemChanged.connect(self._on_stock_table_changed)
        self.tbl_stock.currentCellChanged.connect(self._on_stock_row_selected)
        tl.addWidget(self.tbl_stock)
        split.addWidget(tcard, 1)

        # Right Stock Inspector
        scard = QFrame()
        scard.setObjectName("inspectorCard")
        scard.setFixedWidth(302)
        sl = QVBoxLayout(scard)
        sl.setContentsMargins(16, 16, 16, 16)
        sl.setSpacing(11)

        shdr = QHBoxLayout()
        self.lbl_sinsp_name = QLabel("Kalem Seçin")
        self.lbl_sinsp_name.setObjectName("inspTitle")
        self.lbl_sinsp_badge = QLabel("Stok")
        self.lbl_sinsp_badge.setObjectName("inspBadge")
        shdr.addWidget(self.lbl_sinsp_name, 1)
        shdr.addWidget(self.lbl_sinsp_badge)
        sl.addLayout(shdr)

        self.lbl_sinsp_meta = QLabel("Tablodan bir kalem seçin.")
        self.lbl_sinsp_meta.setObjectName("mutedLabel")
        sl.addWidget(self.lbl_sinsp_meta)

        lbl_ss = QLabel("ELDEKİ STOK GİRİŞİ")
        lbl_ss.setObjectName("sectionLbl")
        sl.addWidget(lbl_ss)

        self.spn_sinsp_stock = QDoubleSpinBox()
        self.spn_sinsp_stock.setRange(0.0, 999999.0)
        self.spn_sinsp_stock.setDecimals(1)
        self.spn_sinsp_stock.setSuffix(" m")
        self.spn_sinsp_stock.valueChanged.connect(self._on_sinsp_stock_changed)
        sl.addWidget(self.spn_sinsp_stock)

        sq = QHBoxLayout()
        sq.setSpacing(6)
        self.btn_sq1 = QPushButton("+6 m")
        self.btn_sq1.setObjectName("pillBtn")
        self.btn_sq1.clicked.connect(lambda: self._bump_sinsp_stock(1))
        self.btn_sq2 = QPushButton("+12 m")
        self.btn_sq2.setObjectName("pillBtn")
        self.btn_sq2.clicked.connect(lambda: self._bump_sinsp_stock(2))
        self.btn_sq0 = QPushButton("Sıfırla")
        self.btn_sq0.setObjectName("pillBtn")
        self.btn_sq0.clicked.connect(lambda: self.spn_sinsp_stock.setValue(0.0))
        sq.addWidget(self.btn_sq1)
        sq.addWidget(self.btn_sq2)
        sq.addWidget(self.btn_sq0)
        sl.addLayout(sq)

        self.sinsp_bar_box = QWidget()
        sbl = QVBoxLayout(self.sinsp_bar_box)
        sbl.setContentsMargins(0, 4, 0, 0)
        sbl.setSpacing(6)
        lbl_sb = QLabel("TİCARİ BOY (m)")
        lbl_sb.setObjectName("sectionLbl")
        sbl.addWidget(lbl_sb)
        self.spn_sinsp_bar = QDoubleSpinBox()
        self.spn_sinsp_bar.setRange(0.0, 30.0)
        self.spn_sinsp_bar.setDecimals(1)
        self.spn_sinsp_bar.setSuffix(" m")
        self.spn_sinsp_bar.setSpecialValueText("Özel Boy")
        self.spn_sinsp_bar.valueChanged.connect(self._on_sinsp_bar_changed)
        sbl.addWidget(self.spn_sinsp_bar)
        sl.addWidget(self.sinsp_bar_box)

        self.sbd_labels = self._build_breakdown_box(
            sl,
            [
                ("need", "Proje İhtiyacı:"),
                ("stock", "Eldeki Stok:"),
                ("rem", "Kalan İhtiyaç:"),
                ("order", "Ticari Sipariş:"),
                ("gross", "Sipariş Brüt:"),
            ],
            bold_keys={"order", "gross"},
        )
        sl.addStretch(1)
        split.addWidget(scard)
        lay.addLayout(split, 1)
        return page

    # =========================================================================
    # Page 2: Plakalar (Kalite LAST + Right Plate Inspector!)
    # =========================================================================

    def _build_page_plates(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        ctrl = QFrame()
        ctrl.setObjectName("panelCard")
        cl = QHBoxLayout(ctrl)
        cl.setContentsMargins(14, 9, 14, 9)
        cl.setSpacing(14)

        cl.addWidget(QLabel("Ek Sac Firesi (%):"))
        self.spn_plate_scrap = QDoubleSpinBox()
        self.spn_plate_scrap.setRange(0.0, 50.0)
        self.spn_plate_scrap.setDecimals(1)
        self.spn_plate_scrap.setSuffix(" %")
        self.spn_plate_scrap.setFixedWidth(90)
        self.spn_plate_scrap.valueChanged.connect(self._on_plate_scrap_changed)
        cl.addWidget(self.spn_plate_scrap)

        cl.addWidget(QLabel("Genel Sac Stoğu (kg):"))
        self.spn_plate_global_stock = QDoubleSpinBox()
        self.spn_plate_global_stock.setRange(0.0, 999999.0)
        self.spn_plate_global_stock.setDecimals(1)
        self.spn_plate_global_stock.setSuffix(" kg")
        self.spn_plate_global_stock.setFixedWidth(120)
        self.spn_plate_global_stock.valueChanged.connect(self._on_plate_global_stock_changed)
        cl.addWidget(self.spn_plate_global_stock)

        cl.addStretch(1)
        hint = QLabel("PL*, BL*, BLL*, PLT*, SAC*, LEVHA* otomatik plaka sayılır.")
        hint.setObjectName("mutedLabel")
        cl.addWidget(hint)
        lay.addWidget(ctrl)

        split = QHBoxLayout()
        split.setSpacing(14)

        tcard = QFrame()
        tcard.setObjectName("panelCard")
        tl = QVBoxLayout(tcard)
        tl.setContentsMargins(8, 8, 8, 8)

        # Kalite moved to LAST col (col 6)!
        self.tbl_plates = QTableWidget(0, 7)
        self.tbl_plates.setHorizontalHeaderLabels(
            [
                "Kalınlık",
                "Adet",
                "Proje Net (kg)",
                "Tekla Brüt (kg)",
                "Eldeki Stok (kg)",
                "Sipariş Brüt (kg)",
                "Kalite",
            ]
        )
        self._configure_table(self.tbl_plates, [105, 78, 120, 120, 122, 125, 95])
        self.tbl_plates.itemChanged.connect(self._on_plate_item_changed)
        self.tbl_plates.currentCellChanged.connect(self._on_plate_row_selected)
        tl.addWidget(self.tbl_plates)
        split.addWidget(tcard, 1)

        # Right Plate Inspector
        pcard = QFrame()
        pcard.setObjectName("inspectorCard")
        pcard.setFixedWidth(302)
        pl = QVBoxLayout(pcard)
        pl.setContentsMargins(16, 16, 16, 16)
        pl.setSpacing(11)

        phdr = QHBoxLayout()
        self.lbl_pinsp_name = QLabel("Plaka Seçin")
        self.lbl_pinsp_name.setObjectName("inspTitle")
        self.lbl_pinsp_badge = QLabel("Plaka")
        self.lbl_pinsp_badge.setObjectName("inspBadge")
        phdr.addWidget(self.lbl_pinsp_name, 1)
        phdr.addWidget(self.lbl_pinsp_badge)
        pl.addLayout(phdr)

        self.lbl_pinsp_meta = QLabel("Kalite: —  •  Parça: 0")
        self.lbl_pinsp_meta.setObjectName("mutedLabel")
        pl.addWidget(self.lbl_pinsp_meta)

        lbl_ps = QLabel("ELDEKİ SAC STOĞU (kg)")
        lbl_ps.setObjectName("sectionLbl")
        pl.addWidget(lbl_ps)

        self.spn_pinsp_stock = QDoubleSpinBox()
        self.spn_pinsp_stock.setRange(0.0, 999999.0)
        self.spn_pinsp_stock.setDecimals(1)
        self.spn_pinsp_stock.setSuffix(" kg")
        self.spn_pinsp_stock.valueChanged.connect(self._on_pinsp_stock_changed)
        pl.addWidget(self.spn_pinsp_stock)

        pq = QHBoxLayout()
        pq.setSpacing(6)
        for delta, txt in ((50.0, "+50 kg"), (250.0, "+250 kg"), (0.0, "Sıfırla")):
            b = QPushButton(txt)
            b.setObjectName("pillBtn")
            if delta > 0:
                b.clicked.connect(lambda _c, d=delta: self.spn_pinsp_stock.setValue(self.spn_pinsp_stock.value() + d))
            else:
                b.clicked.connect(lambda: self.spn_pinsp_stock.setValue(0.0))
            pq.addWidget(b)
        pl.addLayout(pq)

        lbl_pp = QLabel("BİRİM FİYAT (OPSİYONEL)")
        lbl_pp.setObjectName("sectionLbl")
        pl.addWidget(lbl_pp)
        self.spn_pinsp_price = QDoubleSpinBox()
        self.spn_pinsp_price.setRange(0.0, 999999.0)
        self.spn_pinsp_price.setDecimals(2)
        self.spn_pinsp_price.setSuffix(" TL/kg")
        self.spn_pinsp_price.valueChanged.connect(self._on_pinsp_price_changed)
        pl.addWidget(self.spn_pinsp_price)

        self.pbd_labels = self._build_breakdown_box(
            pl,
            [
                ("pieces", "Parça Adedi:"),
                ("net_kg", "Proje Net:"),
                ("raw_gross", "Tekla Brüt:"),
                ("scrap_gross", "Fireli Brüt:"),
                ("stock_kg", "Eldeki Stok:"),
                ("order_kg", "Sipariş Brüt:"),
                ("area", "Boya Alanı:"),
            ],
            bold_keys={"order_kg"},
        )
        pl.addStretch(1)
        split.addWidget(pcard)
        lay.addLayout(split, 1)
        return page

    # =========================================================================
    # Page 3: Bağlantı Elemanları (Standart / Kalite LAST + Full Inspector)
    # =========================================================================

    def _build_page_fasteners(self) -> QWidget:
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        tcard = QFrame()
        tcard.setObjectName("panelCard")
        tl = QVBoxLayout(tcard)
        tl.setContentsMargins(8, 8, 8, 8)

        # Col 0: Tür, 1: Bağlantı Elemanı, 2: Stok (m), 3: Miktar, 4: Ağırlık (kg), 5: Standart / Kalite (LAST!)
        self.tbl_fasteners = QTableWidget(0, 6)
        self.tbl_fasteners.setHorizontalHeaderLabels(
            [
                "Tür",
                "Bağlantı Elemanı",
                "Stok (m)",
                "Miktar",
                "Ağırlık (kg)",
                "Standart / Kalite",
            ]
        )
        self._configure_table(self.tbl_fasteners, [92, 235, 86, 125, 102, 145])
        self.tbl_fasteners.itemChanged.connect(self._on_fastener_item_changed)
        self.tbl_fasteners.currentCellChanged.connect(self._on_fastener_row_selected)
        tl.addWidget(self.tbl_fasteners)
        lay.addWidget(tcard, 1)

        gcard = QFrame()
        gcard.setObjectName("inspectorCard")
        gcard.setFixedWidth(302)
        gl = QVBoxLayout(gcard)
        gl.setContentsMargins(16, 16, 16, 16)
        gl.setSpacing(11)

        ghdr = QHBoxLayout()
        self.lbl_ginsp_name = QLabel("Bağlantı Seçin")
        self.lbl_ginsp_name.setObjectName("inspTitle")
        self.lbl_ginsp_badge = QLabel("Gijon")
        self.lbl_ginsp_badge.setObjectName("inspBadge")
        ghdr.addWidget(self.lbl_ginsp_name, 1)
        ghdr.addWidget(self.lbl_ginsp_badge)
        gl.addLayout(ghdr)

        self.lbl_ginsp_meta = QLabel("Gijon satırında stok ve ticari boy düzenlenebilir.")
        self.lbl_ginsp_meta.setObjectName("mutedLabel")
        self.lbl_ginsp_meta.setWordWrap(True)
        gl.addWidget(self.lbl_ginsp_meta)

        self.gijon_edit_box = QWidget()
        gel = QVBoxLayout(self.gijon_edit_box)
        gel.setContentsMargins(0, 0, 0, 0)
        gel.setSpacing(8)

        lbl_gs = QLabel("ELDEKİ GİJON STOĞU (m)")
        lbl_gs.setObjectName("sectionLbl")
        gel.addWidget(lbl_gs)

        self.spn_ginsp_stock = QDoubleSpinBox()
        self.spn_ginsp_stock.setRange(0.0, 99999.0)
        self.spn_ginsp_stock.setDecimals(1)
        self.spn_ginsp_stock.setSuffix(" m")
        self.spn_ginsp_stock.valueChanged.connect(self._on_ginsp_stock_changed)
        gel.addWidget(self.spn_ginsp_stock)

        gq = QHBoxLayout()
        gq.setSpacing(6)
        for delta, txt in ((1.0, "+1 m"), (5.0, "+5 m"), (0.0, "Sıfırla")):
            b = QPushButton(txt)
            b.setObjectName("pillBtn")
            if delta > 0:
                b.clicked.connect(lambda _c, d=delta: self.spn_ginsp_stock.setValue(self.spn_ginsp_stock.value() + d))
            else:
                b.clicked.connect(lambda: self.spn_ginsp_stock.setValue(0.0))
            gq.addWidget(b)
        gel.addLayout(gq)

        lbl_gb = QLabel("TİCARİ GİJON BOYU (m)")
        lbl_gb.setObjectName("sectionLbl")
        gel.addWidget(lbl_gb)

        self.spn_ginsp_bar = QDoubleSpinBox()
        self.spn_ginsp_bar.setRange(0.5, 12.0)
        self.spn_ginsp_bar.setDecimals(1)
        self.spn_ginsp_bar.setSingleStep(0.5)
        self.spn_ginsp_bar.setSuffix(" m")
        self.spn_ginsp_bar.valueChanged.connect(self._on_ginsp_bar_changed)
        gel.addWidget(self.spn_ginsp_bar)
        gl.addWidget(self.gijon_edit_box)

        self.gbd_labels = self._build_breakdown_box(
            gl,
            [
                ("type", "Kategori:"),
                ("std", "Standart / Kalite:"),
                ("pieces", "Miktar:"),
                ("len", "Toplam Boy:"),
                ("bars", "Sipariş Boyu:"),
                ("net_kg", "Proje Net:"),
                ("gross_kg", "Sipariş Brüt:"),
            ],
            bold_keys={"gross_kg", "bars"},
        )
        gl.addStretch(1)
        lay.addWidget(gcard)
        return page

    # =========================================================================
    # Page 4: Kesim Listesi (NEW! Angled vs Straight + Right Cutting Inspector)
    # =========================================================================

    def _build_page_cutting(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        bar = QFrame()
        bar.setObjectName("panelCard")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(12, 8, 12, 8)
        bl.setSpacing(8)

        self.cut_mode_group = QButtonGroup(self)
        self.cut_mode_group.setExclusive(True)
        for code, lbl in (
            ("ALL", "Tümü"),
            ("STRAIGHT", "Düz (Açısız)"),
            ("ANGLED", "Açılı Kesimler"),
        ):
            b = QPushButton(lbl)
            b.setObjectName("pillBtn")
            b.setCheckable(True)
            if code == "ALL":
                b.setChecked(True)
            b.clicked.connect(lambda _c, m=code: self._set_cut_mode(m))
            self.cut_mode_group.addButton(b)
            bl.addWidget(b)

        self.cmb_cut_profile = QComboBox()
        self.cmb_cut_profile.setMinimumWidth(130)
        self.cmb_cut_profile.currentIndexChanged.connect(self._refresh_cutting_views)
        bl.addWidget(self.cmb_cut_profile)

        self.chk_cut_no_plates = QCheckBox("Plakaları Hariç Tut")
        self.chk_cut_no_plates.setChecked(True)
        self.chk_cut_no_plates.toggled.connect(self._refresh_cutting_views)
        bl.addWidget(self.chk_cut_no_plates)

        bl.addStretch(1)

        self.lbl_cut_counts = QLabel("0 Düz • 0 Açılı")
        self.lbl_cut_counts.setObjectName("mutedLabel")
        bl.addWidget(self.lbl_cut_counts)

        btn_cut_pdf = QPushButton("Kesim Föyü PDF Oluştur")
        btn_cut_pdf.setObjectName("primaryBtn")
        btn_cut_pdf.clicked.connect(self._on_export_cutting_pdf)
        bl.addWidget(btn_cut_pdf)
        lay.addWidget(bar)

        split = QHBoxLayout()
        split.setSpacing(14)

        tcard = QFrame()
        tcard.setObjectName("panelCard")
        tl = QVBoxLayout(tcard)
        tl.setContentsMargins(8, 8, 8, 8)

        # 7 columns — matching reference -- KesimListesi.rpt order (NO Kalite!)
        self.tbl_cut = QTableWidget(0, 7)
        self.tbl_cut.setHorizontalHeaderLabels(
            [
                "Poz",
                "Adet",
                "Profil",
                "Uzunluk (mm)",
                "Açı / Kesim",
                "Tekil (kg)",
                "Toplam (kg)",
            ]
        )
        self._configure_table(self.tbl_cut, [86, 68, 145, 118, 155, 96, 110])
        self.tbl_cut.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_cut.currentCellChanged.connect(self._on_cut_row_selected)
        tl.addWidget(self.tbl_cut)
        split.addWidget(tcard, 1)

        # Right Cutting Inspector + Live 2D Profile & Bevel Preview!
        ccard = QFrame()
        ccard.setObjectName("inspectorCard")
        ccard.setFixedWidth(316)
        cl = QVBoxLayout(ccard)
        cl.setContentsMargins(14, 14, 14, 14)
        cl.setSpacing(9)

        chdr = QHBoxLayout()
        self.lbl_cinsp_name = QLabel("Kesim Seçin")
        self.lbl_cinsp_name.setObjectName("inspTitle")
        self.lbl_cinsp_badge = QLabel("DÜZ")
        self.lbl_cinsp_badge.setObjectName("inspBadge")
        chdr.addWidget(self.lbl_cinsp_name, 1)
        chdr.addWidget(self.lbl_cinsp_badge)
        cl.addLayout(chdr)

        self.lbl_cinsp_meta = QLabel("Parça seçerek 2D kesim çizimini görün.")
        self.lbl_cinsp_meta.setObjectName("mutedLabel")
        self.lbl_cinsp_meta.setWordWrap(True)
        cl.addWidget(self.lbl_cinsp_meta)

        self.cut_preview = CuttingPreviewWidget()
        cl.addWidget(self.cut_preview)

        self.cbd_labels = self._build_breakdown_box(
            cl,
            [
                ("pos", "Parça / Montaj Poz:"),
                ("status", "Kesim Durumu:"),
                ("end1", "Uç 1 Açıları:"),
                ("end2", "Uç 2 Açıları:"),
                ("qty", "Kesim Adedi:"),
                ("len", "Kesim Boyu:"),
                ("tot_wt", "Toplam Ağırlık:"),
            ],
            bold_keys={"status", "len", "tot_wt"},
        )

        lbl_pg = QLabel("PROFİL GRUBU ÖZETİ")
        lbl_pg.setObjectName("sectionLbl")
        cl.addWidget(lbl_pg)

        self.cgrp_labels = self._build_breakdown_box(
            cl,
            [
                ("g_qty", "Grup Toplam Adet:"),
                ("g_split", "Açılı / Düz Dağılım:"),
                ("g_len", "Toplam Kesim Boyu:"),
                ("g_wt", "Grup Ağırlığı:"),
            ],
            bold_keys={"g_wt"},
        )
        cl.addStretch(1)
        split.addWidget(ccard)
        lay.addLayout(split, 1)
        return page

    # =========================================================================
    # Page 5: Maliyet & Boya (+ Right Cost & Paint Inspector!)
    # =========================================================================

    def _build_page_cost(self) -> QWidget:
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        top = QFrame()
        top.setObjectName("panelCard")
        tl = QHBoxLayout(top)
        tl.setContentsMargins(14, 9, 14, 9)
        tl.setSpacing(16)

        self.lbl_paint_steel = QLabel("Profil Boya: 0,0 m²")
        self.lbl_paint_plate = QLabel("Plaka Boya: 0,0 m²")
        self.lbl_cost_total = QLabel("Tahmini Tutar: 0,00 TL")
        f = self.lbl_cost_total.font()
        f.setBold(True)
        self.lbl_cost_total.setFont(f)

        tl.addWidget(self.lbl_paint_steel)
        tl.addWidget(self.lbl_paint_plate)
        tl.addStretch(1)
        tl.addWidget(QLabel("Para Birimi:"))
        self.cmb_currency = QComboBox()
        self.cmb_currency.addItems(["TL", "USD", "EUR"])
        self.cmb_currency.setFixedWidth(82)
        self.cmb_currency.currentTextChanged.connect(self._on_currency_changed)
        tl.addWidget(self.cmb_currency)
        tl.addWidget(self.lbl_cost_total)
        lay.addWidget(top)

        split = QHBoxLayout()
        split.setSpacing(14)

        tcard = QFrame()
        tcard.setObjectName("panelCard")
        cl = QVBoxLayout(tcard)
        cl.setContentsMargins(8, 8, 8, 8)

        self.tbl_cost = QTableWidget(0, 6)
        self.tbl_cost.setHorizontalHeaderLabels(
            [
                "Grup",
                "Kalem / Profil",
                "Boya Alanı (m²)",
                "Sipariş Brüt (kg)",
                "Birim Fiyat (TL/kg)",
                "Tahmini Tutar (TL)",
            ]
        )
        self._configure_table(self.tbl_cost, [78, 190, 115, 125, 130, 140])
        self.tbl_cost.itemChanged.connect(self._on_cost_item_changed)
        self.tbl_cost.currentCellChanged.connect(self._on_cost_row_selected)
        cl.addWidget(self.tbl_cost)
        split.addWidget(tcard, 1)

        # Right Cost Inspector
        mcard = QFrame()
        mcard.setObjectName("inspectorCard")
        mcard.setFixedWidth(302)
        ml = QVBoxLayout(mcard)
        ml.setContentsMargins(16, 16, 16, 16)
        ml.setSpacing(11)

        mhdr = QHBoxLayout()
        self.lbl_minsp_name = QLabel("Kalem Seçin")
        self.lbl_minsp_name.setObjectName("inspTitle")
        self.lbl_minsp_badge = QLabel("Maliyet")
        self.lbl_minsp_badge.setObjectName("inspBadge")
        mhdr.addWidget(self.lbl_minsp_name, 1)
        mhdr.addWidget(self.lbl_minsp_badge)
        ml.addLayout(mhdr)

        self.lbl_minsp_meta = QLabel("Birim fiyat girerek teklif tutarını hesaplayın.")
        self.lbl_minsp_meta.setObjectName("mutedLabel")
        ml.addWidget(self.lbl_minsp_meta)

        lbl_mp = QLabel("BİRİM FİYAT")
        lbl_mp.setObjectName("sectionLbl")
        ml.addWidget(lbl_mp)

        self.spn_minsp_price = QDoubleSpinBox()
        self.spn_minsp_price.setRange(0.0, 999999.0)
        self.spn_minsp_price.setDecimals(2)
        self.spn_minsp_price.setSuffix(" TL/kg")
        self.spn_minsp_price.valueChanged.connect(self._on_minsp_price_changed)
        ml.addWidget(self.spn_minsp_price)

        mq = QHBoxLayout()
        mq.setSpacing(6)
        for delta, txt in ((10.0, "+10"), (25.0, "+25"), (0.0, "Sıfırla")):
            b = QPushButton(txt)
            b.setObjectName("pillBtn")
            if delta > 0:
                b.clicked.connect(lambda _c, d=delta: self.spn_minsp_price.setValue(self.spn_minsp_price.value() + d))
            else:
                b.clicked.connect(lambda: self.spn_minsp_price.setValue(0.0))
            mq.addWidget(b)
        ml.addLayout(mq)

        self.mbd_labels = self._build_breakdown_box(
            ml,
            [
                ("kg", "Sipariş Brüt:"),
                ("area", "Boya Yüzeyi:"),
                ("price", "Birim Fiyat:"),
                ("total", "Kalem Tutarı:"),
            ],
            bold_keys={"total"},
        )
        ml.addStretch(1)
        split.addWidget(mcard)
        lay.addLayout(split, 1)
        return page

    # =========================================================================
    # Page 6: Ham Parça Listesi (+ Right Part Detail Inspector!)
    # =========================================================================

    def _build_page_raw(self) -> QWidget:
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(14)

        tcard = QFrame()
        tcard.setObjectName("panelCard")
        tl = QVBoxLayout(tcard)
        tl.setContentsMargins(8, 8, 8, 8)

        self.tbl_raw = QTableWidget(0, 9)
        self.tbl_raw.setHorizontalHeaderLabels(
            [
                "Profil",
                "Grup",
                "Adet",
                "Boy (mm)",
                "Net (kg)",
                "Brüt (kg)",
                "Parça Poz",
                "Montaj",
                "Kalite",
            ]
        )
        self._configure_table(self.tbl_raw, [130, 88, 56, 86, 86, 86, 80, 80, 78])
        self.tbl_raw.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tbl_raw.currentCellChanged.connect(self._on_raw_row_selected)
        tl.addWidget(self.tbl_raw)
        lay.addWidget(tcard, 1)

        # Right Part Detail Inspector
        rcard = QFrame()
        rcard.setObjectName("inspectorCard")
        rcard.setFixedWidth(302)
        rl = QVBoxLayout(rcard)
        rl.setContentsMargins(16, 16, 16, 16)
        rl.setSpacing(11)

        rhdr = QHBoxLayout()
        self.lbl_rinsp_name = QLabel("Parça Seçin")
        self.lbl_rinsp_name.setObjectName("inspTitle")
        self.lbl_rinsp_badge = QLabel("Parça")
        self.lbl_rinsp_badge.setObjectName("inspBadge")
        rhdr.addWidget(self.lbl_rinsp_name, 1)
        rhdr.addWidget(self.lbl_rinsp_badge)
        rl.addLayout(rhdr)

        self.lbl_rinsp_meta = QLabel("Denetim kaydı detayları burada görünür.")
        self.lbl_rinsp_meta.setObjectName("mutedLabel")
        self.lbl_rinsp_meta.setWordWrap(True)
        rl.addWidget(self.lbl_rinsp_meta)

        self.rbd_labels = self._build_breakdown_box(
            rl,
            [
                ("name", "Parça Adı:"),
                ("mat", "Malzeme Kalitesi:"),
                ("pos", "Parça / Montaj Poz:"),
                ("dims", "Boy / Genişlik:"),
                ("angle", "Kesim Açısı:"),
                ("net_kg", "Net Ağırlık:"),
                ("gross_kg", "Brüt Ağırlık:"),
                ("unit_m", "Birim (kg/m):"),
                ("area", "Boya Alanı:"),
                ("cls_ph", "Class / Faz:"),
            ],
            bold_keys={"angle", "net_kg"},
        )
        rl.addStretch(1)
        lay.addWidget(rcard)
        return page

    # =========================================================================
    # Page 7: Ayarlar (Şirket Bilgileri + Mühendislik Kuralları)
    # =========================================================================

    def _build_page_settings(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 0, 8, 12)
        lay.setSpacing(16)

        # --- Card 0: Dil, Rapor Dili & Çelik Normu ---
        lang_card = QFrame()
        lang_card.setObjectName("panelCard")
        lang_card.setMaximumWidth(780)
        lform = QFormLayout(lang_card)
        lform.setContentsMargins(22, 18, 22, 18)
        lform.setSpacing(10)

        self.lbl_set_lang_hdr = QLabel(t("set_lang_hdr", self.ui_lang))
        self.lbl_set_lang_hdr.setObjectName("sectionTitle")
        lform.addRow(self.lbl_set_lang_hdr)

        self.lbl_set_lang_sub = QLabel(t("set_lang_sub", self.ui_lang))
        self.lbl_set_lang_sub.setObjectName("mutedLabel")
        self.lbl_set_lang_sub.setWordWrap(True)
        lform.addRow(self.lbl_set_lang_sub)

        self.cmb_ui_lang = QComboBox()
        self.cmb_rep_lang = QComboBox()
        for code in SUPPORTED_LANGS:
            self.cmb_ui_lang.addItem(LANG_LABELS[code], code)
            self.cmb_rep_lang.addItem(LANG_LABELS[code], code)
        self.cmb_ui_lang.setCurrentIndex(max(0, self.cmb_ui_lang.findData(self.ui_lang)))
        self.cmb_rep_lang.setCurrentIndex(max(0, self.cmb_rep_lang.findData(self.report_lang)))

        self.cmb_norm_preset = QComboBox()
        self.cmb_norm_preset.addItem("EN / TR (IPE, HEA/B/M, UPN, RHS, [] — 12m / 6m)", "EN_TR")
        self.cmb_norm_preset.addItem("DIN / DE (IPE, HEA/B/M, IPB, UPN, QRO, RO — 12m / 6m)", "DIN_DE")
        self.cmb_norm_preset.addItem("BS / UK (UB, UC, PFC, SHS, RHS, CHS, RSA — 12m / 6m)", "BS_UK")
        self.cmb_norm_preset.addItem("AISC / US (W, WT, HSS, MC, PIPE, L — 12.2m / 6.1m)", "AISC_US")
        self.cmb_norm_preset.setCurrentIndex(max(0, self.cmb_norm_preset.findData(self.rules.norm_preset)))

        lform.addRow(t("lbl_ui_lang", self.ui_lang), self.cmb_ui_lang)
        lform.addRow(t("lbl_rep_lang", self.ui_lang), self.cmb_rep_lang)
        lform.addRow(t("lbl_norm", self.ui_lang), self.cmb_norm_preset)

        lang_btn_row = QHBoxLayout()
        self.btn_save_lang = QPushButton(t("btn_save_lang", self.ui_lang))
        self.btn_save_lang.setObjectName("primaryBtn")
        self.btn_save_lang.setFixedWidth(250)
        self.btn_save_lang.clicked.connect(self._on_apply_language_settings)
        lang_btn_row.addWidget(self.btn_save_lang)
        lang_btn_row.addStretch(1)
        lform.addRow("", lang_btn_row)

        lay.addWidget(lang_card)

        # --- Card 1: Şirket Bilgileri, Logo & İmza ---
        comp_card = QFrame()
        comp_card.setObjectName("panelCard")
        comp_card.setMaximumWidth(780)
        cform = QFormLayout(comp_card)
        cform.setContentsMargins(22, 18, 22, 18)
        cform.setSpacing(10)

        lbl_comp_hdr = QLabel("Şirket Bilgileri, Logo & İmza")
        lbl_comp_hdr.setObjectName("sectionTitle")
        cform.addRow(lbl_comp_hdr)

        lbl_comp_sub = QLabel(
            "Teklif Listesi (Excel) ve Panel Listesi (PDF) tüm şirket bilgilerini kullanır; "
            "Kesim Föyü (PDF) başlığında yalnızca Şirket Adı gösterilir."
        )
        lbl_comp_sub.setObjectName("mutedLabel")
        lbl_comp_sub.setWordWrap(True)
        cform.addRow(lbl_comp_sub)

        cp = self.company_profile
        self.ed_comp_name = QLineEdit(cp.company_name)
        self.ed_comp_name.setPlaceholderText("Örn: ADL Çelik Yapı Mühendislik A.Ş.")
        self.ed_comp_addr = QLineEdit(cp.address)
        self.ed_comp_addr.setPlaceholderText("Adres")
        self.ed_comp_phone = QLineEdit(cp.phone)
        self.ed_comp_phone.setPlaceholderText("+90 (212) 000 00 00")
        self.ed_comp_email = QLineEdit(cp.email)
        self.ed_comp_email.setPlaceholderText("info@firma.com")
        self.ed_comp_web = QLineEdit(cp.website)
        self.ed_comp_web.setPlaceholderText("www.firma.com")
        self.ed_comp_tax = QLineEdit(cp.tax_info)
        self.ed_comp_tax.setPlaceholderText("Vergi Dairesi / Vergi No (isteğe bağlı)")
        self.ed_sig_name = QLineEdit(cp.signatory_name)
        self.ed_sig_name.setPlaceholderText("Yetkili Adı Soyadı")
        self.ed_sig_title = QLineEdit(cp.signatory_title)
        self.ed_sig_title.setPlaceholderText("Ünvan (Örn: Proje Müdürü / İnş. Müh.)")

        cform.addRow("Şirket Adı:", self.ed_comp_name)
        cform.addRow("Adres:", self.ed_comp_addr)
        cform.addRow("Telefon:", self.ed_comp_phone)
        cform.addRow("E-posta:", self.ed_comp_email)
        cform.addRow("Web Sitesi:", self.ed_comp_web)
        cform.addRow("Vergi Bilgisi:", self.ed_comp_tax)
        cform.addRow("Yetkili Adı:", self.ed_sig_name)
        cform.addRow("Yetkili Ünvanı:", self.ed_sig_title)

        # Logo picker row
        self._pending_logo_path: str = cp.logo_path
        logo_row = QHBoxLayout()
        logo_row.setSpacing(8)
        self.lbl_logo_preview = QLabel("Logo seçilmedi")
        self.lbl_logo_preview.setFixedSize(140, 44)
        self.lbl_logo_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_logo_preview.setObjectName("breakdownBox")
        btn_pick_logo = QPushButton("Logo Seç...")
        btn_pick_logo.clicked.connect(lambda: self._on_pick_branding_image("logo"))
        btn_clr_logo = QPushButton("Temizle")
        btn_clr_logo.clicked.connect(lambda: self._on_clear_branding_image("logo"))
        logo_row.addWidget(self.lbl_logo_preview)
        logo_row.addWidget(btn_pick_logo)
        logo_row.addWidget(btn_clr_logo)
        logo_row.addStretch(1)
        cform.addRow("Şirket Logosu:", logo_row)

        # Signature picker row
        self._pending_sig_path: str = cp.signature_path
        sig_row = QHBoxLayout()
        sig_row.setSpacing(8)
        self.lbl_sig_preview = QLabel("İmza seçilmedi")
        self.lbl_sig_preview.setFixedSize(140, 44)
        self.lbl_sig_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_sig_preview.setObjectName("breakdownBox")
        btn_pick_sig = QPushButton("İmza / Kaşe Seç...")
        btn_pick_sig.clicked.connect(lambda: self._on_pick_branding_image("signature"))
        btn_clr_sig = QPushButton("Temizle")
        btn_clr_sig.clicked.connect(lambda: self._on_clear_branding_image("signature"))
        sig_row.addWidget(self.lbl_sig_preview)
        sig_row.addWidget(btn_pick_sig)
        sig_row.addWidget(btn_clr_sig)
        sig_row.addStretch(1)
        cform.addRow("İmza / Kaşe Görseli:", sig_row)

        self._refresh_branding_previews()

        comp_btn_row = QHBoxLayout()
        btn_save_comp = QPushButton("Şirket Bilgilerini Kaydet")
        btn_save_comp.setObjectName("primaryBtn")
        btn_save_comp.setFixedWidth(195)
        btn_save_comp.clicked.connect(self._on_save_company_profile)
        comp_btn_row.addWidget(btn_save_comp)
        comp_btn_row.addStretch(1)
        cform.addRow("", comp_btn_row)

        lay.addWidget(comp_card)

        # --- Card 2: Mühendislik & Metraj Kuralları ---
        card = QFrame()
        card.setObjectName("panelCard")
        card.setMaximumWidth(780)
        form = QFormLayout(card)
        form.setContentsMargins(22, 18, 22, 18)
        form.setSpacing(12)

        lbl_rule_hdr = QLabel("Mühendislik & Metraj Kuralları")
        lbl_rule_hdr.setObjectName("sectionTitle")
        form.addRow(lbl_rule_hdr)

        self.ed_12m = QLineEdit(", ".join(self.rules.commercial_12m_prefixes))
        self.spn_other_bar = QDoubleSpinBox()
        self.spn_other_bar.setRange(1.0, 24.0)
        self.spn_other_bar.setDecimals(1)
        self.spn_other_bar.setSuffix(" m")
        self.spn_other_bar.setValue(self.rules.default_other_bar_m)

        self.ed_plate_pref = QLineEdit(", ".join(self.rules.plate_prefixes))
        self.spn_gijon_bar = QDoubleSpinBox()
        self.spn_gijon_bar.setRange(0.5, 12.0)
        self.spn_gijon_bar.setDecimals(1)
        self.spn_gijon_bar.setSuffix(" m")
        self.spn_gijon_bar.setValue(self.rules.gijon_bar_length_m)

        self.cmb_gross_src = QComboBox()
        self.cmb_gross_src.addItem("Katalog Birim Ağırlık (WEIGHT_M — Önerilen)", "AUTO_CATALOG")
        self.cmb_gross_src.addItem("Tekla Parça Brüt Ortalaması (WEIGHT_GROSS / Boy)", "TEKLA_GROSS")

        form.addRow("12m Ticari Boy Önekleri:", self.ed_12m)
        form.addRow("Diğer Profiller Varsayılan Boy:", self.spn_other_bar)
        form.addRow("Plaka Profil Önekleri:", self.ed_plate_pref)
        form.addRow("Gijon Ticari Boyu:", self.spn_gijon_bar)

        self.spn_saw_kerf = QDoubleSpinBox()
        self.spn_saw_kerf.setRange(0.0, 10.0)
        self.spn_saw_kerf.setDecimals(1)
        self.spn_saw_kerf.setSuffix(" mm")
        self.spn_saw_kerf.setValue(self.rules.saw_kerf_mm)
        form.addRow("Kesim Planı — Testere Payı:", self.spn_saw_kerf)

        self.spn_min_splice = QDoubleSpinBox()
        self.spn_min_splice.setRange(0.0, 1500.0)
        self.spn_min_splice.setDecimals(0)
        self.spn_min_splice.setSingleStep(50.0)
        self.spn_min_splice.setSuffix(" mm")
        self.spn_min_splice.setValue(self.rules.min_splice_mm)
        form.addRow("Kesim Planı — En Kısa Ek Parçası:", self.spn_min_splice)
        form.addRow("Sipariş Brüt Ağırlık Kaynağı:", self.cmb_gross_src)

        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        btn_apply = QPushButton("Kuralları Kaydet & Uygula")
        btn_apply.setObjectName("primaryBtn")
        btn_apply.setFixedWidth(185)
        btn_apply.clicked.connect(self._on_apply_settings)
        btn_row.addWidget(btn_apply)

        btn_tekla_int = QPushButton("Tekla Entegrasyonunu Güncelle")
        btn_tekla_int.clicked.connect(self._on_install_tekla_integration)
        btn_row.addWidget(btn_tekla_int)
        btn_row.addStretch(1)
        form.addRow("", btn_row)

        lbl_db = QLabel(f"Veritabanı (SQLite v{self.db.get_schema_version()}): {self.db.db_path}")
        lbl_db.setObjectName("mutedLabel")
        lbl_db.setWordWrap(True)
        form.addRow("", lbl_db)

        lay.addWidget(card)
        lay.addStretch(1)
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        return page

    # =========================================================================
    # Page 8: Hakkında & Güncelleme (About & GitHub Update Checker)
    # =========================================================================

    def _build_page_about(self) -> QWidget:
        page = QWidget()
        outer = QVBoxLayout(page)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        inner = QWidget()
        lay = QVBoxLayout(inner)
        lay.setContentsMargins(0, 0, 8, 12)
        lay.setSpacing(16)

        # --- Card 1: Product Identity & Logo ---
        hero = QFrame()
        hero.setObjectName("panelCard")
        hero.setMaximumWidth(780)
        hlay = QHBoxLayout(hero)
        hlay.setContentsMargins(24, 22, 24, 22)
        hlay.setSpacing(18)

        lbl_big_logo = QLabel()
        lbl_big_logo.setFixedSize(72, 72)
        logo_png = get_resource_path("assets", "ferrocore.png")
        if logo_png.exists():
            pm = QPixmap(str(logo_png))
            if not pm.isNull():
                lbl_big_logo.setPixmap(
                    pm.scaled(
                        68,
                        68,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
        hlay.addWidget(lbl_big_logo, 0, Qt.AlignmentFlag.AlignTop)

        info_col = QVBoxLayout()
        info_col.setSpacing(6)
        lbl_name = QLabel(f"{APP_NAME}  v{__version__}")
        lbl_name.setObjectName("pageTitle")
        self.lbl_about_desc = QLabel(t("about_desc", self.ui_lang))
        self.lbl_about_desc.setObjectName("pageSub")
        self.lbl_about_desc.setWordWrap(True)
        lbl_meta = QLabel(f"MIT License  •  ADLMedia  •  github.com/{GITHUB_REPO}")
        lbl_meta.setObjectName("mutedLabel")
        info_col.addWidget(lbl_name)
        info_col.addWidget(self.lbl_about_desc)
        info_col.addWidget(lbl_meta)

        link_row = QHBoxLayout()
        link_row.setSpacing(8)
        for btn_lbl, url in (
            ("GitHub", f"https://github.com/{GITHUB_REPO}"),
            ("Releases", LATEST_RELEASE_WEB),
            ("Issues / Bug Report", f"https://github.com/{GITHUB_REPO}/issues"),
        ):
            b = QPushButton(btn_lbl)
            b.clicked.connect(lambda _c=False, u=url: QDesktopServices.openUrl(QUrl(u)))
            link_row.addWidget(b)
        link_row.addStretch(1)
        info_col.addLayout(link_row)
        hlay.addLayout(info_col, 1)
        lay.addWidget(hero)

        # --- Card 2: GitHub Update Checker ---
        upd_card = QFrame()
        upd_card.setObjectName("panelCard")
        upd_card.setMaximumWidth(780)
        ulay = QVBoxLayout(upd_card)
        ulay.setContentsMargins(24, 18, 24, 18)
        ulay.setSpacing(10)

        self.lbl_upd_hdr = QLabel(t("upd_hdr", self.ui_lang))
        self.lbl_upd_hdr.setObjectName("sectionTitle")
        ulay.addWidget(self.lbl_upd_hdr)

        self.lbl_upd_status = QLabel(f"FerroCore v{__version__}")
        self.lbl_upd_status.setWordWrap(True)
        ulay.addWidget(self.lbl_upd_status)

        ubtn_row = QHBoxLayout()
        ubtn_row.setSpacing(10)
        self.btn_check_updates = QPushButton(t("upd_btn_check", self.ui_lang))
        self.btn_check_updates.setObjectName("primaryBtn")
        self.btn_check_updates.setFixedWidth(200)
        self.btn_check_updates.clicked.connect(self._on_check_updates)
        ubtn_row.addWidget(self.btn_check_updates)

        self.btn_download_update = QPushButton(t("upd_btn_download", self.ui_lang))
        self.btn_download_update.setVisible(False)
        self.btn_download_update.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl(self._latest_download_url))
        )
        ubtn_row.addWidget(self.btn_download_update)
        ubtn_row.addStretch(1)
        ulay.addLayout(ubtn_row)
        lay.addWidget(upd_card)

        # --- Card 3: System & Environment Diagnostics ---
        diag_card = QFrame()
        diag_card.setObjectName("panelCard")
        diag_card.setMaximumWidth(780)
        dform = QFormLayout(diag_card)
        dform.setContentsMargins(24, 18, 24, 18)
        dform.setSpacing(8)

        self.lbl_diag_ver = QLabel(f"v{__version__}")
        self.lbl_diag_lang = QLabel(f"UI: {self.ui_lang.upper()}  |  Report: {self.report_lang.upper()}")
        self.lbl_diag_norm = QLabel(self.rules.norm_preset)
        self.lbl_diag_db = QLabel(f"SQLite v{self.db.get_schema_version()} — {self.db.db_path}")
        self.lbl_diag_db.setWordWrap(True)

        dform.addRow("Version:", self.lbl_diag_ver)
        dform.addRow("Languages:", self.lbl_diag_lang)
        dform.addRow("Steel Norm:", self.lbl_diag_norm)
        dform.addRow("Database:", self.lbl_diag_db)
        lay.addWidget(diag_card)

        lay.addStretch(1)
        scroll.setWidget(inner)
        outer.addWidget(scroll)
        return page

    # =========================================================================
    # Shared Widget & Table Helpers
    # =========================================================================

    def _build_breakdown_box(
        self,
        parent_lay: QVBoxLayout,
        rows: list[tuple[str, str]],
        *,
        bold_keys: set[str] | None = None,
        key_labels_out: dict[str, QLabel] | None = None,
    ) -> dict[str, QLabel]:
        bbox = QFrame()
        bbox.setObjectName("breakdownBox")
        bform = QFormLayout(bbox)
        bform.setContentsMargins(12, 10, 12, 10)
        bform.setSpacing(6)
        bform.setLabelAlignment(Qt.AlignmentFlag.AlignLeft)
        labels: dict[str, QLabel] = {}
        bkeys = bold_keys or set()
        for key, lbl in rows:
            vl = QLabel(_DASH)
            vl.setAlignment(Qt.AlignmentFlag.AlignRight)
            if key in bkeys:
                f = vl.font()
                f.setBold(True)
                vl.setFont(f)
            labels[key] = vl
            kl = QLabel(lbl)
            kl.setObjectName("mutedLabel")
            if key_labels_out is not None:
                key_labels_out[key] = kl
            bform.addRow(kl, vl)
        parent_lay.addWidget(bbox)
        return labels

    def _configure_table(self, tbl: QTableWidget, widths: list[int]) -> None:
        tbl.setAlternatingRowColors(True)
        tbl.setShowGrid(False)
        tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        tbl.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        tbl.verticalHeader().setVisible(False)
        tbl.verticalHeader().setDefaultSectionSize(34)
        hdr = tbl.horizontalHeader()
        hdr.setHighlightSections(False)
        hdr.setStretchLastSection(False)
        for idx, w in enumerate(widths):
            hdr.setSectionResizeMode(idx, QHeaderView.ResizeMode.Interactive)
            tbl.setColumnWidth(idx, w)

    def _make_item(
        self,
        text: str,
        *,
        align: Qt.AlignmentFlag = Qt.AlignmentFlag.AlignLeft,
        bold: bool = False,
        editable: bool = False,
        muted: bool = False,
        total: bool = False,
        subrow: bool = False,
        warn: bool = False,
        key: Optional[str] = None,
    ) -> QTableWidgetItem:
        t = _theme_tokens(self.is_dark_mode)
        it = QTableWidgetItem(text)
        it.setTextAlignment(align | Qt.AlignmentFlag.AlignVCenter)
        if key is not None:
            it.setData(Qt.ItemDataRole.UserRole, key)

        if bold or total or warn:
            f = QFont()
            f.setBold(True)
            it.setFont(f)

        flags = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if editable:
            flags |= Qt.ItemFlag.ItemIsEditable
        it.setFlags(flags)

        if total:
            it.setBackground(QBrush(QColor(t["total_bg"])))
            it.setForeground(QBrush(QColor(t["total_fg"])))
        elif warn:
            it.setBackground(QBrush(QColor(t["warn_bg"])))
            it.setForeground(QBrush(QColor(t["warn_fg"])))
        elif editable:
            it.setBackground(QBrush(QColor(t["edit_bg"])))
            it.setForeground(QBrush(QColor(t["edit_fg"])))
        elif subrow:
            it.setBackground(QBrush(QColor(t["sub_bg"])))
            it.setForeground(QBrush(QColor(t["sub_fg"])))
        elif muted:
            it.setForeground(QBrush(QColor(t["text_muted"])))
        else:
            it.setForeground(QBrush(QColor(t["text"])))

        return it

    # =========================================================================
    # Data Loading & Full Recalculation
    # =========================================================================

    def load_report_file(self, path: Path) -> None:
        try:
            ds = parse_tmetraj(path)
        except Exception as exc:
            QMessageBox.critical(self, "Rapor Okuma Hatası", f"Rapor okunamadı:\n{exc}")
            return
        self.load_dataset(ds, status_msg=f"Rapor yüklendi: {path.name}")

    def load_dataset(self, dataset: TeklaDataset, *, status_msg: str = "") -> None:
        self.dataset = dataset
        self._selected_main_key = ""
        self._selected_stock_tag = ""
        self._selected_plate_key = ""
        self._selected_gijon_key = ""
        self._selected_cut_key = ""
        self._selected_cost_key = ""
        self._selected_raw_idx = -1
        self._populate_filter_combos()
        self.recalculate_and_refresh()

        if (dataset.metadata.report_mode or "").upper() == "KESIM":
            self.switch_page(4)

        if status_msg:
            self.status_bar.showMessage(status_msg, 8000)

    def _populate_filter_combos(self) -> None:
        self._updating_ui = True
        try:
            mats = sorted({p.material for p in self.dataset.parts if p.material})
            clss = sorted({p.part_class for p in self.dataset.parts if p.part_class})
            phss = sorted({p.phase for p in self.dataset.parts if p.phase})
            profs = sorted({p.profile.strip() for p in self.dataset.parts if p.profile.strip()})

            self.cmb_material.clear()
            self.cmb_material.addItem(t("cmb_all_materials", self.ui_lang), "")
            for m in mats:
                self.cmb_material.addItem(m, m)

            self.cmb_class.clear()
            self.cmb_class.addItem(t("cmb_all_classes", self.ui_lang), "")
            for c in clss:
                self.cmb_class.addItem(f"Class {c}", c)

            self.cmb_phase.clear()
            self.cmb_phase.addItem(t("cmb_all_phases", self.ui_lang), "")
            for ph in phss:
                self.cmb_phase.addItem(f"Phase {ph}" if self.ui_lang != "tr" else f"Faz {ph}", ph)

            self.cmb_cut_profile.clear()
            self.cmb_cut_profile.addItem(t("cmb_all_profiles", self.ui_lang), "")
            for pr in profs:
                self.cmb_cut_profile.addItem(pr, pr)
        finally:
            self._updating_ui = False

    def recalculate_and_refresh(self) -> None:
        self.result = calculate_estimation(
            self.dataset,
            self.rules,
            self.stock_repo,
            self.filters,
            panel_name_map=self.db.load_panel_name_map(),
        )
        if hasattr(self, "btn_restore_excluded"):
            n_ex = len(self.filters.excluded_profiles)
            self.btn_restore_excluded.setVisible(n_ex > 0)
            if n_ex > 0:
                self.btn_restore_excluded.setText(t("btn_restore_excluded", self.ui_lang, n=n_ex))
        self._updating_ui = True
        try:
            self._refresh_sidebar_and_kpis()
            self._refresh_main_table()
            self._refresh_stock_table()
            self._refresh_plates_table()
            self._refresh_fasteners_table()
            self._refresh_cutting_table()
            self._refresh_cost_table()
            self._refresh_raw_table()
            self._sync_main_inspector()
            self._sync_stock_inspector()
            self._sync_plate_inspector()
            self._sync_fastener_inspector()
            self._sync_cut_inspector()
            self._sync_cost_inspector()
            self._sync_raw_inspector()
        finally:
            self._updating_ui = False

    def _refresh_sidebar_and_kpis(self) -> None:
        assert self.result is not None
        meta = self.dataset.metadata
        tot = self.result.totals
        ps = self.result.plate_summary

        lc = self.ui_lang
        proj_name = meta.title2 or meta.project_name or (t("no_project", lc) if not self.dataset.parts else "Tekla Project")
        self.lbl_side_proj.setText(proj_name)
        if meta.title1 and meta.title1 != proj_name:
            self.lbl_side_stage.setText(meta.title1)
            self.lbl_side_stage.setVisible(True)
        else:
            self.lbl_side_stage.setVisible(False)
        ver = meta.tekla_version or "Tekla"
        scope = meta.scope or "REPORT"
        self.lbl_side_meta.setText(f"{ver} • {scope} • {len(self.result.filtered_parts)} {t('piece_unit', lc)}")

        self.kpi_net.set_data(
            f"{fmt_num(tot.project_total_net_kg, 1, lc)} kg",
            t("kpi_net_sub", lc, tons=fmt_num(tot.project_total_net_kg / 1000.0, 2, lc)),
        )
        diff_pct = (
            ((tot.project_total_order_gross_kg - tot.project_total_net_kg) / tot.project_total_net_kg) * 100.0
            if tot.project_total_net_kg > 1e-6
            else 0.0
        )
        self.kpi_gross.set_data(
            f"{fmt_num(tot.project_total_order_gross_kg, 1, lc)} kg",
            t("kpi_gross_sub", lc, pct=f"{diff_pct:+.1f}%"),
        )
        self.kpi_plate.set_data(
            f"{fmt_num(ps.proj_net_kg, 1, lc)} / {fmt_num(ps.order_gross_kg, 1, lc)} kg",
            t("kpi_plate_sub", lc, groups=len(ps.details), pieces=ps.piece_count),
        )
        self.kpi_stock_paint.set_data(
            t("kpi_stock_val", lc, kg=fmt_num(tot.stock_saved_kg, 1, lc)),
            t("kpi_stock_sub", lc, area=fmt_num(tot.total_area_m2, 1, lc)),
        )

    def _order_summary_text(self, row: SteelProfileSummaryRow) -> str:
        lc = self.ui_lang
        if row.commercial_bar_m > 1e-6:
            if row.bar_count == 0:
                return t("order_from_stock", lc)
            bar_lbl = (
                f"{int(row.commercial_bar_m)}m"
                if abs(row.commercial_bar_m - round(row.commercial_bar_m)) < 1e-6
                else f"{row.commercial_bar_m:g}m"
            )
            return f"{row.bar_count} × {bar_lbl} ({fmt_num(row.order_len_m, 1, lc)} m)"
        return f"{fmt_num(row.order_len_m, 1, lc)} m ({t('order_custom', lc)})"

    def _refresh_main_table(self) -> None:
        assert self.result is not None
        rows = self.result.profile_rows + self.result.purlin_rows
        ps = self.result.plate_summary
        tot = self.result.totals

        self.tbl_main.setRowCount(len(rows) + 2)
        selected_row_idx = -1

        lc = self.ui_lang
        for idx, r_obj in enumerate(rows):
            if r_obj.key == self._selected_main_key:
                selected_row_idx = idx
            disp_lbl = r_obj.display_name
            if lc != "tr" and disp_lbl.startswith("Aşık - "):
                disp_lbl = f"{t('cat_purlin', lc)} - {disp_lbl[7:]}"
            self.tbl_main.setItem(idx, 0, self._make_item(disp_lbl, bold=True, key=r_obj.key))
            self.tbl_main.setItem(idx, 1, self._make_item(fmt_num(r_obj.proj_len_m, 1, lc), align=Qt.AlignmentFlag.AlignRight))
            self.tbl_main.setItem(
                idx,
                2,
                self._make_item(fmt_num(r_obj.stock_m, 1, lc), align=Qt.AlignmentFlag.AlignRight, editable=True, key=r_obj.key),
            )
            self.tbl_main.setItem(
                idx, 3, self._make_item(self._order_summary_text(r_obj), align=Qt.AlignmentFlag.AlignCenter)
            )
            self.tbl_main.setItem(idx, 4, self._make_item(fmt_num(r_obj.unit_gross_kg_m, 2, lc), align=Qt.AlignmentFlag.AlignRight, muted=True))
            self.tbl_main.setItem(idx, 5, self._make_item(fmt_num(r_obj.proj_net_kg, 1, lc), align=Qt.AlignmentFlag.AlignRight))
            self.tbl_main.setItem(idx, 6, self._make_item(fmt_num(r_obj.order_gross_kg, 1, lc), align=Qt.AlignmentFlag.AlignRight, bold=True))
            self.tbl_main.setItem(idx, 7, self._make_item(r_obj.material or _DASH, align=Qt.AlignmentFlag.AlignCenter))
            btn_del = QPushButton("✕")
            btn_del.setToolTip(f"{disp_lbl} — {t('insp_exclude', lc).replace('✕  ', '')}")
            btn_del.setFixedSize(26, 24)
            btn_del.setStyleSheet(
                "QPushButton { border: none; padding: 0px; margin: 0px; color: #94A3B8; font-size: 10pt; font-weight: 700; border-radius: 4px; background: transparent; }"
                "QPushButton:hover { color: #DC2626; background-color: #FEE2E2; }"
            )
            btn_del.clicked.connect(
                lambda _c=False, p=r_obj.profile, d=disp_lbl: self._on_exclude_profile(p, d)
            )
            self.tbl_main.setCellWidget(idx, 8, btn_del)

        # Plate Row ("Plaka Kesimleri")
        p_idx = len(rows)
        if ps.key == self._selected_main_key:
            selected_row_idx = p_idx
        self.tbl_main.setItem(p_idx, 0, self._make_item(t("tbl_plate_row", lc), bold=True, key=ps.key))
        self.tbl_main.setItem(p_idx, 1, self._make_item(_DASH, align=Qt.AlignmentFlag.AlignCenter, muted=True))
        self.tbl_main.setItem(
            p_idx,
            2,
            self._make_item(f"{fmt_num(ps.global_stock_kg, 1, lc)} kg", align=Qt.AlignmentFlag.AlignRight, editable=True, key=ps.key),
        )
        self.tbl_main.setItem(p_idx, 3, self._make_item(_DASH, align=Qt.AlignmentFlag.AlignCenter, muted=True))
        self.tbl_main.setItem(p_idx, 4, self._make_item(_DASH, align=Qt.AlignmentFlag.AlignCenter, muted=True))
        self.tbl_main.setItem(p_idx, 5, self._make_item(fmt_num(ps.proj_net_kg, 1, lc), align=Qt.AlignmentFlag.AlignRight))
        self.tbl_main.setItem(p_idx, 6, self._make_item(fmt_num(ps.order_gross_kg, 1, lc), align=Qt.AlignmentFlag.AlignRight, bold=True))
        self.tbl_main.setItem(p_idx, 7, self._make_item(t("tbl_in_details", lc), align=Qt.AlignmentFlag.AlignCenter, muted=True))
        self.tbl_main.setItem(p_idx, 8, self._make_item("", muted=True))

        g_idx = p_idx + 1
        self.tbl_main.setItem(g_idx, 0, self._make_item(t("tbl_grand_total", lc), total=True))
        self.tbl_main.setItem(g_idx, 1, self._make_item(fmt_num(tot.profiles_proj_len_m, 1, lc), align=Qt.AlignmentFlag.AlignRight, total=True))
        self.tbl_main.setItem(g_idx, 2, self._make_item("", total=True))
        self.tbl_main.setItem(
            g_idx,
            3,
            self._make_item(f"{tot.profiles_bar_count} {t('bar_unit', lc)} • {fmt_num(tot.profiles_order_len_m, 1, lc)} m", align=Qt.AlignmentFlag.AlignCenter, total=True),
        )
        self.tbl_main.setItem(g_idx, 4, self._make_item("", total=True))
        self.tbl_main.setItem(g_idx, 5, self._make_item(fmt_num(tot.project_total_net_kg, 1, lc), align=Qt.AlignmentFlag.AlignRight, total=True))
        self.tbl_main.setItem(g_idx, 6, self._make_item(fmt_num(tot.project_total_order_gross_kg, 1, lc), align=Qt.AlignmentFlag.AlignRight, total=True))
        self.tbl_main.setItem(g_idx, 7, self._make_item("", total=True))
        self.tbl_main.setItem(g_idx, 8, self._make_item("", total=True))

        if selected_row_idx < 0 and len(rows) > 0:
            selected_row_idx = 0
            self._selected_main_key = rows[0].key
        if selected_row_idx >= 0:
            self.tbl_main.selectRow(selected_row_idx)

    def _refresh_stock_table(self) -> None:
        assert self.result is not None
        tot = self.result.totals
        self.lbl_stock_savings.setText(
            f"Stoktan Düşülen: {_fmt(tot.stock_saved_m, 1)} m profil  •  Tasarruf: {_fmt(tot.stock_saved_kg, 1)} kg"
        )

        entries: list[tuple[str, str, str, str, str, str, str, str]] = []
        mode = self._stock_filter_mode

        if mode in ("ALL", "PRO"):
            for r in self.result.profile_rows + self.result.purlin_rows:
                entries.append(
                    (
                        "Aşık" if r.group_code == "3_ASIK" else "Profil",
                        r.display_name,
                        f"{_fmt(r.proj_len_m, 1)} m",
                        f"{_fmt(r.stock_m, 1)}",
                        f"{_fmt(r.net_need_m, 1)} m",
                        self._order_summary_text(r),
                        _fmt(r.order_gross_kg, 1),
                        f"M|{r.key}",
                    )
                )
        if mode in ("ALL", "PLT"):
            for d in self.result.plate_summary.details:
                entries.append(
                    (
                        "Plaka",
                        f"{d.thickness_label} ({d.material or '-'})",
                        f"{_fmt(d.scrap_applied_gross_kg, 1)} kg",
                        f"{_fmt(d.stock_kg, 1)}",
                        f"{_fmt(d.order_gross_kg, 1)} kg",
                        _DASH,
                        _fmt(d.order_gross_kg, 1),
                        f"KG|{d.key}",
                    )
                )
        if mode in ("ALL", "GIJ"):
            for g in self.result.gijon_summaries:
                entries.append(
                    (
                        "Gijon",
                        f"{g.profile} Gijon",
                        f"{_fmt(g.proj_len_m, 2)} m",
                        f"{_fmt(g.stock_m, 1)}",
                        f"{_fmt(g.net_need_m, 2)} m",
                        f"{g.bar_count_1m} × {g.bar_length_m:g}m",
                        _fmt(g.order_gross_kg, 1),
                        f"G|{g.key}",
                    )
                )

        self.tbl_stock.setRowCount(len(entries))
        sel_idx = -1
        for idx, (typ, name, need, stk, rem, order_txt, gross, tag) in enumerate(entries):
            if tag == self._selected_stock_tag:
                sel_idx = idx
            self.tbl_stock.setItem(idx, 0, self._make_item(typ, align=Qt.AlignmentFlag.AlignCenter, key=tag))
            self.tbl_stock.setItem(idx, 1, self._make_item(name, bold=True, key=tag))
            self.tbl_stock.setItem(idx, 2, self._make_item(need, align=Qt.AlignmentFlag.AlignRight))
            self.tbl_stock.setItem(idx, 3, self._make_item(stk, align=Qt.AlignmentFlag.AlignRight, editable=True, key=tag))
            self.tbl_stock.setItem(idx, 4, self._make_item(rem, align=Qt.AlignmentFlag.AlignRight))
            self.tbl_stock.setItem(idx, 5, self._make_item(order_txt, align=Qt.AlignmentFlag.AlignCenter))
            self.tbl_stock.setItem(idx, 6, self._make_item(gross, align=Qt.AlignmentFlag.AlignRight, bold=True))

        if sel_idx < 0 and entries:
            sel_idx = 0
            self._selected_stock_tag = entries[0][7]
        if sel_idx >= 0:
            self.tbl_stock.selectRow(sel_idx)

    def _refresh_plates_table(self) -> None:
        assert self.result is not None
        ps = self.result.plate_summary
        self.spn_plate_scrap.setValue(self.rules.extra_plate_scrap_pct)
        self.spn_plate_global_stock.setValue(ps.global_stock_kg)

        details = ps.details
        self.tbl_plates.setRowCount(len(details) + 1)
        sel_idx = -1
        for idx, d in enumerate(details):
            if d.key == self._selected_plate_key:
                sel_idx = idx
            self.tbl_plates.setItem(idx, 0, self._make_item(d.thickness_label, bold=True, key=d.key))
            self.tbl_plates.setItem(idx, 1, self._make_item(str(d.piece_count), align=Qt.AlignmentFlag.AlignRight))
            self.tbl_plates.setItem(idx, 2, self._make_item(_fmt(d.proj_net_kg, 1), align=Qt.AlignmentFlag.AlignRight))
            self.tbl_plates.setItem(idx, 3, self._make_item(_fmt(d.scrap_applied_gross_kg, 1), align=Qt.AlignmentFlag.AlignRight))
            self.tbl_plates.setItem(
                idx,
                4,
                self._make_item(_fmt(d.stock_kg, 1), align=Qt.AlignmentFlag.AlignRight, editable=True, key=d.key),
            )
            self.tbl_plates.setItem(idx, 5, self._make_item(_fmt(d.order_gross_kg, 1), align=Qt.AlignmentFlag.AlignRight, bold=True))
            self.tbl_plates.setItem(idx, 6, self._make_item(d.material or _DASH, align=Qt.AlignmentFlag.AlignCenter))

        t_idx = len(details)
        self.tbl_plates.setItem(t_idx, 0, self._make_item("PLAKA TOPLAMI", total=True))
        self.tbl_plates.setItem(t_idx, 1, self._make_item(str(ps.piece_count), align=Qt.AlignmentFlag.AlignRight, total=True))
        self.tbl_plates.setItem(t_idx, 2, self._make_item(_fmt(ps.proj_net_kg, 1), align=Qt.AlignmentFlag.AlignRight, total=True))
        self.tbl_plates.setItem(t_idx, 3, self._make_item(_fmt(ps.scrap_applied_gross_kg, 1), align=Qt.AlignmentFlag.AlignRight, total=True))
        self.tbl_plates.setItem(t_idx, 4, self._make_item(_fmt(ps.stock_kg, 1), align=Qt.AlignmentFlag.AlignRight, total=True))
        self.tbl_plates.setItem(t_idx, 5, self._make_item(_fmt(ps.order_gross_kg, 1), align=Qt.AlignmentFlag.AlignRight, total=True))
        self.tbl_plates.setItem(t_idx, 6, self._make_item("", total=True))

        if sel_idx < 0 and details:
            sel_idx = 0
            self._selected_plate_key = details[0].key
        if sel_idx >= 0:
            self.tbl_plates.selectRow(sel_idx)

    def _refresh_fasteners_table(self) -> None:
        assert self.result is not None
        cat_tr = {"CIVATA": "Cıvata", "SOMUN": "Somun", "PUL": "Pul"}

        # (typ, name, stk, qty, wt, std, is_edit, is_sub, key)
        self._fastener_view_rows: list[tuple[str, str, str, str, str, str, bool, bool, Optional[str]]] = []
        for f in self.result.fastener_rows:
            std = f.standard or _DASH
            if f.site_workshop:
                std = f"{std} ({f.site_workshop})" if std != _DASH else f.site_workshop
            wt = _fmt(f.weight_kg, 2) if f.weight_kg > 1e-6 else _DASH
            self._fastener_view_rows.append(
                (cat_tr.get(f.category, f.category), f.display_name, _DASH, f"{f.piece_count} Adet", wt, std, False, False, None)
            )

        for nm in self.result.nut_m_rows:
            self._fastener_view_rows.append(
                ("Somun", nm.display_name, _DASH, f"{nm.piece_count} Adet", _fmt(nm.proj_net_kg, 2), nm.material or _DASH, False, False, None)
            )

        cut_map: dict[str, list] = {}
        for cp in self.result.gijon_cut_pieces:
            cut_map.setdefault(cp.profile, []).append(cp)

        for g in self.result.gijon_summaries:
            self._fastener_view_rows.append(
                (
                    "Gijon (1m)",
                    f"{g.profile} Gijon ({g.bar_length_m:g}m Boy)",
                    _fmt(g.stock_m, 1),
                    f"{g.bar_count_1m} Boy ({g.bar_length_m:g}m)",
                    _fmt(g.order_gross_kg, 2),
                    g.material or _DASH,
                    True,
                    False,
                    g.key,
                )
            )
            for cp in cut_map.get(g.profile, []):
                len_txt = (
                    f"{int(cp.cut_length_mm)}"
                    if abs(cp.cut_length_mm - round(cp.cut_length_mm)) < 1e-6
                    else f"{cp.cut_length_mm:g}"
                )
                self._fastener_view_rows.append(
                    (
                        "Kesim",
                        f"   ↳ {cp.profile} Kesim ({len_txt} mm)",
                        _DASH,
                        f"{cp.piece_count} Parça",
                        _fmt(cp.net_kg, 2),
                        cp.material or _DASH,
                        False,
                        True,
                        g.key,
                    )
                )

        self.tbl_fasteners.setRowCount(len(self._fastener_view_rows))
        sel_idx = -1
        for idx, (typ, name, stk, qty, wt, std, is_edit, is_sub, key) in enumerate(self._fastener_view_rows):
            if key and key == self._selected_gijon_key and is_edit:
                sel_idx = idx
            self.tbl_fasteners.setItem(idx, 0, self._make_item(typ, align=Qt.AlignmentFlag.AlignCenter, subrow=is_sub, key=key))
            self.tbl_fasteners.setItem(idx, 1, self._make_item(name, bold=not is_sub, subrow=is_sub, key=key))
            self.tbl_fasteners.setItem(
                idx,
                2,
                self._make_item(
                    stk,
                    align=Qt.AlignmentFlag.AlignRight if is_edit else Qt.AlignmentFlag.AlignCenter,
                    editable=is_edit,
                    muted=not is_edit,
                    subrow=is_sub,
                    key=key,
                ),
            )
            self.tbl_fasteners.setItem(idx, 3, self._make_item(qty, align=Qt.AlignmentFlag.AlignRight, bold=is_edit, subrow=is_sub))
            self.tbl_fasteners.setItem(
                idx,
                4,
                self._make_item(
                    wt,
                    align=Qt.AlignmentFlag.AlignRight if wt != _DASH else Qt.AlignmentFlag.AlignCenter,
                    muted=wt == _DASH,
                    subrow=is_sub,
                ),
            )
            self.tbl_fasteners.setItem(idx, 5, self._make_item(std, align=Qt.AlignmentFlag.AlignCenter, subrow=is_sub))

        if sel_idx < 0 and self.result.gijon_summaries:
            self._selected_gijon_key = self.result.gijon_summaries[0].key
        if self._selected_fastener_row < 0 and self._fastener_view_rows:
            self._selected_fastener_row = sel_idx if sel_idx >= 0 else 0

    def _refresh_cutting_table(self) -> None:
        prof_f = self.cmb_cut_profile.currentData() or ""
        self.cut_result = calculate_cutting_list(
            self.dataset,
            self.rules,
            self.filters,
            exclude_plates=self.chk_cut_no_plates.isChecked(),
            mode=self._cut_mode,
            profile_filter=prof_f,
        )
        cr = self.cut_result
        self.lbl_cut_counts.setText(
            f"{cr.straight_qty} Düz • {cr.angled_qty} Açılı • {_fmt(cr.total_weight_kg, 1)} kg"
        )

        flat_rows: list[tuple[Optional[CuttingListRow], Optional[str], Optional[tuple]]] = []
        for grp in cr.groups:
            for item in grp.rows:
                flat_rows.append((item, None, None))
            flat_rows.append(
                (
                    None,
                    grp.profile,
                    (
                        f"{grp.angled_qty} Açılı / {grp.straight_qty} Düz",
                        grp.total_qty,
                        grp.total_length_mm,
                        grp.total_weight_kg,
                        grp.material,
                    ),
                )
            )

        self.tbl_cut.setRowCount(len(flat_rows))
        sel_idx = -1
        for idx, (item, sub_title, sub_vals) in enumerate(flat_rows):
            if item is not None:
                if item.key == self._selected_cut_key:
                    sel_idx = idx
                self.tbl_cut.setItem(idx, 0, self._make_item(item.part_pos or _DASH, align=Qt.AlignmentFlag.AlignCenter, bold=True, key=item.key))
                self.tbl_cut.setItem(idx, 1, self._make_item(str(item.qty), align=Qt.AlignmentFlag.AlignCenter, bold=True))
                self.tbl_cut.setItem(idx, 2, self._make_item(item.profile, bold=True))
                self.tbl_cut.setItem(idx, 3, self._make_item(_fmt(item.length_mm, 0), align=Qt.AlignmentFlag.AlignRight))
                self.tbl_cut.setItem(
                    idx,
                    4,
                    self._make_item(
                        item.angle_summary,
                        align=Qt.AlignmentFlag.AlignCenter,
                        warn=item.is_angled,
                    ),
                )
                self.tbl_cut.setItem(idx, 5, self._make_item(_fmt(item.unit_weight_kg, 1), align=Qt.AlignmentFlag.AlignRight, muted=True))
                self.tbl_cut.setItem(idx, 6, self._make_item(_fmt(item.total_weight_kg, 1), align=Qt.AlignmentFlag.AlignRight, bold=True))
            else:
                assert sub_title and sub_vals
                split_txt, g_qty, g_len, g_wt, _g_mat = sub_vals
                self.tbl_cut.setItem(idx, 0, self._make_item("Toplam", align=Qt.AlignmentFlag.AlignCenter, total=True))
                self.tbl_cut.setItem(idx, 1, self._make_item(str(g_qty), align=Qt.AlignmentFlag.AlignCenter, total=True))
                self.tbl_cut.setItem(idx, 2, self._make_item(sub_title, total=True))
                self.tbl_cut.setItem(idx, 3, self._make_item(f"{_fmt(g_len, 0)} mm", align=Qt.AlignmentFlag.AlignRight, total=True))
                self.tbl_cut.setItem(idx, 4, self._make_item(split_txt, align=Qt.AlignmentFlag.AlignCenter, total=True))
                self.tbl_cut.setItem(idx, 5, self._make_item("", total=True))
                self.tbl_cut.setItem(idx, 6, self._make_item(_fmt(g_wt, 1), align=Qt.AlignmentFlag.AlignRight, total=True))

        if sel_idx < 0 and flat_rows:
            for idx, (item, _st, _sv) in enumerate(flat_rows):
                if item is not None:
                    sel_idx = idx
                    self._selected_cut_key = item.key
                    break
        if sel_idx >= 0:
            self.tbl_cut.selectRow(sel_idx)

    def _refresh_cost_table(self) -> None:
        assert self.result is not None
        tot = self.result.totals
        curr = self.rules.currency
        self.lbl_paint_steel.setText(f"Profil Boya: {_fmt(tot.steel_area_m2, 1)} m²")
        self.lbl_paint_plate.setText(f"Plaka Boya: {_fmt(tot.plate_area_m2, 1)} m²")
        self.lbl_cost_total.setText(f"Tahmini Tutar: {_fmt(tot.total_estimated_cost, 2)} {curr}")
        self.spn_minsp_price.setSuffix(f" {curr}/kg")
        self.spn_pinsp_price.setSuffix(f" {curr}/kg")
        self.tbl_cost.setHorizontalHeaderLabels(
            [
                "Grup",
                "Kalem / Profil",
                "Boya Alanı (m²)",
                "Sipariş Brüt (kg)",
                f"Birim Fiyat ({curr}/kg)",
                f"Tahmini Tutar ({curr})",
            ]
        )

        self._cost_view_items: list[tuple[str, str, float, float, float, float, str]] = []
        for r in self.result.profile_rows + self.result.purlin_rows:
            grp = "Aşık" if r.group_code == "3_ASIK" else "Profil"
            self._cost_view_items.append((grp, r.display_name, r.area_m2, r.order_gross_kg, r.unit_price, r.total_cost, r.key))
        ps = self.result.plate_summary
        if ps.piece_count > 0:
            self._cost_view_items.append(("Plaka", ps.display_name, ps.area_m2, ps.order_gross_kg, ps.unit_price, ps.total_cost, ps.key))
        for g in self.result.gijon_summaries:
            self._cost_view_items.append(("Gijon", f"{g.profile} Gijon", g.area_m2, g.order_gross_kg, g.unit_price, g.total_cost, g.key))
        for nm in self.result.nut_m_rows:
            self._cost_view_items.append(("Somun", nm.display_name, 0.0, nm.gross_kg, nm.unit_price, nm.total_cost, nm.key))

        self.tbl_cost.setRowCount(len(self._cost_view_items))
        sel_idx = -1
        for idx, (grp, name, area, kg, price, cost, key) in enumerate(self._cost_view_items):
            if key == self._selected_cost_key:
                sel_idx = idx
            self.tbl_cost.setItem(idx, 0, self._make_item(grp, align=Qt.AlignmentFlag.AlignCenter, key=key))
            self.tbl_cost.setItem(idx, 1, self._make_item(name, bold=True, key=key))
            self.tbl_cost.setItem(idx, 2, self._make_item(_fmt(area, 2) if area > 1e-6 else _DASH, align=Qt.AlignmentFlag.AlignRight))
            self.tbl_cost.setItem(idx, 3, self._make_item(_fmt(kg, 1), align=Qt.AlignmentFlag.AlignRight))
            self.tbl_cost.setItem(
                idx, 4, self._make_item(_fmt(price, 2), align=Qt.AlignmentFlag.AlignRight, editable=True, key=key)
            )
            self.tbl_cost.setItem(idx, 5, self._make_item(_fmt(cost, 2), align=Qt.AlignmentFlag.AlignRight, bold=True))

        if sel_idx < 0 and self._cost_view_items:
            sel_idx = 0
            self._selected_cost_key = self._cost_view_items[0][6]
        if sel_idx >= 0:
            self.tbl_cost.selectRow(sel_idx)

    def _refresh_raw_table(self) -> None:
        assert self.result is not None
        parts = self.result.filtered_parts
        self.tbl_raw.setRowCount(len(parts))
        for idx, p in enumerate(parts):
            cat = _CAT_TR.get(classify_part(p, self.rules), "Profil")
            self.tbl_raw.setItem(idx, 0, self._make_item(p.profile, bold=True))
            self.tbl_raw.setItem(idx, 1, self._make_item(cat, align=Qt.AlignmentFlag.AlignCenter))
            self.tbl_raw.setItem(idx, 2, self._make_item(str(p.qty), align=Qt.AlignmentFlag.AlignRight))
            self.tbl_raw.setItem(idx, 3, self._make_item(_fmt(p.length_mm, 0), align=Qt.AlignmentFlag.AlignRight))
            self.tbl_raw.setItem(idx, 4, self._make_item(_fmt(p.weight_net_kg, 2), align=Qt.AlignmentFlag.AlignRight))
            self.tbl_raw.setItem(idx, 5, self._make_item(_fmt(p.weight_gross_kg, 2), align=Qt.AlignmentFlag.AlignRight))
            self.tbl_raw.setItem(idx, 6, self._make_item(p.part_pos or _DASH, align=Qt.AlignmentFlag.AlignCenter))
            self.tbl_raw.setItem(idx, 7, self._make_item(p.assembly_pos or _DASH, align=Qt.AlignmentFlag.AlignCenter))
            self.tbl_raw.setItem(idx, 8, self._make_item(p.material or _DASH, align=Qt.AlignmentFlag.AlignCenter))

        if parts:
            if self._selected_raw_idx < 0 or self._selected_raw_idx >= len(parts):
                self._selected_raw_idx = 0
            self.tbl_raw.selectRow(self._selected_raw_idx)

    # =========================================================================
    # Right Inspector Syncs (ALL 7 Data Pages!)
    # =========================================================================

    def _find_main_item_by_key(self, key: str) -> Optional[SteelProfileSummaryRow | PlateSummary]:
        if not self.result:
            return None
        if key == self.result.plate_summary.key:
            return self.result.plate_summary
        for r in self.result.profile_rows + self.result.purlin_rows:
            if r.key == key:
                return r
        return None

    def _sync_main_inspector(self) -> None:
        lc = self.ui_lang
        obj = self._find_main_item_by_key(self._selected_main_key)
        if obj is None:
            self.lbl_insp_name.setText(t("insp_select_row", lc))
            self.lbl_insp_badge.setText(t("insp_detail", lc))
            self.lbl_insp_meta.setText(f"{t('grade_lbl', lc)}: —")
            self.spn_insp_stock.setEnabled(False)
            self.bar_section.setVisible(False)
            self.pnl_rename_section.setVisible(False)
            self.btn_insp_exclude.setVisible(False)
            for lbl in self.bd_labels.values():
                lbl.setText(_DASH)
            return

        self.spn_insp_stock.setEnabled(True)
        if isinstance(obj, PlateSummary):
            self.pnl_rename_section.setVisible(False)
            self.btn_insp_exclude.setVisible(False)
            self.lbl_insp_name.setText(t("tbl_plate_row", lc))
            self.lbl_insp_badge.setText(t("cat_plate", lc))
            self.lbl_insp_meta.setText(t("kpi_plate_sub", lc, groups=len(obj.details), pieces=obj.piece_count))
            self.spn_insp_stock.setSuffix(" kg")
            self.spn_insp_stock.setValue(obj.global_stock_kg)
            self.btn_q1.setText("+50 kg")
            self.btn_q2.setText("+250 kg")
            self.bar_section.setVisible(False)

            self.bd_labels["need"].setText(_DASH)
            self.bd_labels["stock"].setText(f"{fmt_num(obj.stock_kg, 1, lc)} kg")
            self.bd_labels["net_m"].setText(_DASH)
            self.bd_labels["order"].setText(t("insp_in_plates_tab", lc))
            self.bd_labels["unit"].setText(_DASH)
            self.bd_labels["net_kg"].setText(f"{fmt_num(obj.proj_net_kg, 1, lc)} kg")
            self.bd_labels["gross_kg"].setText(f"{fmt_num(obj.order_gross_kg, 1, lc)} kg")
            self.bd_labels["area"].setText(f"{fmt_num(obj.area_m2, 2, lc)} m²")
        else:
            disp_lbl = obj.display_name
            if lc != "tr" and disp_lbl.startswith("Aşık - "):
                disp_lbl = f"{t('cat_purlin', lc)} - {disp_lbl[7:]}"
            self.lbl_insp_name.setText(disp_lbl)
            self.lbl_insp_badge.setText(t("cat_purlin", lc) if obj.group_code == "3_ASIK" else t("cat_profile", lc))
            self.lbl_insp_meta.setText(f"{t('grade_lbl', lc)}: {obj.material or _DASH}  •  {obj.piece_count} {t('piece_unit', lc)}")
            self.spn_insp_stock.setSuffix(" m")
            self.spn_insp_stock.setValue(obj.stock_m)
            self.btn_q1.setText("+6 m")
            self.btn_q2.setText("+12 m")
            self.bar_section.setVisible(True)
            self.spn_insp_bar.setValue(obj.commercial_bar_m)
            for val, btn in self.bar_pill_btns.items():
                btn.setChecked(abs(obj.commercial_bar_m - val) < 1e-4)

            self.bd_labels["need"].setText(f"{fmt_num(obj.proj_len_m, 2, lc)} m")
            self.bd_labels["stock"].setText(f"-{fmt_num(obj.stock_m, 2, lc)} m")
            self.bd_labels["net_m"].setText(f"{fmt_num(obj.net_need_m, 2, lc)} m")
            self.bd_labels["order"].setText(self._order_summary_text(obj))
            self.bd_labels["unit"].setText(f"{fmt_num(obj.unit_gross_kg_m, 2, lc)} kg/m")
            self.bd_labels["net_kg"].setText(f"{fmt_num(obj.proj_net_kg, 1, lc)} kg")
            self.bd_labels["gross_kg"].setText(f"{fmt_num(obj.order_gross_kg, 1, lc)} kg")
            self.bd_labels["area"].setText(f"{fmt_num(obj.area_m2, 2, lc)} m²")
            is_pnl = obj.profile.strip().upper().startswith("PNL")
            self.pnl_rename_section.setVisible(is_pnl)
            if is_pnl:
                saved_map = self.db.load_panel_name_map()
                cur_pnl_name = saved_map.get(obj.profile, obj.display_name)
                self.ed_insp_panel_name.setText(cur_pnl_name)
            self.btn_insp_exclude.setVisible(True)
            is_pnl = obj.profile.strip().upper().startswith("PNL")
            self.pnl_rename_section.setVisible(is_pnl)
            if is_pnl:
                saved_map = self.db.load_panel_name_map()
                cur_pnl_name = saved_map.get(obj.profile, obj.display_name)
                self.ed_insp_panel_name.setText(cur_pnl_name)
            self.btn_insp_exclude.setVisible(True)

    def _sync_stock_inspector(self) -> None:
        if not self.result or "|" not in self._selected_stock_tag:
            self.lbl_sinsp_name.setText("Kalem Seçin")
            self.spn_sinsp_stock.setEnabled(False)
            self.sinsp_bar_box.setVisible(False)
            for l in self.sbd_labels.values():
                l.setText(_DASH)
            return

        kind, key = self._selected_stock_tag.split("|", 1)
        self.spn_sinsp_stock.setEnabled(True)

        if kind == "M":
            obj = next((r for r in self.result.profile_rows + self.result.purlin_rows if r.key == key), None)
            if obj is None:
                return
            self.lbl_sinsp_name.setText(obj.display_name)
            self.lbl_sinsp_badge.setText("Aşık" if obj.group_code == "3_ASIK" else "Profil")
            self.lbl_sinsp_meta.setText(f"Kalite: {obj.material or _DASH}  •  {obj.piece_count} parça")
            self.spn_sinsp_stock.setSuffix(" m")
            self.spn_sinsp_stock.setValue(obj.stock_m)
            self.btn_sq1.setText("+6 m")
            self.btn_sq2.setText("+12 m")
            self.sinsp_bar_box.setVisible(True)
            self.spn_sinsp_bar.setValue(obj.commercial_bar_m)
            self.sbd_labels["need"].setText(f"{_fmt(obj.proj_len_m, 1)} m")
            self.sbd_labels["stock"].setText(f"-{_fmt(obj.stock_m, 1)} m")
            self.sbd_labels["rem"].setText(f"{_fmt(obj.net_need_m, 1)} m")
            self.sbd_labels["order"].setText(self._order_summary_text(obj))
            self.sbd_labels["gross"].setText(f"{_fmt(obj.order_gross_kg, 1)} kg")
        elif kind == "KG":
            d = next((x for x in self.result.plate_summary.details if x.key == key), None)
            if d is None:
                return
            self.lbl_sinsp_name.setText(d.thickness_label)
            self.lbl_sinsp_badge.setText("Plaka")
            self.lbl_sinsp_meta.setText(f"Kalite: {d.material or _DASH}  •  {d.piece_count} parça")
            self.spn_sinsp_stock.setSuffix(" kg")
            self.spn_sinsp_stock.setValue(d.stock_kg)
            self.btn_sq1.setText("+50 kg")
            self.btn_sq2.setText("+250 kg")
            self.sinsp_bar_box.setVisible(False)
            self.sbd_labels["need"].setText(f"{_fmt(d.scrap_applied_gross_kg, 1)} kg")
            self.sbd_labels["stock"].setText(f"-{_fmt(d.stock_kg, 1)} kg")
            self.sbd_labels["rem"].setText(f"{_fmt(d.order_gross_kg, 1)} kg")
            self.sbd_labels["order"].setText(_DASH)
            self.sbd_labels["gross"].setText(f"{_fmt(d.order_gross_kg, 1)} kg")
        elif kind == "G":
            g = next((x for x in self.result.gijon_summaries if x.key == key), None)
            if g is None:
                return
            self.lbl_sinsp_name.setText(f"{g.profile} Gijon")
            self.lbl_sinsp_badge.setText("Gijon")
            self.lbl_sinsp_meta.setText(f"Kalite: {g.material or _DASH}  •  {g.total_pieces} parça")
            self.spn_sinsp_stock.setSuffix(" m")
            self.spn_sinsp_stock.setValue(g.stock_m)
            self.btn_sq1.setText("+1 m")
            self.btn_sq2.setText("+5 m")
            self.sinsp_bar_box.setVisible(True)
            self.spn_sinsp_bar.setValue(g.bar_length_m)
            self.sbd_labels["need"].setText(f"{_fmt(g.proj_len_m, 2)} m")
            self.sbd_labels["stock"].setText(f"-{_fmt(g.stock_m, 1)} m")
            self.sbd_labels["rem"].setText(f"{_fmt(g.net_need_m, 2)} m")
            self.sbd_labels["order"].setText(f"{g.bar_count_1m} × {g.bar_length_m:g}m")
            self.sbd_labels["gross"].setText(f"{_fmt(g.order_gross_kg, 1)} kg")

    def _sync_plate_inspector(self) -> None:
        if not self.result:
            return
        d: Optional[PlateDetailRow] = next(
            (x for x in self.result.plate_summary.details if x.key == self._selected_plate_key),
            None,
        )
        if d is None:
            self.lbl_pinsp_name.setText("Plaka Yok")
            self.spn_pinsp_stock.setEnabled(False)
            self.spn_pinsp_price.setEnabled(False)
            for l in self.pbd_labels.values():
                l.setText(_DASH)
            return

        self.spn_pinsp_stock.setEnabled(True)
        self.spn_pinsp_price.setEnabled(True)
        self.lbl_pinsp_name.setText(d.thickness_label)
        self.lbl_pinsp_badge.setText(d.material or "Plaka")
        self.lbl_pinsp_meta.setText(f"Kalınlık: {d.thickness_mm:g} mm  •  {d.piece_count} parça")
        self.spn_pinsp_stock.setValue(d.stock_kg)
        self.spn_pinsp_price.setValue(d.unit_price)

        self.pbd_labels["pieces"].setText(f"{d.piece_count} parça")
        self.pbd_labels["net_kg"].setText(f"{_fmt(d.proj_net_kg, 1)} kg")
        self.pbd_labels["raw_gross"].setText(f"{_fmt(d.raw_gross_kg, 1)} kg")
        self.pbd_labels["scrap_gross"].setText(f"{_fmt(d.scrap_applied_gross_kg, 1)} kg")
        self.pbd_labels["stock_kg"].setText(f"-{_fmt(d.stock_kg, 1)} kg")
        self.pbd_labels["order_kg"].setText(f"{_fmt(d.order_gross_kg, 1)} kg")
        self.pbd_labels["area"].setText(f"{_fmt(d.area_m2, 2)} m²")

    def _sync_fastener_inspector(self) -> None:
        if not self.result:
            return
        g: Optional[GijonSummaryRow] = next(
            (x for x in self.result.gijon_summaries if x.key == self._selected_gijon_key),
            None,
        )
        row_idx = self._selected_fastener_row
        if 0 <= row_idx < len(self._fastener_view_rows):
            typ, name, _stk, qty, wt, std, _is_edit, _is_sub, key = self._fastener_view_rows[row_idx]
            if not (key and key.startswith("GIJON|")):
                self.lbl_ginsp_name.setText(name)
                self.lbl_ginsp_badge.setText(typ)
                self.lbl_ginsp_meta.setText(f"Standart / Kalite: {std}")
                self.gijon_edit_box.setVisible(False)
                self.gbd_labels["type"].setText(typ)
                self.gbd_labels["std"].setText(std)
                self.gbd_labels["pieces"].setText(qty)
                self.gbd_labels["len"].setText(_DASH)
                self.gbd_labels["bars"].setText(_DASH)
                self.gbd_labels["net_kg"].setText(f"{wt} kg" if wt != _DASH else _DASH)
                self.gbd_labels["gross_kg"].setText(f"{wt} kg" if wt != _DASH else _DASH)
                return

        if g is None:
            self.lbl_ginsp_name.setText("Bağlantı Yok")
            self.gijon_edit_box.setVisible(False)
            for lbl in self.gbd_labels.values():
                lbl.setText(_DASH)
            return

        self.gijon_edit_box.setVisible(True)
        self.gijon_edit_box.setEnabled(True)
        self.lbl_ginsp_name.setText(f"{g.profile} Gijon")
        self.lbl_ginsp_badge.setText("Gijon")
        self.lbl_ginsp_meta.setText(f"Kalite: {g.material or _DASH}  •  Birim: {_fmt(g.unit_gross_kg_m, 2)} kg/m")
        self.spn_ginsp_stock.setValue(g.stock_m)
        self.spn_ginsp_bar.setValue(g.bar_length_m)

        self.gbd_labels["type"].setText("Gijon (Tij)")
        self.gbd_labels["std"].setText(g.material or _DASH)
        self.gbd_labels["pieces"].setText(f"{g.total_pieces} parça")
        self.gbd_labels["len"].setText(f"{_fmt(g.proj_len_m, 2)} m")
        self.gbd_labels["bars"].setText(f"{g.bar_count_1m} × {g.bar_length_m:g}m ({_fmt(g.order_len_m, 1)} m)")
        self.gbd_labels["net_kg"].setText(f"{_fmt(g.proj_net_kg, 2)} kg")
        self.gbd_labels["gross_kg"].setText(f"{_fmt(g.order_gross_kg, 2)} kg")

    def _sync_cut_inspector(self) -> None:
        if not self.cut_result:
            return
        item: Optional[CuttingListRow] = None
        parent_grp = None
        for grp in self.cut_result.groups:
            for r in grp.rows:
                if r.key == self._selected_cut_key:
                    item = r
                    parent_grp = grp
                    break
            if item is not None:
                break

        if item is None or parent_grp is None:
            self.lbl_cinsp_name.setText("Kesim Seçin")
            self.lbl_cinsp_badge.setText(_DASH)
            self.cut_preview.clear(dark=self.is_dark_mode)
            for l in self.cbd_labels.values():
                l.setText(_DASH)
            for l in self.cgrp_labels.values():
                l.setText(_DASH)
            return

        geom = resolve_profile_geometry(item.profile)
        self.lbl_cinsp_name.setText(item.profile)
        self.lbl_cinsp_badge.setText("AÇILI" if item.is_angled else "DÜZ")
        self.lbl_cinsp_badge.setObjectName("inspWarnBadge" if item.is_angled else "inspBadge")
        self.lbl_cinsp_badge.style().unpolish(self.lbl_cinsp_badge)
        self.lbl_cinsp_badge.style().polish(self.lbl_cinsp_badge)
        self.lbl_cinsp_meta.setText(f"{item.name or 'Parça'}  •  Kesit: {geom.dim_label}")

        self.cut_preview.set_cut_data(
            item.profile,
            item.length_mm,
            item.end1_angle_y,
            item.end1_angle_z,
            item.end2_angle_y,
            item.end2_angle_z,
            dark=self.is_dark_mode,
        )

        self.cbd_labels["pos"].setText(f"{item.part_pos} / {item.assembly_pos}")
        self.cbd_labels["status"].setText(item.angle_summary)
        self.cbd_labels["end1"].setText(_fmt_end_deg(item.end1_angle_y, item.end1_angle_z))
        self.cbd_labels["end2"].setText(_fmt_end_deg(item.end2_angle_y, item.end2_angle_z))
        self.cbd_labels["qty"].setText(f"{item.qty} adet")
        self.cbd_labels["len"].setText(f"{_fmt(item.length_mm, 0)} mm")
        self.cbd_labels["tot_wt"].setText(f"{_fmt(item.total_weight_kg, 1)} kg")

        self.cgrp_labels["g_qty"].setText(f"{parent_grp.total_qty} parça")
        self.cgrp_labels["g_split"].setText(f"{parent_grp.angled_qty} Açılı / {parent_grp.straight_qty} Düz")
        self.cgrp_labels["g_len"].setText(f"{_fmt(parent_grp.total_length_mm / 1000.0, 2)} m")
        self.cgrp_labels["g_wt"].setText(f"{_fmt(parent_grp.total_weight_kg, 1)} kg")

    def _sync_cost_inspector(self) -> None:
        curr = self.rules.currency
        item = next((x for x in self._cost_view_items if x[6] == self._selected_cost_key), None)
        if item is None:
            self.lbl_minsp_name.setText("Kalem Seçin")
            self.spn_minsp_price.setEnabled(False)
            for l in self.mbd_labels.values():
                l.setText(_DASH)
            return

        grp, name, area, kg, price, cost, _key = item
        self.spn_minsp_price.setEnabled(True)
        self.lbl_minsp_name.setText(name)
        self.lbl_minsp_badge.setText(grp)
        self.lbl_minsp_meta.setText(f"Sipariş ağırlığı üzerinden {curr} hesabı")
        self.spn_minsp_price.setValue(price)

        self.mbd_labels["kg"].setText(f"{_fmt(kg, 1)} kg")
        self.mbd_labels["area"].setText(f"{_fmt(area, 2)} m²" if area > 1e-6 else _DASH)
        self.mbd_labels["price"].setText(f"{_fmt(price, 2)} {curr}/kg")
        self.mbd_labels["total"].setText(f"{_fmt(cost, 2)} {curr}")

    def _sync_raw_inspector(self) -> None:
        if not self.result or self._selected_raw_idx < 0 or self._selected_raw_idx >= len(self.result.filtered_parts):
            self.lbl_rinsp_name.setText("Parça Seçin")
            for l in self.rbd_labels.values():
                l.setText(_DASH)
            return

        p: RawPartRecord = self.result.filtered_parts[self._selected_raw_idx]
        cat = _CAT_TR.get(classify_part(p, self.rules), "Profil")
        ang_lbl = format_cut_angle_label(p.end1_angle_y, p.end1_angle_z, p.end2_angle_y, p.end2_angle_z)
        self.lbl_rinsp_name.setText(p.profile)
        self.lbl_rinsp_badge.setText(cat)
        self.lbl_rinsp_meta.setText(f"Adet: {p.qty}  •  Tip: {p.profile_type or _DASH}")

        self.rbd_labels["name"].setText(p.name or _DASH)
        self.rbd_labels["mat"].setText(p.material or _DASH)
        self.rbd_labels["pos"].setText(f"{p.part_pos or '-'} / {p.assembly_pos or '-'}")
        self.rbd_labels["dims"].setText(f"{_fmt(p.length_mm, 0)} × {_fmt(p.width_mm, 0)} mm")
        self.rbd_labels["angle"].setText(ang_lbl)
        self.rbd_labels["net_kg"].setText(f"{_fmt(p.weight_net_kg, 2)} kg")
        self.rbd_labels["gross_kg"].setText(f"{_fmt(p.weight_gross_kg, 2)} kg")
        self.rbd_labels["unit_m"].setText(f"{_fmt(p.weight_m, 2)} kg/m" if p.weight_m > 0.001 else _DASH)
        self.rbd_labels["area"].setText(f"{_fmt(p.area_mm2 / 1_000_000.0, 2)} m²")
        self.rbd_labels["cls_ph"].setText(f"Class {p.part_class or '-'} / Faz {p.phase or '-'}")

    # =========================================================================
    # Event Handlers
    # =========================================================================

    def _on_main_row_selected(self, row: int, _col: int, _pr: int, _pc: int) -> None:
        if self._updating_ui or row < 0:
            return
        it = self.tbl_main.item(row, 0)
        key = it.data(Qt.ItemDataRole.UserRole) if it else None
        if isinstance(key, str) and key:
            self._selected_main_key = key
            self._updating_ui = True
            try:
                self._sync_main_inspector()
            finally:
                self._updating_ui = False

    def _on_main_item_changed(self, item: QTableWidgetItem) -> None:
        if self._updating_ui or item.column() != 2:
            return
        key = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(key, str) or not key:
            return
        val = max(0.0, _parse_num(item.text()))
        if key == "PLT_GLOBAL":
            self.stock_repo.set_stock_kg(key, val)
        else:
            self.stock_repo.set_stock_m(key, val)
        self._selected_main_key = key
        self.recalculate_and_refresh()

    def _on_insp_stock_changed(self, val: float) -> None:
        if self._updating_ui or not self._selected_main_key:
            return
        if self._selected_main_key == "PLT_GLOBAL":
            self.stock_repo.set_stock_kg(self._selected_main_key, max(0.0, val))
        else:
            self.stock_repo.set_stock_m(self._selected_main_key, max(0.0, val))
        self.recalculate_and_refresh()

    def _bump_insp_stock(self, delta: float) -> None:
        if not self._selected_main_key:
            return
        step = (50.0 if delta == 6.0 else 250.0) if self._selected_main_key == "PLT_GLOBAL" else delta
        self.spn_insp_stock.setValue(self.spn_insp_stock.value() + step)

    def _on_insp_bar_pill(self, bar_m: float) -> None:
        if self._updating_ui or not self._selected_main_key or self._selected_main_key == "PLT_GLOBAL":
            return
        self.stock_repo.set_custom_bar_m(self._selected_main_key, bar_m)
        self.recalculate_and_refresh()

    def _on_insp_bar_spin_changed(self, val: float) -> None:
        if self._updating_ui or not self._selected_main_key or self._selected_main_key == "PLT_GLOBAL":
            return
        self.stock_repo.set_custom_bar_m(self._selected_main_key, val)
        self.recalculate_and_refresh()

    def _set_stock_filter(self, mode: str) -> None:
        self._stock_filter_mode = mode
        self._updating_ui = True
        try:
            self._refresh_stock_table()
            self._sync_stock_inspector()
        finally:
            self._updating_ui = False

    def _on_stock_row_selected(self, row: int, _col: int, _pr: int, _pc: int) -> None:
        if self._updating_ui or row < 0:
            return
        it = self.tbl_stock.item(row, 0)
        tag = it.data(Qt.ItemDataRole.UserRole) if it else None
        if isinstance(tag, str) and "|" in tag:
            self._selected_stock_tag = tag
            self._updating_ui = True
            try:
                self._sync_stock_inspector()
            finally:
                self._updating_ui = False

    def _on_stock_table_changed(self, item: QTableWidgetItem) -> None:
        if self._updating_ui or item.column() != 3:
            return
        tag = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(tag, str) or "|" not in tag:
            return
        kind, key = tag.split("|", 1)
        val = max(0.0, _parse_num(item.text()))
        if kind == "KG":
            self.stock_repo.set_stock_kg(key, val)
        else:
            self.stock_repo.set_stock_m(key, val)
        self._selected_stock_tag = tag
        self.recalculate_and_refresh()

    def _on_sinsp_stock_changed(self, val: float) -> None:
        if self._updating_ui or "|" not in self._selected_stock_tag:
            return
        kind, key = self._selected_stock_tag.split("|", 1)
        if kind == "KG":
            self.stock_repo.set_stock_kg(key, max(0.0, val))
        else:
            self.stock_repo.set_stock_m(key, max(0.0, val))
        self.recalculate_and_refresh()

    def _bump_sinsp_stock(self, slot: int) -> None:
        if "|" not in self._selected_stock_tag:
            return
        kind, _ = self._selected_stock_tag.split("|", 1)
        if kind == "KG":
            delta = 50.0 if slot == 1 else 250.0
        elif kind == "G":
            delta = 1.0 if slot == 1 else 5.0
        else:
            delta = 6.0 if slot == 1 else 12.0
        self.spn_sinsp_stock.setValue(self.spn_sinsp_stock.value() + delta)

    def _on_sinsp_bar_changed(self, val: float) -> None:
        if self._updating_ui or "|" not in self._selected_stock_tag:
            return
        kind, key = self._selected_stock_tag.split("|", 1)
        if kind in ("M", "G"):
            self.stock_repo.set_custom_bar_m(key, val if kind == "M" else max(0.1, val))
            self.recalculate_and_refresh()

    def _on_plate_scrap_changed(self, val: float) -> None:
        if self._updating_ui:
            return
        self.rules.extra_plate_scrap_pct = max(0.0, val)
        self.recalculate_and_refresh()

    def _on_plate_global_stock_changed(self, val: float) -> None:
        if self._updating_ui:
            return
        self.stock_repo.set_stock_kg("PLT_GLOBAL", max(0.0, val))
        self.recalculate_and_refresh()

    def _on_plate_row_selected(self, row: int, _col: int, _pr: int, _pc: int) -> None:
        if self._updating_ui or row < 0:
            return
        it = self.tbl_plates.item(row, 0)
        key = it.data(Qt.ItemDataRole.UserRole) if it else None
        if isinstance(key, str) and key:
            self._selected_plate_key = key
            self._updating_ui = True
            try:
                self._sync_plate_inspector()
            finally:
                self._updating_ui = False

    def _on_plate_item_changed(self, item: QTableWidgetItem) -> None:
        if self._updating_ui or item.column() != 4:
            return
        key = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(key, str) or not key:
            return
        self.stock_repo.set_stock_kg(key, max(0.0, _parse_num(item.text())))
        self._selected_plate_key = key
        self.recalculate_and_refresh()

    def _on_pinsp_stock_changed(self, val: float) -> None:
        if self._updating_ui or not self._selected_plate_key:
            return
        self.stock_repo.set_stock_kg(self._selected_plate_key, max(0.0, val))
        self.recalculate_and_refresh()

    def _on_pinsp_price_changed(self, val: float) -> None:
        if self._updating_ui or not self._selected_plate_key:
            return
        self.stock_repo.set_unit_price(self._selected_plate_key, max(0.0, val))
        self.recalculate_and_refresh()

    def _on_fastener_row_selected(self, row: int, _col: int, _pr: int, _pc: int) -> None:
        if self._updating_ui or row < 0:
            return
        self._selected_fastener_row = row
        it = self.tbl_fasteners.item(row, 0)
        key = it.data(Qt.ItemDataRole.UserRole) if it else None
        if isinstance(key, str) and key.startswith("GIJON|"):
            self._selected_gijon_key = key
        self._updating_ui = True
        try:
            self._sync_fastener_inspector()
        finally:
            self._updating_ui = False

    def _on_fastener_item_changed(self, item: QTableWidgetItem) -> None:
        if self._updating_ui or item.column() != 2:
            return
        key = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(key, str) or not key.startswith("GIJON|"):
            return
        self.stock_repo.set_stock_m(key, max(0.0, _parse_num(item.text())))
        self._selected_gijon_key = key
        self._selected_fastener_row = item.row()
        self.recalculate_and_refresh()

    def _on_ginsp_stock_changed(self, val: float) -> None:
        if self._updating_ui or not self._selected_gijon_key:
            return
        self.stock_repo.set_stock_m(self._selected_gijon_key, max(0.0, val))
        self.recalculate_and_refresh()

    def _on_ginsp_bar_changed(self, val: float) -> None:
        if self._updating_ui or not self._selected_gijon_key:
            return
        self.stock_repo.set_custom_bar_m(self._selected_gijon_key, max(0.1, val))
        self.recalculate_and_refresh()

    def _set_cut_mode(self, mode: str) -> None:
        self._cut_mode = mode
        self._refresh_cutting_views()

    def _refresh_cutting_views(self) -> None:
        if self._updating_ui:
            return
        self._updating_ui = True
        try:
            self._refresh_cutting_table()
            self._sync_cut_inspector()
        finally:
            self._updating_ui = False

    def _on_cut_row_selected(self, row: int, _col: int, _pr: int, _pc: int) -> None:
        if self._updating_ui or row < 0:
            return
        it = self.tbl_cut.item(row, 0)
        key = it.data(Qt.ItemDataRole.UserRole) if it else None
        if isinstance(key, str) and key.startswith("CUT|"):
            self._selected_cut_key = key
            self._updating_ui = True
            try:
                self._sync_cut_inspector()
            finally:
                self._updating_ui = False

    def _on_currency_changed(self, curr: str) -> None:
        if self._updating_ui:
            return
        self.rules.currency = curr
        self.recalculate_and_refresh()

    def _on_cost_row_selected(self, row: int, _col: int, _pr: int, _pc: int) -> None:
        if self._updating_ui or row < 0:
            return
        it = self.tbl_cost.item(row, 0)
        key = it.data(Qt.ItemDataRole.UserRole) if it else None
        if isinstance(key, str) and key:
            self._selected_cost_key = key
            self._updating_ui = True
            try:
                self._sync_cost_inspector()
            finally:
                self._updating_ui = False

    def _on_cost_item_changed(self, item: QTableWidgetItem) -> None:
        if self._updating_ui or item.column() != 4:
            return
        key = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(key, str) or not key:
            return
        self.stock_repo.set_unit_price(key, max(0.0, _parse_num(item.text())))
        self._selected_cost_key = key
        self.recalculate_and_refresh()

    def _on_minsp_price_changed(self, val: float) -> None:
        if self._updating_ui or not self._selected_cost_key:
            return
        self.stock_repo.set_unit_price(self._selected_cost_key, max(0.0, val))
        self.recalculate_and_refresh()

    def _on_raw_row_selected(self, row: int, _col: int, _pr: int, _pc: int) -> None:
        if self._updating_ui or row < 0:
            return
        self._selected_raw_idx = row
        self._updating_ui = True
        try:
            self._sync_raw_inspector()
        finally:
            self._updating_ui = False

    def _on_filter_changed(self) -> None:
        if self._updating_ui:
            return
        mat = self.cmb_material.currentData() or ""
        cls = self.cmb_class.currentData() or ""
        phs = self.cmb_phase.currentData() or ""
        self.filters = FilterCriteria(
            search_text=self.txt_search.text(),
            materials={mat} if mat else set(),
            classes={cls} if cls else set(),
            phases={phs} if phs else set(),
            split_by_material=self.chk_split_mat.isChecked(),
        )
        self.recalculate_and_refresh()

    def _on_exclude_profile(self, profile: str, display_name: str = "") -> None:
        prof = (profile or "").strip()
        if not prof:
            return
        self.filters.excluded_profiles.add(prof.upper())
        if self._selected_main_key.startswith(f"PRO|{prof}"):
            self._selected_main_key = ""
        self.recalculate_and_refresh()
        self.status_bar.showMessage(f"'{display_name or prof}' projeden çıkarıldı (Geri Al ile döndürebilirsiniz).", 5000)

    def _on_insp_exclude_selected(self) -> None:
        obj = self._find_main_item_by_key(self._selected_main_key)
        if obj is not None and not isinstance(obj, PlateSummary):
            self._on_exclude_profile(obj.profile, obj.display_name)

    def _on_restore_excluded(self) -> None:
        if not self.filters.excluded_profiles:
            return
        self.filters.excluded_profiles.clear()
        self.recalculate_and_refresh()
        self.status_bar.showMessage("Çıkarılan tüm profiller projeye geri eklendi.", 4000)

    def _on_save_insp_panel_name(self) -> None:
        obj = self._find_main_item_by_key(self._selected_main_key)
        if obj is None or isinstance(obj, PlateSummary):
            return
        if not obj.profile.strip().upper().startswith("PNL"):
            return
        new_name = self.ed_insp_panel_name.text().strip()
        if not new_name:
            return
        self.db.save_panel_name_map({obj.profile: new_name})
        self.recalculate_and_refresh()
        self.status_bar.showMessage(f"Panel ismi kaydedildi ve Panel Listesi ile senkronlandı: {new_name}", 5000)

    def _on_reset_filters(self) -> None:
        self._updating_ui = True
        try:
            self.txt_search.clear()
            self.cmb_material.setCurrentIndex(0)
            self.cmb_class.setCurrentIndex(0)
            self.cmb_phase.setCurrentIndex(0)
            self.chk_split_mat.setChecked(False)
            self.filters = FilterCriteria()
        finally:
            self._updating_ui = False
        self.recalculate_and_refresh()

    def _refresh_branding_previews(self) -> None:
        for lbl, path_str, empty_txt in (
            (self.lbl_logo_preview, self._pending_logo_path, "Logo seçilmedi"),
            (self.lbl_sig_preview, self._pending_sig_path, "İmza seçilmedi"),
        ):
            p = Path(path_str) if path_str else None
            if p and p.exists() and p.is_file():
                pm = QPixmap(str(p))
                if not pm.isNull():
                    lbl.setPixmap(
                        pm.scaled(
                            132,
                            38,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    )
                    lbl.setText("")
                    continue
            lbl.setPixmap(QPixmap())
            lbl.setText(empty_txt)

    def _on_pick_branding_image(self, kind: str) -> None:
        title = "Şirket Logosu Seç" if kind == "logo" else "İmza / Kaşe Görseli Seç"
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            title,
            str(Path.home()),
            "Görsel Dosyaları (*.png *.jpg *.jpeg *.bmp);;Tüm Dosyalar (*.*)",
        )
        if not path_str:
            return
        src = Path(path_str)
        ext = src.suffix.lower() if src.suffix else ".png"
        dst = get_branding_dir() / f"{kind}{ext}"
        try:
            shutil.copy2(src, dst)
            stored = str(dst)
        except Exception:
            stored = str(src)
        if kind == "logo":
            self._pending_logo_path = stored
        else:
            self._pending_sig_path = stored
        self._refresh_branding_previews()

    def _on_clear_branding_image(self, kind: str) -> None:
        if kind == "logo":
            self._pending_logo_path = ""
        else:
            self._pending_sig_path = ""
        self._refresh_branding_previews()

    def _on_save_company_profile(self) -> None:
        self.company_profile = CompanyProfile(
            company_name=self.ed_comp_name.text().strip(),
            address=self.ed_comp_addr.text().strip(),
            phone=self.ed_comp_phone.text().strip(),
            email=self.ed_comp_email.text().strip(),
            website=self.ed_comp_web.text().strip(),
            tax_info=self.ed_comp_tax.text().strip(),
            signatory_name=self.ed_sig_name.text().strip(),
            signatory_title=self.ed_sig_title.text().strip(),
            logo_path=self._pending_logo_path.strip(),
            signature_path=self._pending_sig_path.strip(),
        )
        try:
            self.db.save_company_profile(self.company_profile)
        except Exception as exc:
            QMessageBox.warning(self, "Kayıt Hatası", f"Şirket bilgileri kaydedilemedi:\n{exc}")
            return
        self.status_bar.showMessage("Şirket bilgileri, logo ve imza ayarları kaydedildi.", 5000)

    def _apply_ui_language(self) -> None:
        """Apply current ui_lang across sidebar, header buttons, settings and about page live."""
        lc = self.ui_lang
        self.lbl_brand_sub.setText(t("brand_sub", lc))
        self.btn_side_tekla.setText(t("btn_pull_tekla", lc))
        self.btn_side_open.setText(t("btn_open_report", lc))
        self.btn_side_panel_pdf.setText(t("btn_panel_pdf", lc))
        self.btn_side_cut_pdf.setText(t("btn_cutting_pdf", lc))
        self.btn_side_cut_plan.setText(t("btn_cut_plan", lc))
        self.btn_side_excel.setText(t("btn_excel_export", lc))
        self.btn_clear_stock.setText(t("btn_reset_stock", lc))
        self.btn_theme.setText(t("btn_light_theme", lc) if self.is_dark_mode else t("btn_dark_theme", lc))
        for idx, btn in enumerate(self.nav_buttons):
            label = t(f"nav_{idx}_title", lc)
            sub = t(f"nav_{idx}_sub", lc)
            btn.setText(label)
            self._page_meta[idx] = (label.replace("&&", "&"), sub)
        cur_idx = self.stack.currentIndex()
        title, sub = self._page_meta.get(cur_idx, (APP_NAME, ""))
        self.lbl_page_title.setText(title)
        self.lbl_page_sub.setText(sub)
        if hasattr(self, "lbl_set_lang_hdr"):
            self.lbl_set_lang_hdr.setText(t("set_lang_hdr", lc))
            self.lbl_set_lang_sub.setText(t("set_lang_sub", lc))
            self.btn_save_lang.setText(t("btn_save_lang", lc))
        if hasattr(self, "lbl_about_desc"):
            self.lbl_about_desc.setText(t("about_desc", lc))
            self.lbl_upd_hdr.setText(t("upd_hdr", lc))
            self.btn_check_updates.setText(t("upd_btn_check", lc))
            self.btn_download_update.setText(t("upd_btn_download", lc))
            self.lbl_diag_lang.setText(f"UI: {self.ui_lang.upper()}  |  Report: {self.report_lang.upper()}")
            self.lbl_diag_norm.setText(self.rules.norm_preset)
        if hasattr(self, "txt_search"):
            self.txt_search.setPlaceholderText(t("search_placeholder", lc))
            self.chk_split_mat.setText(t("chk_split_mat", lc))
            self.btn_reset_filter.setText(t("btn_clear_filter", lc))
            self._populate_filter_combos()
        if hasattr(self, "lbl_insp_stock_hdr"):
            self.lbl_insp_stock_hdr.setText(t("insp_stock_hdr", lc))
            self.btn_q0.setText(t("insp_btn_reset", lc))
            self.lbl_insp_bar_hdr.setText(t("insp_bar_hdr", lc))
            self.spn_insp_bar.setSpecialValueText(t("insp_bar_custom", lc))
            if 0.0 in self.bar_pill_btns:
                self.bar_pill_btns[0.0].setText(t("order_custom", lc))
            for k, kl in self.bd_key_labels.items():
                kl.setText(t(f"bd_{k}", lc))
            self.lbl_insp_pnl_hdr.setText(t("insp_pnl_hdr", lc))
            self.ed_insp_panel_name.setPlaceholderText(t("insp_pnl_ph", lc))
            self.btn_insp_pnl_save.setText(t("insp_pnl_save", lc))
        self.kpi_net.lbl_title.setText(t("kpi_net_title", lc))
        self.kpi_gross.lbl_title.setText(t("kpi_gross_title", lc))
        self.kpi_plate.lbl_title.setText(t("kpi_plate_title", lc))
        self.kpi_stock_paint.lbl_title.setText(t("kpi_stock_title", lc))
        self.btn_insp_exclude.setText(t("insp_exclude", lc))
        if lc == "en":
            self.tbl_main.setHorizontalHeaderLabels(
                ["Profile / Material", "Required (m)", "Stock (m)", "Order", "Unit (kg/m)", "Project Net (kg)", "Order Gross (kg)", "Grade", ""]
            )
        elif lc == "de":
            self.tbl_main.setHorizontalHeaderLabels(
                ["Profil / Material", "Bedarf (m)", "Lager (m)", "Bestellung", "Einheit (kg/m)", "Netto (kg)", "Brutto (kg)", "Güte", ""]
            )
        else:
            self.tbl_main.setHorizontalHeaderLabels(
                ["Profil / Malzeme", "Gereken (m)", "Stok (m)", "Sipariş", "Birim (kg/m)", "Proje Net (kg)", "Sipariş Brüt (kg)", "Kalite", ""]
            )

    def _on_apply_language_settings(self) -> None:
        new_ui = self.cmb_ui_lang.currentData() or "tr"
        new_rep = self.cmb_rep_lang.currentData() or new_ui
        new_norm = self.cmb_norm_preset.currentData() or "EN_TR"

        self.ui_lang, self.report_lang = self.db.save_languages(new_ui, new_rep)
        self.rules.norm_preset = new_norm
        if new_norm == "AISC_US":
            self.rules.default_other_bar_m = 6.1
            self.spn_other_bar.setValue(6.1)
        elif self.rules.default_other_bar_m == 6.1:
            self.rules.default_other_bar_m = 6.0
            self.spn_other_bar.setValue(6.0)
        try:
            self.db.save_rules(self.rules)
        except Exception:
            pass

        # Automatically update deployed Tekla .rpt templates to match report_lang!
        rep = install_tekla_integration(register_assoc=True, lang=self.report_lang)
        self._apply_ui_language()
        self.recalculate_and_refresh()
        self.status_bar.showMessage(
            f"UI: {self.ui_lang.upper()} | Report: {self.report_lang.upper()} | Norm: {self.rules.norm_preset} "
            f"(Tekla RPT: {len(rep.templates_deployed)})",
            6000,
        )

    def _on_check_updates(self) -> None:
        if self._update_worker is not None and self._update_worker.isRunning():
            return
        self.btn_check_updates.setEnabled(False)
        self.btn_download_update.setVisible(False)
        self.lbl_upd_status.setText(t("upd_checking", self.ui_lang))
        self._update_worker = _UpdateCheckWorker(__version__, self)
        self._update_worker.finished_check.connect(self._on_update_check_done)
        self._update_worker.start()

    def _on_update_check_done(self, res: UpdateCheckResult) -> None:
        self.btn_check_updates.setEnabled(True)
        if res.error:
            self.lbl_upd_status.setText(t("upd_error", self.ui_lang, err=res.error))
            return
        if res.update_available:
            self._latest_download_url = res.setup_download_url or res.release_url
            self.lbl_upd_status.setText(
                t("upd_available", self.ui_lang, latest=res.latest_version, cur=res.current_version)
            )
            self.btn_download_update.setVisible(True)
        else:
            self.lbl_upd_status.setText(t("upd_up_to_date", self.ui_lang, cur=res.current_version))

    def _on_apply_settings(self) -> None:
        self.rules.commercial_12m_prefixes = [
            x.strip().upper() for x in self.ed_12m.text().split(",") if x.strip()
        ]
        self.rules.default_other_bar_m = self.spn_other_bar.value()
        self.rules.plate_prefixes = [
            x.strip().upper() for x in self.ed_plate_pref.text().split(",") if x.strip()
        ]
        self.rules.gijon_bar_length_m = self.spn_gijon_bar.value()
        self.rules.saw_kerf_mm = self.spn_saw_kerf.value()
        self.rules.min_splice_mm = self.spn_min_splice.value()
        self.rules.unit_gross_source = self.cmb_gross_src.currentData() or "AUTO_CATALOG"
        try:
            self.db.save_rules(self.rules)
        except Exception:
            pass
        self.recalculate_and_refresh()
        self.status_bar.showMessage("Mühendislik kuralları veritabanına kaydedildi ve uygulandı.", 5000)

    def _on_clear_stock(self) -> None:
        self.stock_repo.clear_stock_only()
        self.recalculate_and_refresh()
        self.status_bar.showMessage("Oturumdaki tüm stok girişleri sıfırlandı.", 5000)

    def toggle_theme(self) -> None:
        self.is_dark_mode = not self.is_dark_mode
        try:
            self.db.set_setting("dark_mode", self.is_dark_mode)
        except Exception:
            pass
        app = QApplication.instance()
        if isinstance(app, QApplication):
            apply_theme(app, dark=self.is_dark_mode)
        self.btn_theme.setText("Açık Tema" if self.is_dark_mode else "Koyu Tema")
        self.recalculate_and_refresh()

    def _on_install_tekla_integration(self) -> None:
        rep = install_tekla_integration(register_assoc=True, lang=self.report_lang)
        msg = (
            f"Tekla Integration ({self.report_lang.upper()}).\n\n"
            f"Tekla versions: {', '.join(rep.versions_found) or 'None'}\n"
            f"Templates deployed: {len(rep.templates_deployed)}\n"
            f"Macros deployed: {len(rep.macros_deployed)}"
        )
        if rep.warnings:
            msg += "\n\nWarnings:\n" + "\n".join(rep.warnings[:5])
        QMessageBox.information(self, f"{APP_NAME} — Tekla Integration", msg)

    def _on_open_report(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self,
            f"{APP_NAME} — {t('btn_open_report', self.ui_lang)}",
            str(Path.home()),
            "FerroCore Report (*.tmetraj);;All Files (*.*)",
        )
        if path_str:
            self.load_report_file(Path(path_str))

    def _on_pull_from_tekla(self) -> None:
        dlg = TeklaSessionDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self.status_bar.showMessage(f"Tekla {dlg.selected_version} oturumundan veri çekiliyor...")
        QApplication.processEvents()
        try:
            ds = extract_from_tekla_api(
                version=dlg.selected_version,
                scope=dlg.selected_scope,
                include_part_bolts=dlg.include_part_bolts,
            )
        except Exception as exc:
            QMessageBox.critical(self, "Tekla API Hatası", f"Veri çekilemedi:\n{exc}")
            self.status_bar.clearMessage()
            return
        self.load_dataset(
            ds,
            status_msg=f"Tekla {dlg.selected_version} ({ds.metadata.scope}) yüklendi — {len(ds.parts)} parça.",
        )

    def _safe_slug(self, text: str) -> str:
        slug = (text or "Proje").replace(" ", "_")
        for ch in ("\\", "/", ":", "*", "?", '"', "<", ">", "|"):
            slug = slug.replace(ch, "_")
        return slug

    def _default_export_dir(self) -> Path:
        """Return model's Reports folder if available, else Documents\\FerroCore."""
        model_path = (self.dataset.metadata.model_path or "").strip()
        if model_path:
            mp = Path(model_path)
            if mp.exists() and mp.is_dir():
                rep = mp / "Reports"
                try:
                    rep.mkdir(parents=True, exist_ok=True)
                    return rep
                except OSError:
                    pass
        fallback = Path.home() / "Documents" / "FerroCore"
        fallback.mkdir(parents=True, exist_ok=True)
        return fallback

    def _open_file_os(self, path: Path) -> None:
        try:
            os.startfile(str(path))
        except Exception as exc:
            self.status_bar.showMessage(f"Dosya oluşturuldu ({path}), otomatik açılamadı: {exc}", 8000)

    def _on_export_excel(self) -> None:
        if not self.result:
            return
        proj_slug = self._safe_slug(self.dataset.metadata.title2 or self.dataset.metadata.project_name)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = self._default_export_dir() / f"{proj_slug}_Teklif_Listesi_{stamp}.xlsx"
        try:
            export_estimation_to_xlsx(
                self.dataset,
                self.result,
                self.rules,
                out_path,
                company=self.company_profile,
                lang=self.report_lang,
            )
            self.db.record_export(
                "TEKLIF_EXCEL",
                self.dataset.metadata.title2 or self.dataset.metadata.project_name,
                out_path,
                piece_count=self.result.totals.profiles_piece_count,
                total_weight_kg=self.result.totals.project_total_net_kg,
            )
        except Exception as exc:
            QMessageBox.critical(self, "Excel Oluşturma Hatası", f"Dosya kaydedilemedi:\n{exc}")
            return
        self.status_bar.showMessage(f"Excel teklifi açılıyor: {out_path}", 8000)
        self._open_file_os(out_path)

    def _on_export_cutting_pdf(self) -> None:
        if not self.cut_result:
            self.cut_result = calculate_cutting_list(
                self.dataset,
                self.rules,
                self.filters,
                exclude_plates=self.chk_cut_no_plates.isChecked(),
                mode=self._cut_mode,
                profile_filter=self.cmb_cut_profile.currentData() or "",
            )
        proj_slug = self._safe_slug(self.dataset.metadata.title2 or self.dataset.metadata.project_name)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = self._default_export_dir() / f"{proj_slug}_Kesim_Foyu_{stamp}.pdf"
        try:
            export_cutting_sheet_to_pdf(
                self.dataset,
                self.cut_result,
                out_path,
                company=self.company_profile,
                lang=self.report_lang,
            )
            self.db.record_export(
                "KESIM_PDF_GUI",
                self.dataset.metadata.title2 or self.dataset.metadata.project_name,
                out_path,
                piece_count=self.cut_result.total_qty,
                total_weight_kg=self.cut_result.total_weight_kg,
            )
        except Exception as exc:
            QMessageBox.critical(self, "Kesim Föyü PDF Hatası", f"PDF oluşturulamadı:\n{exc}")
            return
        self.status_bar.showMessage(f"Kesim Föyü PDF açılıyor: {out_path}", 8000)
        self._open_file_os(out_path)

    def _on_export_cut_plan(self) -> None:
        project = self.dataset.metadata.title2 or self.dataset.metadata.project_name
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = self._default_export_dir() / f"{self._safe_slug(project)}_Kesim_Plani_{stamp}.pdf"
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            plan = build_cut_plan(
                self.dataset,
                self.rules,
                self.filters,
                stock=self.stock_repo,
                profile_filter=self.cmb_cut_profile.currentData() or "",
            )
            if plan.groups:
                export_cut_plan_to_pdf(
                    self.dataset, plan, out_path, company=self.company_profile, lang=self.report_lang
                )
        except Exception as exc:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Kesim Planı PDF Hatası", f"PDF oluşturulamadı:\n{exc}")
            return
        QApplication.restoreOverrideCursor()
        if not plan.groups:
            QMessageBox.information(self, "Kesim Planı", "Kesim planına alınacak profil bulunamadı.")
            return
        self.db.record_export(
            "KESIM_PLANI_PDF", project, out_path, piece_count=sum(g.part_count for g in plan.groups)
        )
        self.status_bar.showMessage(f"Kesim Planı PDF açılıyor: {out_path}", 8000)
        self._open_file_os(out_path)

    def _on_export_panel_pdf(self) -> None:
        panels = extract_panel_profiles(self.dataset)
        if not panels:
            QMessageBox.information(
                self,
                "Panel Bulunamadı",
                "Yüklü projede profili 'PNL' ile başlayan herhangi bir panel kaydı bulunamadı.",
            )
            return
        proj_lbl = self.dataset.metadata.title2 or self.dataset.metadata.project_name
        dlg = PanelRenameDialog(
            panels,
            self.db.load_panel_name_map(),
            project_label=proj_lbl,
            lang=self.ui_lang,
            parent=self,
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        rename_map = dlg.get_rename_map()
        try:
            self.db.save_panel_name_map(rename_map)
        except Exception:
            pass
        # Sync renamed panel labels back into Metraj Özeti immediately!
        self.recalculate_and_refresh()
        panel_res = calculate_panel_list(self.dataset, rename_map)
        proj_slug = self._safe_slug(proj_lbl)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_path = self._default_export_dir() / f"{proj_slug}_Panel_Listesi_{stamp}.pdf"
        try:
            export_panel_list_to_pdf(
                self.dataset,
                panel_res,
                out_path,
                company=self.company_profile,
                lang=self.report_lang,
            )
            self.db.record_export(
                "PANEL_PDF_GUI",
                proj_lbl,
                out_path,
                piece_count=panel_res.total_qty,
                total_weight_kg=0.0,
            )
        except Exception as exc:
            QMessageBox.critical(self, "Panel Listesi PDF Hatası", f"PDF oluşturulamadı:\n{exc}")
            return
        self.status_bar.showMessage(f"Panel Listesi PDF açılıyor: {out_path}", 8000)
        self._open_file_os(out_path)
