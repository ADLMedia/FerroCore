"""Compact dialog for renaming Tekla PNL* profiles before generating Panel List PDF."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)

from ferrocore.i18n import fmt_int, normalize_lang, t


def _fmt_num(val: float, decimals: int = 2) -> str:
    s = f"{val:,.{decimals}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


class PanelRenameDialog(QDialog):
    """Prompt the user for clean supplier-facing names for each detected PNL* profile."""

    def __init__(
        self,
        panel_profiles: list[tuple[str, int, float]],
        saved_map: dict[str, str] | None = None,
        *,
        project_label: str = "",
        lang: str = "tr",
        parent=None,
    ) -> None:
        super().__init__(parent)
        lc = normalize_lang(lang)
        self.setWindowTitle(t("panel_dlg_title", lc))
        self.setMinimumSize(680, 380)
        self.resize(740, min(560, 220 + len(panel_profiles) * 44))

        self._profiles = list(panel_profiles)
        self._saved_map = {k.upper(): v for k, v in (saved_map or {}).items()}
        self._edits: list[tuple[str, QLineEdit]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        lbl_title = QLabel(t("panel_dlg_hdr", lc))
        lbl_title.setObjectName("pageTitle")
        root.addWidget(lbl_title)

        sub_txt = (
            f"{t('pdf_project', lc)}: {project_label}  •  " if project_label else ""
        ) + t("panel_dlg_sub", lc, count=len(self._profiles))
        lbl_sub = QLabel(sub_txt)
        lbl_sub.setObjectName("pageSub")
        lbl_sub.setWordWrap(True)
        root.addWidget(lbl_sub)

        tbl = QTableWidget(len(self._profiles), 3)
        tbl.setHorizontalHeaderLabels([t("panel_dlg_c0", lc), t("panel_dlg_c1", lc), t("panel_dlg_c2", lc)])
        tbl.verticalHeader().setVisible(False)
        tbl.verticalHeader().setDefaultSectionSize(38)
        tbl.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        tbl.setShowGrid(False)
        hdr = tbl.horizontalHeader()
        hdr.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        hdr.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)

        for row_idx, (prof, qty, tot_m) in enumerate(self._profiles):
            it_prof = QTableWidgetItem(prof)
            it_prof.setFlags(Qt.ItemFlag.ItemIsEnabled)
            f = it_prof.font()
            f.setBold(True)
            it_prof.setFont(f)
            tbl.setItem(row_idx, 0, it_prof)

            tot_mm = int(round(tot_m * 1000.0))
            it_qty = QTableWidgetItem(f"{qty} {t('pdf_pcs', lc)}  •  {fmt_int(tot_mm, lc)} mm")
            it_qty.setFlags(Qt.ItemFlag.ItemIsEnabled)
            it_qty.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            tbl.setItem(row_idx, 1, it_qty)

            default_name = self._saved_map.get(prof.upper(), prof)
            ed = QLineEdit(default_name)
            ed.setPlaceholderText(f"Örn: 40mm Çatı Paneli RAL9002 ({prof})")
            ed.setClearButtonEnabled(True)
            tbl.setCellWidget(row_idx, 2, ed)
            self._edits.append((prof, ed))

        root.addWidget(tbl, 1)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFrameShadow(QFrame.Shadow.Sunken)
        root.addWidget(sep)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)

        btn_cancel = QPushButton(t("btn_cancel", lc))
        btn_cancel.setFixedWidth(105)
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_cancel)

        btn_ok = QPushButton(t("btn_create_pdf", lc))
        btn_ok.setObjectName("primaryBtn")
        btn_ok.setDefault(True)
        btn_ok.setFixedWidth(145)
        btn_ok.clicked.connect(self.accept)
        btn_row.addWidget(btn_ok)

        root.addLayout(btn_row)

        if self._edits:
            self._edits[0][1].setFocus()
            self._edits[0][1].selectAll()

    def get_rename_map(self) -> dict[str, str]:
        """Return mapping {original_pnl_profile: custom_name}."""
        out: dict[str, str] = {}
        for orig, ed in self._edits:
            val = ed.text().strip()
            out[orig] = val if val else orig
        return out
