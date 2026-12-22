"""`.ferro` project files: content, safety of the user's entries, and the window workflow."""

from __future__ import annotations

import gzip
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
SRC = Path(__file__).resolve().parent.parent / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from PySide6.QtWidgets import QApplication

from ferrocore.core.parser import create_sample_dataset, write_tmetraj
from ferrocore.data.database import FerroCoreDatabase
from ferrocore.data.project_file import ProjectData, ProjectFileError, is_handout, read_project, write_project
from ferrocore.data.stock_repository import StockEntry
from ferrocore.ui.main_window import MainWindow

APP = QApplication.instance() or QApplication([])


class ProjectWindowTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name).resolve()  # CI hands out 8.3 short paths
        self.db = FerroCoreDatabase(self.dir / "a.db")
        self.model = self.make_model("Is REV-1")
        # Any dialog a test does not expect must fail it instead of blocking
        for name in ("exec", "critical", "warning", "information", "question"):
            p = mock.patch(f"ferrocore.ui.project_mixin.QMessageBox.{name}", side_effect=AssertionError(name))
            p.start()
            self.addCleanup(p.stop)

    def make_model(self, name: str, drop: int = 0, title: str = "") -> Path:
        model = self.dir / name
        (model / "Reports").mkdir(parents=True)
        (model / "m.db1").write_bytes(b"x")
        self.report(model, drop, title)
        return model

    @staticmethod
    def report(model: Path, drop: int = 0, title: str = "") -> Path:
        ds = create_sample_dataset()
        ds.metadata.model_path = ""
        ds.parts = ds.parts[drop:]
        if title:
            ds.metadata.title2 = ds.metadata.project_name = title
        out = model / "Reports" / "Teklif_Listesi.tmetraj"
        write_tmetraj(ds, out)
        return out

    def window(self, file: Path | None = None, db: FerroCoreDatabase | None = None) -> MainWindow:
        return MainWindow(initial_file=file, db=db or self.db)

    def fill(self, win: MainWindow) -> None:
        win.stock_repo.set_stock_m("PRO|HEA300", 12.0)
        win.stock_repo.set_unit_price("PRO|HEA300", 31.5)
        win.stock_repo.set_custom_bar_m("PRO|IPE240", 15.0)
        win.stock_repo.set_stock_kg("PLT_GLOBAL", 40.0)
        win.filters.excluded_profiles.add("UPN160")
        win.recalculate_and_refresh()

    def saved(self) -> tuple[MainWindow, Path]:
        win = self.window(self.model / "Reports" / "Teklif_Listesi.tmetraj")
        self.fill(win)
        path = self.model / "Is.ferro"
        self.assertTrue(win._save_to(path))
        return win, path

    def answer(self, key: str):
        """Click the button carrying this text."""
        from ferrocore.i18n import t

        def run(box):
            btn = next(b for b in box.buttons() if b.text() == t(key, "tr"))
            box.clickedButton = lambda: btn
            return 0

        return mock.patch("ferrocore.ui.project_mixin.QMessageBox.exec", new=run)

    def test_colleague_sees_the_same_numbers(self) -> None:
        win, path = self.saved()
        win.rules.default_other_bar_m = 12.0
        win.store_rules()
        win.recalculate_and_refresh()
        self.assertTrue(win._flush())
        other_db = FerroCoreDatabase(self.dir / "colleague.db")
        copy = self.dir / "mail" / "Is.ferro"
        copy.parent.mkdir()
        copy.write_bytes(path.read_bytes())
        other = self.window(copy, other_db)
        self.assertEqual(other.result.totals, win.result.totals)
        self.assertEqual(other.result.profile_rows, win.result.profile_rows)
        self.assertGreater(other.result.totals.total_estimated_cost, 0)
        self.assertEqual(other.filters.excluded_profiles, {"UPN160"})
        self.assertNotEqual(other_db.load_rules().default_other_bar_m, 12.0)  # their own defaults stay
        before = copy.read_bytes()
        self.assertTrue(other._flush())
        self.assertEqual(copy.read_bytes(), before)  # looking at it does not rewrite it

    def test_no_local_paths_in_file(self) -> None:
        _, path = self.saved()
        text = gzip.decompress(path.read_bytes()).decode("utf-8")
        self.assertNotIn(str(self.dir.name), text)
        self.assertNotIn("model_path", text)

    def test_next_report_does_not_inherit_entries(self) -> None:
        win, _ = self.saved()
        win.load_report_file(self.make_model("Baska") / "Reports" / "Teklif_Listesi.tmetraj")
        self.assertIsNone(win.project_path)
        self.assertFalse(win._has_entries())
        self.assertEqual(win.stock_repo.get_entry("PRO|HEA300").unit_price, 0.0)

    def test_unsaved_entries_are_asked_about(self) -> None:
        win = self.window(self.model / "Reports" / "Teklif_Listesi.tmetraj")
        self.fill(win)
        other = self.make_model("Baska") / "Reports" / "Teklif_Listesi.tmetraj"
        with self.answer("prj_cancel"):
            win.load_report_file(other)
        self.assertEqual(win.stock_repo.get_entry("PRO|HEA300").stock_m, 12.0)
        with self.answer("prj_dont_save"):
            win.load_report_file(other)
        self.assertFalse(win._has_entries())

    def test_changes_are_saved_by_themselves(self) -> None:
        win, path = self.saved()
        win.stock_repo.set_stock_m("PRO|HEA300", 18.0)
        win.recalculate_and_refresh()
        self.assertTrue(win._save_timer.isActive())
        win._save_timer.timeout.emit()
        self.assertEqual(read_project(path).stock["PRO|HEA300"].stock_m, 18.0)
        win.stock_repo.set_stock_m("PRO|HEA300", 6.0)
        win.recalculate_and_refresh()
        self.assertTrue(win.close())
        self.assertEqual(read_project(path).stock["PRO|HEA300"].stock_m, 6.0)

    def test_new_report_updates_the_models_project(self) -> None:
        win, path = self.saved()
        win.close()
        rep = self.report(self.model, drop=2, title="YANLIS YAZILAN AD")
        with self.answer("prj_btn_update"):
            win = self.window(rep)
        self.assertEqual(win.project_path, path)
        self.assertEqual(len(win.dataset.parts), len(create_sample_dataset().parts) - 2)
        self.assertEqual(win.stock_repo.get_entry("PRO|HEA300").unit_price, 31.5)
        self.assertNotIn("YANLIS", win.dataset.metadata.title2)
        self.assertTrue(win._flush())
        self.assertEqual(len(read_project(path).dataset.parts), len(win.dataset.parts))
        # The same report again: nothing to ask
        self.assertEqual(self.window(rep).project_path, path)

    def test_partial_report_can_stay_out_of_the_project(self) -> None:
        win, path = self.saved()
        win.close()
        before = path.read_bytes()
        rep = self.report(self.model, drop=10)
        with self.answer("prj_btn_separate"):
            win = self.window(rep)
        self.assertIsNone(win.project_path)
        self.assertFalse(win._has_entries())
        self.assertEqual(path.read_bytes(), before)

    def test_next_revision_gets_its_own_file(self) -> None:
        win, path = self.saved()
        rev2 = self.make_model("Is REV-2", drop=3)
        before = path.read_bytes()
        chosen = str(rev2 / "Reports" / "Teklif_Listesi.tmetraj")
        target = rev2 / "Is.ferro"
        with mock.patch("ferrocore.ui.project_mixin.QFileDialog.getOpenFileName", return_value=(chosen, "")), \
                mock.patch("ferrocore.ui.project_mixin.QFileDialog.getSaveFileName", return_value=(str(target), "")) as ask:
            win._on_update_list()
        self.assertEqual(Path(ask.call_args.args[2]), target)
        self.assertEqual(win.project_path, target)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(read_project(target).stock, read_project(path).stock)
        self.assertEqual(len(read_project(target).dataset.parts), len(read_project(path).dataset.parts) - 3)

    def test_copy_without_prices(self) -> None:
        win, path = self.saved()
        copy = self.model / "Is - Fiyatsiz.ferro"
        with mock.patch("ferrocore.ui.project_mixin.QFileDialog.getSaveFileName", return_value=(str(copy), "")):
            win._on_copy_without_prices()
        self.assertNotIn(b"unit_price", gzip.decompress(copy.read_bytes()))
        self.assertEqual(read_project(copy).stock["PRO|HEA300"].stock_m, 12.0)
        self.assertEqual(win.project_path, path)
        self.assertTrue(is_handout(copy))
        self.db.set_setting("project_links", {})
        self.assertEqual(win._find_project(str(self.model)), path)

    def test_change_from_another_computer_is_not_overwritten(self) -> None:
        win, path = self.saved()
        os.utime(path, (1, 1))  # only touched: no question
        win.stock_repo.set_stock_m("PRO|HEA300", 13.0)
        win.recalculate_and_refresh()
        self.assertTrue(win._flush())

        theirs = read_project(path)
        theirs.stock["PRO|HEA300"] = StockEntry("PRO|HEA300", stock_m=99.0)
        write_project(path, theirs)
        os.utime(path, (2, 2))
        win.stock_repo.set_stock_m("PRO|HEA300", 14.0)
        win.recalculate_and_refresh()
        with self.answer("prj_conflict_theirs"):
            self.assertTrue(win._flush())
        self.assertEqual(win.stock_repo.get_entry("PRO|HEA300").stock_m, 99.0)
        self.assertEqual(read_project(path).stock["PRO|HEA300"].stock_m, 99.0)

    def test_failed_save_keeps_old_file_and_warns(self) -> None:
        win, path = self.saved()
        before = path.read_bytes()
        win.stock_repo.set_stock_m("PRO|HEA300", 77.0)
        win.recalculate_and_refresh()
        with mock.patch("ferrocore.data.project_file.os.replace", side_effect=OSError("disk full")):
            self.assertFalse(win._flush())
            self.assertIn("KAYDEDİLEMEDİ", win.lbl_side_file.text())
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual([p.name for p in self.model.glob(".*")], [])
        self.assertTrue(win._flush())

    def test_filter_change_keeps_removed_profiles(self) -> None:
        win, _ = self.saved()
        win.txt_search.setText("HEA")
        self.assertEqual(win.filters.excluded_profiles, {"UPN160"})
        win._on_reset_filters()
        self.assertEqual(win.filters.excluded_profiles, {"UPN160"})

    def test_bad_files(self) -> None:
        ok = self.dir / "ok.ferro"
        write_project(ok, ProjectData(dataset=create_sample_dataset()))
        raw = ok.read_bytes()
        doc = json.loads(gzip.decompress(raw))
        cases = {
            "invalid": [b"", b"hello", raw[: len(raw) // 2], gzip.compress(b"[]"), gzip.compress(b'{"format":"x"}'),
                        gzip.compress(json.dumps({**doc, "project": {}}).encode())],
            "newer": [gzip.compress(json.dumps({**doc, "version": 99}).encode())],
        }
        bad = self.dir / "bad.ferro"
        for code, blobs in cases.items():
            for blob in blobs:
                bad.write_bytes(blob)
                with self.subTest(code=code, size=len(blob)), self.assertRaises(ProjectFileError) as ctx:
                    read_project(bad)
                self.assertEqual(ctx.exception.code, code)


if __name__ == "__main__":
    unittest.main()
