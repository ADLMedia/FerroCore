"""Opening, saving and updating `.ferro` project files in the main window."""

from __future__ import annotations

import copy
import re
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMenu, QMessageBox

from ferrocore.core.models import FilterCriteria, TeklaDataset
from ferrocore.core.parser import parse_tmetraj
from ferrocore.data.project_file import (
    PROJECT_SUFFIX,
    ProjectData,
    ProjectFileError,
    fill_stock,
    is_handout,
    model_folder,
    read_project,
    same_list,
    write_project,
)
from ferrocore.i18n import fmt_int, t

_AUTOSAVE_MS = 1200
_LINKS = "project_links"


class ProjectFileMixin:
    """Project state of MainWindow. Without a file the window works on one report, as before."""

    def _init_project(self) -> None:
        self.project_path: Path | None = None
        self.project_panel_names: dict[str, str] = {}
        self._saved_text = ""
        self._saved_stamp: tuple[int, int] | None = None
        self._save_error = ""
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.setInterval(_AUTOSAVE_MS)
        self._save_timer.timeout.connect(self._autosave)

    def _tr(self, key: str, **kw) -> str:
        return t(key, self.ui_lang, **kw)

    def _build_project_menu(self) -> QMenu:
        menu = QMenu(self)
        self._project_actions = {
            key: menu.addAction(self._tr(key), slot)
            for key, slot in (
                ("prj_save", self._on_save_project),
                ("prj_save_as", self._on_save_project_as),
                ("prj_copy_no_price", self._on_copy_without_prices),
                ("prj_update", self._on_update_list),
                ("prj_rename", self._on_rename_project),
            )
        }
        menu.aboutToShow.connect(self._sync_project_menu)
        return menu

    def _sync_project_menu(self) -> None:
        for key, action in self._project_actions.items():
            action.setText(self._tr(key))
            action.setEnabled(bool(self.dataset.parts))

    # ------------------------------------------------------------------ state
    def panel_names(self) -> dict[str, str]:
        return self.project_panel_names if self.project_path else self.db.load_panel_name_map()

    def store_panel_names(self, names: dict[str, str]) -> None:
        self.db.save_panel_name_map(names)
        if self.project_path:
            self.project_panel_names.update({k: v for k, v in names.items() if k.strip() and v.strip()})

    def store_rules(self) -> bool:
        """Settings belong to the open project; without one they become this computer's defaults."""
        if self.project_path is None:
            self.db.save_rules(self.rules)
            return False
        return True

    def _collect(self) -> ProjectData:
        used = {p.profile.strip() for p in self.dataset.parts}
        return ProjectData(
            dataset=self.dataset,
            rules=self.rules,
            stock=self.stock_repo.all_entries(),
            excluded_profiles=sorted(self.filters.excluded_profiles),
            panel_names={k: v for k, v in self.panel_names().items() if k in used or self.project_path},
            split_by_material=self.filters.split_by_material,
        )

    def _has_entries(self) -> bool:
        """Something typed in for the current report that is not in any file yet."""
        entries = self.stock_repo.all_entries().values()
        return bool(self.filters.excluded_profiles) or any(
            e.stock_m or e.stock_kg or e.unit_price or e.custom_bar_m is not None for e in entries
        )

    def _stamp(self, path: Path) -> tuple[int, int] | None:
        try:
            st = path.stat()
            return st.st_mtime_ns, st.st_size
        except OSError:
            return None

    def _show_project(self, project: ProjectData, path: Path | None, status: str) -> None:
        self._save_timer.stop()
        self.project_path = path
        self.project_panel_names = dict(project.panel_names) if path else {}
        self.rules = project.rules
        self._save_error = ""
        fill_stock(self.stock_repo, project.stock)
        self._sync_rule_widgets()
        self._show_dataset(
            project.dataset, set(project.excluded_profiles), status, split_by_material=project.split_by_material
        )

    # ------------------------------------------------------------------ saving
    def schedule_save(self) -> None:
        if self.project_path is not None:
            self._save_timer.start()
        self._refresh_project_label()

    def _refresh_project_label(self) -> None:
        if self.project_path is None:
            self.lbl_side_file.setText(self._tr("prj_unsaved") if self.dataset.parts else "")
        else:
            state = "prj_state_error" if self._save_error else (
                "prj_state_saving" if self._save_timer.isActive() else "prj_state_saved")
            self.lbl_side_file.setText(f"{self.project_path.name} • {self._tr(state)}")
            self.lbl_side_file.setToolTip(self._save_error or str(self.project_path))
        self.lbl_side_file.setVisible(bool(self.lbl_side_file.text()))

    def _autosave(self) -> None:
        self._flush()

    def _write(self, path: Path, project: ProjectData, *, handout: bool = False) -> bool:
        try:
            write_project(path, project, handout=handout)
        except OSError as exc:
            self._save_error = str(exc)
            return False
        self._save_error = ""
        return True

    def _flush(self) -> bool:
        """Save pending changes of the open project. False: they are not on disk."""
        self._save_timer.stop()
        path = self.project_path
        if path is None:
            return True
        project = self._collect()
        text = project.to_json()
        ok = True
        if text != self._saved_text:
            if self._changed_outside(path):
                answer = self._resolve_conflict(path)
                if answer == "done":
                    return True
                if answer == "open":
                    self._save_error = self._tr("prj_conflict", name=path.name)
                    self._refresh_project_label()
                    return False
            ok = self._write(path, project)
            if ok:
                self._saved_text, self._saved_stamp = text, self._stamp(path)
            else:
                self.status_bar.showMessage(self._tr("prj_save_failed", err=self._save_error), 10000)
        self._refresh_project_label()
        return ok

    def _changed_outside(self, path: Path) -> bool:
        now = self._stamp(path)
        if now is None or now == self._saved_stamp:
            return False
        try:  # sync clients may touch the date without changing the content
            return read_project(path).to_json() != self._saved_text
        except (ProjectFileError, OSError):
            return True

    def _resolve_conflict(self, path: Path) -> str:
        """'overwrite', 'done' (nothing left to save) or 'open' (still undecided)."""
        box = QMessageBox(QMessageBox.Icon.Warning, self._tr("prj_conflict_title"),
                          self._tr("prj_conflict", name=path.name), parent=self)
        mine_as = box.addButton(self._tr("prj_conflict_save_as"), QMessageBox.ButtonRole.AcceptRole)
        theirs = box.addButton(self._tr("prj_conflict_theirs"), QMessageBox.ButtonRole.DestructiveRole)
        mine = box.addButton(self._tr("prj_conflict_mine"), QMessageBox.ButtonRole.DestructiveRole)
        box.setDefaultButton(mine_as)
        box.exec()
        clicked = box.clickedButton()
        if clicked is mine:
            return "overwrite"
        if clicked is theirs:
            return "done" if self._open_project(path) else "open"
        if clicked is not mine_as:
            return "open"
        target = self._ask_path(suffix=" (2)")
        if target is None or target.resolve() == path.resolve():
            return "open"
        return "done" if self._save_to(target) else "open"

    def _ask_path(self, folder: Path | None = None, suffix: str = "") -> Path | None:
        meta = self.dataset.metadata
        name = self.project_path.stem if self.project_path else (meta.title2 or meta.project_name or "Proje")
        name = re.sub(r'[\\/:*?"<>|]+', "_", name).strip(" .") or "Proje"
        if folder is None:
            model = Path(meta.model_path) if meta.model_path else None
            if self.project_path:
                folder = self.project_path.parent
            elif model and model.is_dir():
                folder = model
            else:
                folder = Path.home() / "Documents" / "FerroCore"
                folder.mkdir(parents=True, exist_ok=True)
        chosen, _ = QFileDialog.getSaveFileName(
            self, self._tr("prj_save_as"), str(folder / f"{name}{suffix}{PROJECT_SUFFIX}"),
            f"FerroCore (*{PROJECT_SUFFIX})",
        )
        if not chosen:
            return None
        path = Path(chosen)
        return path if path.suffix.lower() == PROJECT_SUFFIX else path.with_name(path.name + PROJECT_SUFFIX)

    def _save_to(self, path: Path) -> bool:
        project = self._collect()
        if not self._write(path, project):
            QMessageBox.critical(self, self._tr("prj_menu"), self._tr("prj_save_failed", err=self._save_error))
            self._save_error = ""
            return False
        self._save_timer.stop()
        self.project_path = path
        self.project_panel_names = dict(project.panel_names)
        self._saved_text, self._saved_stamp = project.to_json(), self._stamp(path)
        self._link(path)
        self._refresh_project_label()
        self.status_bar.showMessage(self._tr("prj_saved", path=path), 6000)
        return True

    def _on_save_project(self) -> bool:
        if self.project_path is not None:
            if self._flush():
                self.status_bar.showMessage(self._tr("prj_saved", path=self.project_path), 6000)
                return True
            return False
        return self._on_save_project_as()

    def _on_save_project_as(self) -> bool:
        path = self._ask_path()
        return bool(path) and self._save_to(path)

    def _on_copy_without_prices(self) -> None:
        path = self._ask_path(suffix=f" - {self._tr('prj_no_price_suffix')}")
        if path is None:
            return
        if self.project_path is not None and path.resolve() == self.project_path.resolve():
            QMessageBox.warning(self, self._tr("prj_menu"), self._tr("prj_copy_same"))
            return
        if self._write(path, self._collect().without_prices(), handout=True):
            self.status_bar.showMessage(self._tr("prj_saved", path=path), 6000)
        else:
            QMessageBox.critical(self, self._tr("prj_menu"), self._tr("prj_save_failed", err=self._save_error))
            self._save_error = ""

    def _on_rename_project(self) -> None:
        meta = self.dataset.metadata
        name, ok = QInputDialog.getText(
            self, self._tr("prj_rename"), self._tr("prj_rename_lbl"), text=meta.title2 or meta.project_name
        )
        if ok and name.strip():
            meta.title2 = meta.project_name = name.strip()
            self.recalculate_and_refresh()

    # ------------------------------------------------------------------ leaving the current job
    def _leave_current(self) -> bool:
        """Make sure nothing entered is lost. False: the user wants to stay."""
        if self.project_path is not None:
            if self._flush():
                return True
            answer = QMessageBox.warning(
                self, self._tr("prj_menu"), self._tr("prj_leave_failed", err=self._save_error),
                QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel,
            )
            return answer == QMessageBox.StandardButton.Discard
        if not self.dataset.parts or not self._has_entries():
            return True
        box = QMessageBox(QMessageBox.Icon.Question, self._tr("prj_menu"), self._tr("prj_ask_save"), parent=self)
        save = box.addButton(self._tr("prj_save"), QMessageBox.ButtonRole.AcceptRole)
        drop = box.addButton(self._tr("prj_dont_save"), QMessageBox.ButtonRole.DestructiveRole)
        box.addButton(self._tr("prj_cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(save)
        box.exec()
        if box.clickedButton() is save:
            return self._on_save_project_as()
        return box.clickedButton() is drop

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self._leave_current():
            event.accept()
        else:
            event.ignore()

    # ------------------------------------------------------------------ opening
    def load_file(self, path: Path) -> None:
        if path.suffix.lower() == PROJECT_SUFFIX:
            if self._leave_current():
                self._open_project(path)
        else:
            self.load_report_file(path)

    def _read(self, path: Path) -> ProjectData | None:
        try:
            return read_project(path)
        except (ProjectFileError, OSError) as exc:
            msg = self._tr(f"prj_err_{exc.code}") if isinstance(exc, ProjectFileError) else str(exc)
            QMessageBox.critical(self, self._tr("prj_menu"), f"{path.name}\n\n{msg}")
            return None

    def _open_project(self, path: Path, incoming: TeklaDataset | None = None) -> bool:
        stamp = self._stamp(path)
        project = self._read(path)
        if project is None:
            return False
        saved = project.to_json()
        if incoming is not None:
            self._replace_list(project, incoming)
        elif self._is_model(path.parent):
            project.dataset.metadata.model_path = str(path.parent)
        self._saved_text, self._saved_stamp = saved, stamp
        self._show_project(project, path, self._tr("prj_updated" if incoming else "prj_opened", name=path.name))
        self._saved_text = saved
        self._link(path)
        self.schedule_save() if incoming else self._refresh_project_label()
        return True

    @staticmethod
    def _is_model(folder: Path) -> bool:
        try:
            return any(folder.glob("*.db1"))
        except OSError:
            return False

    @staticmethod
    def _replace_list(project: ProjectData, incoming: TeklaDataset) -> None:
        """New parts, same job: the project keeps its own name even if the report's title differs."""
        old = project.dataset.metadata
        new = copy.deepcopy(incoming)
        new.metadata.title2, new.metadata.project_name = old.title2, old.project_name
        new.metadata.project_number = old.project_number
        project.dataset = new

    def load_report_file(self, path: Path) -> None:
        try:
            ds = parse_tmetraj(path)
        except Exception as exc:
            QMessageBox.critical(self, "Rapor Okuma Hatası", f"Rapor okunamadı:\n{exc}")
            return
        if not ds.metadata.model_path:
            ds.metadata.model_path = str(model_folder(path) or "")
        self.load_report(ds, f"Rapor yüklendi: {path.name}")

    def load_report(self, ds: TeklaDataset, status: str) -> None:
        """Data coming from Tekla: goes into the model's project file if there is one."""
        if not self._leave_current():
            return
        path = self._find_project(ds.metadata.model_path)
        project = self._read(path) if path else None
        if path is None or project is None:
            self.load_dataset(ds, status_msg=status)
        elif same_list(project.dataset, ds):
            self._open_project(path)
        else:
            answer = self._ask_update(path, project.dataset, ds)
            if answer == "update":
                self._open_project(path, ds)
            elif answer == "separate":
                self.load_dataset(ds, status_msg=status)

    def _describe(self, ds: TeklaDataset) -> str:
        return self._tr(
            "prj_list_info",
            n=fmt_int(sum(p.qty for p in ds.parts), self.ui_lang),
            kg=fmt_int(sum(p.weight_net_kg for p in ds.parts), self.ui_lang),
            stage=ds.metadata.title1 or "-",
        )

    def _ask_update(self, path: Path, old: TeklaDataset, new: TeklaDataset) -> str:
        box = QMessageBox(
            QMessageBox.Icon.Question, self._tr("prj_menu"),
            self._tr("prj_ask_update", name=path.name, old=self._describe(old), new=self._describe(new)), parent=self,
        )
        update = box.addButton(self._tr("prj_btn_update"), QMessageBox.ButtonRole.AcceptRole)
        separate = box.addButton(self._tr("prj_btn_separate"), QMessageBox.ButtonRole.DestructiveRole)
        box.addButton(self._tr("prj_cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(update)
        box.exec()
        return {update: "update", separate: "separate"}.get(box.clickedButton(), "")

    def _on_update_list(self) -> None:
        """Put another report into the open project, e.g. from the next revision's model folder."""
        start = self.dataset.metadata.model_path or str(Path.home())
        chosen, _ = QFileDialog.getOpenFileName(
            self, self._tr("prj_update"), start, "FerroCore Report (*.tmetraj)")
        if not chosen:
            return
        try:
            ds = parse_tmetraj(chosen)
        except Exception as exc:
            QMessageBox.critical(self, "Rapor Okuma Hatası", f"Rapor okunamadı:\n{exc}")
            return
        if not ds.metadata.model_path:
            ds.metadata.model_path = str(model_folder(Path(chosen)) or "")
        self.apply_list(ds)

    def apply_list(self, ds: TeklaDataset) -> None:
        if not self._flush():
            return
        project = self._collect()
        new_home = Path(ds.metadata.model_path) if ds.metadata.model_path else None
        target = self.project_path
        if target is not None and new_home is not None and not self._belongs(target, new_home):
            # Another revision: the old project file stays as it was
            target = self._ask_path(new_home)
            if target is None:
                return
        self._replace_list(project, ds)
        same_file = target is not None and target == self.project_path
        text, stamp = self._saved_text, self._saved_stamp
        self._show_project(project, target if same_file else None, self._tr("prj_updated", name=target.name if target else ""))
        if same_file:
            self._saved_text, self._saved_stamp = text, stamp
            self.schedule_save()
        elif target is not None:
            self.project_panel_names = dict(project.panel_names)
            self.project_path = target
            if not self._save_to(target):
                self.project_path = None
                self._refresh_project_label()

    # ------------------------------------------------------------------ which project belongs to a model
    @staticmethod
    def _model_key(folder: str | Path) -> str:
        return str(Path(folder).resolve()).casefold()

    def _links(self) -> dict[str, str]:
        links = self.db.get_setting(_LINKS, {})
        return links if isinstance(links, dict) else {}

    def _link(self, path: Path) -> None:
        """Remember a project stored outside its model folder (this computer only)."""
        model = self.dataset.metadata.model_path
        if model:
            links = self._links()
            links[self._model_key(model)] = str(path.resolve())
            self.db.set_setting(_LINKS, links)

    def _belongs(self, project: Path, model: Path) -> bool:
        return (
            self._model_key(project.parent) == self._model_key(model)
            or self._links().get(self._model_key(model), "") == str(project.resolve())
        )

    def _find_project(self, model: str) -> Path | None:
        if not model:
            return None
        linked = self._links().get(self._model_key(model))
        if linked and Path(linked).is_file():
            return Path(linked)
        try:
            found = [p for p in Path(model).glob(f"*{PROJECT_SUFFIX}") if p.is_file()]
            found.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            return next((p for p in found if not is_handout(p)), None)
        except OSError:
            return None

    # ------------------------------------------------------------------ plain report
    def load_dataset(self, dataset: TeklaDataset, *, status_msg: str = "") -> None:
        """Show a report without a project file; entries of the previous job are cleared."""
        self._show_project(ProjectData(dataset=dataset, rules=self.db.load_rules()), None, status_msg)
        self._refresh_project_label()

    def _reset_filters_keep_excluded(self) -> FilterCriteria:
        return FilterCriteria(excluded_profiles=set(self.filters.excluded_profiles))
