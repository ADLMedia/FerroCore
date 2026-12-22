"""Trilingual (TR / EN / DE) localization & number formatting engine for FerroCore."""

from __future__ import annotations

SUPPORTED_LANGS: tuple[str, ...] = ("tr", "en", "de")

LANG_LABELS: dict[str, str] = {
    "tr": "Türkçe (TR)",
    "en": "English (EN)",
    "de": "Deutsch (DE)",
}

# Localized Tekla Structures .rpt template filenames deployed per active language
TEKLA_RPT_NAMES: dict[str, dict[str, str]] = {
    "tr": {
        "teklif": "-- Teklif_Listesi.tmetraj.rpt",
        "kesim": "-- Kesim_Listesi.tmetraj.rpt",
        "panel": "-- Panel_Listesi.tmetraj.rpt",
    },
    "en": {
        "teklif": "-- Proposal_List.tmetraj.rpt",
        "kesim": "-- Cutting_List.tmetraj.rpt",
        "panel": "-- Panel_List.tmetraj.rpt",
    },
    "de": {
        "teklif": "-- Angebotsliste.tmetraj.rpt",
        "kesim": "-- Schnittliste.tmetraj.rpt",
        "panel": "-- Paneelliste.tmetraj.rpt",
    },
}

ALL_KNOWN_TEKLA_RPTS: tuple[str, ...] = tuple(
    name for mapping in TEKLA_RPT_NAMES.values() for name in mapping.values()
)


def normalize_lang(code: str | None) -> str:
    c = (code or "tr").strip().lower()[:2]
    return c if c in SUPPORTED_LANGS else "tr"


def fmt_num(val: float, decimals: int = 1, lang: str = "tr") -> str:
    """Format decimal number using TR/DE (1.234,5) or EN (1,234.5) convention."""
    s = f"{val:,.{decimals}f}"
    if normalize_lang(lang) == "en":
        return s
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def fmt_int(val: float, lang: str = "tr") -> str:
    """Format integer with locale-appropriate thousands separator."""
    s = f"{int(round(val)):,}"
    if normalize_lang(lang) == "en":
        return s
    return s.replace(",", ".")


_STRINGS: dict[str, dict[str, str]] = {
    # --- Brand & Sidebar ---
    "brand_sub": {
        "tr": "Çelik Metraj & Kesim",
        "en": "Steel Estimation & Cutting",
        "de": "Stahlmassen & Schnittliste",
    },
    "no_project": {
        "tr": "Proje Yüklenmedi",
        "en": "No Project Loaded",
        "de": "Kein Projekt geladen",
    },
    "btn_pull_tekla": {
        "tr": "Tekla'dan Çek (Canlı API)",
        "en": "Pull from Tekla (Live API)",
        "de": "Aus Tekla laden (Live-API)",
    },
    "btn_open_report": {
        "tr": "Rapor / Proje Aç",
        "en": "Open Report / Project",
        "de": "Bericht / Projekt öffnen",
    },
    "prj_menu": {"tr": "Proje Dosyası", "en": "Project File", "de": "Projektdatei"},
    "prj_save": {"tr": "Projeyi Kaydet", "en": "Save Project", "de": "Projekt speichern"},
    "prj_save_as": {"tr": "Farklı Kaydet…", "en": "Save As…", "de": "Speichern unter…"},
    "prj_copy_no_price": {"tr": "Fiyatsız Kopya Kaydet…", "en": "Save Copy Without Prices…", "de": "Kopie ohne Preise…"},
    "prj_no_price_suffix": {"tr": "Fiyatsız", "en": "no prices", "de": "ohne Preise"},
    "prj_update": {"tr": "Listeyi Güncelle…", "en": "Update Part List…", "de": "Teileliste aktualisieren…"},
    "prj_rename": {"tr": "Proje Adını Değiştir…", "en": "Rename Project…", "de": "Projekt umbenennen…"},
    "prj_rename_lbl": {"tr": "Tekliflerde ve listelerde görünecek ad:", "en": "Name shown on proposals and lists:", "de": "Name auf Angeboten und Listen:"},
    "prj_unsaved": {"tr": "Proje dosyası yok", "en": "No project file", "de": "Keine Projektdatei"},
    "prj_state_saved": {"tr": "kaydedildi", "en": "saved", "de": "gespeichert"},
    "prj_state_saving": {"tr": "kaydediliyor", "en": "saving", "de": "wird gespeichert"},
    "prj_state_error": {"tr": "KAYDEDİLEMEDİ", "en": "NOT SAVED", "de": "NICHT GESPEICHERT"},
    "prj_saved": {"tr": "Proje kaydedildi: {path}", "en": "Project saved: {path}", "de": "Projekt gespeichert: {path}"},
    "prj_opened": {"tr": "Proje açıldı: {name}", "en": "Project opened: {name}", "de": "Projekt geöffnet: {name}"},
    "prj_updated": {"tr": "Parça listesi güncellendi, stok ve fiyatlar korundu. {name}", "en": "Part list updated, stock and prices kept. {name}", "de": "Teileliste aktualisiert, Lager und Preise bleiben. {name}"},
    "prj_save_failed": {"tr": "Proje kaydedilemedi: {err}", "en": "Could not save the project: {err}", "de": "Projekt konnte nicht gespeichert werden: {err}"},
    "prj_leave_failed": {"tr": "Son değişiklikler dosyaya yazılamadı.\n{err}\n\nKaydetmeden devam edilsin mi?", "en": "The latest changes could not be written.\n{err}\n\nContinue without saving?", "de": "Die letzten Änderungen konnten nicht geschrieben werden.\n{err}\n\nOhne Speichern fortfahren?"},
    "prj_ask_save": {"tr": "Girdiğin stok, boy ve fiyatlar henüz kaydedilmedi.\nProje dosyası olarak kaydedilsin mi?", "en": "The stock, bar lengths and prices you entered are not saved yet.\nSave them as a project file?", "de": "Lager, Stangenlängen und Preise sind noch nicht gespeichert.\nAls Projektdatei speichern?"},
    "prj_dont_save": {"tr": "Kaydetme", "en": "Don't Save", "de": "Nicht speichern"},
    "prj_cancel": {"tr": "Vazgeç", "en": "Cancel", "de": "Abbrechen"},
    "prj_ask_update": {"tr": "Bu modelin kayıtlı projesi var: {name}\n\nKayıtlı liste:  {old}\nGelen rapor:  {new}\n\nParça listesi güncellenirse stok, boy ve fiyatlar korunur.", "en": "This model has a saved project: {name}\n\nSaved list:  {old}\nNew report:  {new}\n\nUpdating the part list keeps stock, bar lengths and prices.", "de": "Zu diesem Modell gibt es ein Projekt: {name}\n\nGespeichert:  {old}\nNeuer Bericht:  {new}\n\nBeim Aktualisieren bleiben Lager, Längen und Preise erhalten."},
    "prj_list_info": {"tr": "{n} parça, {kg} kg ({stage})", "en": "{n} parts, {kg} kg ({stage})", "de": "{n} Teile, {kg} kg ({stage})"},
    "prj_btn_update": {"tr": "Projeyi Güncelle", "en": "Update Project", "de": "Projekt aktualisieren"},
    "prj_btn_separate": {"tr": "Projeye Dokunma, Ayrı Aç", "en": "Open Separately", "de": "Getrennt öffnen"},
    "prj_conflict_title": {"tr": "Dosya değişmiş", "en": "File Changed", "de": "Datei geändert"},
    "prj_conflict": {"tr": "{name} dosyası sen çalışırken başka bir yerden değiştirilmiş.", "en": "{name} was changed elsewhere while you were working on it.", "de": "{name} wurde inzwischen an anderer Stelle geändert."},
    "prj_conflict_save_as": {"tr": "Benimkini Ayrı Kaydet…", "en": "Save Mine Separately…", "de": "Meine separat speichern…"},
    "prj_conflict_theirs": {"tr": "Dosyadakini Aç", "en": "Open the File's Version", "de": "Version der Datei öffnen"},
    "prj_conflict_mine": {"tr": "Üzerine Yaz", "en": "Overwrite", "de": "Überschreiben"},
    "prj_copy_same": {"tr": "Fiyatsız kopya, açık olan projenin üzerine yazılamaz. Başka bir ad seç.", "en": "The copy cannot replace the open project. Choose another name.", "de": "Die Kopie darf das offene Projekt nicht ersetzen. Bitte anderen Namen wählen."},
    "prj_err_invalid": {"tr": "Dosya bozuk veya FerroCore projesi değil.", "en": "The file is damaged or not a FerroCore project.", "de": "Die Datei ist beschädigt oder kein FerroCore-Projekt."},
    "prj_err_newer": {"tr": "Bu proje daha yeni bir FerroCore sürümüyle kaydedilmiş. Programı güncelle.", "en": "This project was saved with a newer FerroCore version. Please update.", "de": "Dieses Projekt stammt aus einer neueren FerroCore-Version. Bitte aktualisieren."},
    "prj_rules_project": {"tr": "Kurallar bu projeye uygulandı ve proje dosyasına kaydedildi.", "en": "Rules applied to this project and saved in its file.", "de": "Regeln auf dieses Projekt angewendet und gespeichert."},
    "prj_rules_default": {"tr": "Mühendislik kuralları veritabanına kaydedildi ve uygulandı.", "en": "Rules saved as defaults and applied.", "de": "Regeln als Standard gespeichert und angewendet."},
    "btn_panel_pdf": {
        "tr": "Panel Listesi PDF",
        "en": "Panel List PDF",
        "de": "Paneelliste PDF",
    },
    "btn_cutting_pdf": {
        "tr": "Kesim Listesi PDF",
        "en": "Cutting List PDF",
        "de": "Schnittliste PDF",
    },
    "btn_excel_export": {
        "tr": "Excel Teklifi Oluştur",
        "en": "Export Excel Proposal",
        "de": "Excel-Angebot erstellen",
    },
    "btn_reset_stock": {
        "tr": "Stokları Sıfırla",
        "en": "Reset Stock",
        "de": "Lager zurücksetzen",
    },
    "btn_dark_theme": {
        "tr": "Koyu Tema",
        "en": "Dark Theme",
        "de": "Dunkles Design",
    },
    "btn_light_theme": {
        "tr": "Açık Tema",
        "en": "Light Theme",
        "de": "Helles Design",
    },
    # --- Navigation Pages ---
    "nav_0_title": {"tr": "Metraj Özeti", "en": "Estimation Summary", "de": "Massenübersicht"},
    "nav_0_sub": {
        "tr": "Çelik profil, aşık ve plaka sipariş metrajı",
        "en": "Structural steel profiles, purlins and plate order quantities",
        "de": "Stahlprofile, Pfetten und Blechbestellmengen",
    },
    "nav_1_title": {"tr": "Stok Düşümü", "en": "Stock Deduction", "de": "Lagerabzug"},
    "nav_1_sub": {
        "tr": "Eldeki profil, sac ve gijon stoğunu hızlıca düşün",
        "en": "Deduct on-hand profile, plate and anchor rod inventory",
        "de": "Vorhandenen Profil-, Blech- und Ankerbestand abziehen",
    },
    "nav_2_title": {"tr": "Plakalar", "en": "Plates", "de": "Bleche"},
    "nav_2_sub": {
        "tr": "Kalınlık ve kalite bazlı plaka ağırlıkları ve sac stoğu",
        "en": "Plate weights by thickness & grade with stock deduction",
        "de": "Blechgewichte nach Dicke & Güte inkl. Lagerabzug",
    },
    "nav_3_title": {"tr": "Bağlantı Elemanları", "en": "Fasteners", "de": "Verbindungsmittel"},
    "nav_3_sub": {
        "tr": "Cıvata, somun, pul ve gijon tek tabloda",
        "en": "Bolts, nuts, washers and anchor rods in one table",
        "de": "Schrauben, Muttern, Scheiben und Ankerstangen",
    },
    "nav_4_title": {"tr": "Kesim Listesi", "en": "Cutting List", "de": "Schnittliste"},
    "nav_4_sub": {
        "tr": "Açılı ve düz kesim ayrımı, uç açıları ve testere listesi",
        "en": "Straight & angled saw cuts, bevel angles and 2D sketches",
        "de": "Gerade & Gehrungsschnitte, Sägewinkel und 2D-Skizzen",
    },
    "nav_5_title": {"tr": "Maliyet && Boya", "en": "Cost && Paint", "de": "Kosten && Beschichtung"},
    "nav_5_sub": {
        "tr": "Boya yüzey alanı (m²) ve opsiyonel birim fiyat hesabı",
        "en": "Paint surface area (m²) and optional unit cost estimation",
        "de": "Beschichtungsfläche (m²) und optionale Kalkulation",
    },
    "nav_6_title": {"tr": "Ham Parça Listesi", "en": "Raw Parts", "de": "Rohpositionsliste"},
    "nav_6_sub": {
        "tr": "Filtrelenmiş Tekla parça kayıtları denetim listesi",
        "en": "Filtered Tekla part audit records",
        "de": "Gefilterte Tekla-Positionsdaten zur Prüfung",
    },
    "nav_7_title": {"tr": "Ayarlar", "en": "Settings", "de": "Einstellungen"},
    "nav_7_sub": {
        "tr": "Dil, norm, şirket bilgileri, logo, imza ve mühendislik kuralları",
        "en": "Language, steel norms, company branding and engineering rules",
        "de": "Sprache, Normen, Firmendaten, Logo, Signatur und Regeln",
    },
    "nav_8_title": {"tr": "Hakkında && Güncelleme", "en": "About && Updates", "de": "Info && Updates"},
    "nav_8_sub": {
        "tr": "Sürüm bilgisi, GitHub güncelleme takibi ve sistem tanılama",
        "en": "Version info, GitHub update checker and system diagnostics",
        "de": "Versionsinfo, GitHub-Updateprüfung und Systemdiagnose",
    },
    # --- Settings: Language & Norm Card ---
    "set_lang_hdr": {
        "tr": "Dil, Rapor Dili & Çelik Normu",
        "en": "Language, Report Language & Steel Norm",
        "de": "Sprache, Berichtssprache & Stahlnorm",
    },
    "set_lang_sub": {
        "tr": "Uygulama arayüz dilini ve dışa aktarılan PDF/Excel rapor dilini bağımsız olarak seçebilirsiniz. Dil kaydedildiğinde Tekla .rpt şablon isimleri de güncellenir.",
        "en": "Choose UI language and exported PDF/Excel report language independently. Saving also updates Tekla .rpt template filenames to match.",
        "de": "Wählen Sie die Oberflächensprache und die Berichts-/PDF-Sprache unabhängig voneinander. Beim Speichern werden auch die Tekla-.rpt-Vorlagen aktualisiert.",
    },
    "lbl_ui_lang": {"tr": "Uygulama Dili:", "en": "Application Language:", "de": "Programmsprache:"},
    "lbl_rep_lang": {"tr": "Rapor / Çıktı Dili:", "en": "Report / Output Language:", "de": "Berichts- / Ausgabesprache:"},
    "lbl_norm": {"tr": "Çelik Profil Normu:", "en": "Steel Profile Norm:", "de": "Stahlprofil-Norm:"},
    "btn_save_lang": {
        "tr": "Dil & Tekla Şablonlarını Uygula",
        "en": "Apply Language & Tekla Templates",
        "de": "Sprache & Tekla-Vorlagen anwenden",
    },
    # --- Settings: Company Card ---
    "set_comp_hdr": {
        "tr": "Şirket Bilgileri, Logo & İmza",
        "en": "Company Profile, Logo & Signature",
        "de": "Firmendaten, Logo & Signatur",
    },
    "set_comp_sub": {
        "tr": "Teklif Listesi (Excel) ve Panel Listesi (PDF) şirket bilgilerini kullanır; Kesim Listesi (PDF) başlığında yalnızca Şirket Adı gösterilir.",
        "en": "Proposal (Excel) and Panel List (PDF) use company details; Cutting List (PDF) header shows only the Company Name.",
        "de": "Angebotsliste (Excel) und Paneelliste (PDF) nutzen Firmendaten; die Schnittliste (PDF) zeigt nur den Firmennamen.",
    },
    "btn_save_comp": {
        "tr": "Şirket Bilgilerini Kaydet",
        "en": "Save Company Profile",
        "de": "Firmendaten speichern",
    },
    "set_rules_hdr": {
        "tr": "Mühendislik & Metraj Kuralları",
        "en": "Engineering & Estimation Rules",
        "de": "Konstruktions- & Mengenregeln",
    },
    "btn_save_rules": {
        "tr": "Kuralları Kaydet & Uygula",
        "en": "Save & Apply Rules",
        "de": "Regeln speichern & anwenden",
    },
    "btn_update_tekla": {
        "tr": "Tekla Entegrasyonunu Güncelle",
        "en": "Update Tekla Integration",
        "de": "Tekla-Integration aktualisieren",
    },
    # --- About & Updates Page ---
    "about_hdr": {
        "tr": "FerroCore Hakkında",
        "en": "About FerroCore",
        "de": "Über FerroCore",
    },
    "about_desc": {
        "tr": "Tekla Structures (19.0 – 2026.0) için çelik metraj, stok düşümü, 2D CAD kesim listesi ve panel listesi uygulaması.",
        "en": "Structural steel estimation, stock deduction, 2D CAD cutting list and panel order suite for Tekla Structures (19.0 – 2026.0).",
        "de": "Stahlmassenermittlung, Lagerabzug, 2D-CAD-Schnittlisten und Paneellisten für Tekla Structures (19.0 – 2026.0).",
    },
    "upd_hdr": {
        "tr": "Sürüm & Güncelleme Kontrolü",
        "en": "Version & Update Checker",
        "de": "Version & Updateprüfung",
    },
    "upd_btn_check": {
        "tr": "Güncellemeleri Denetle",
        "en": "Check for Updates",
        "de": "Nach Updates suchen",
    },
    "upd_btn_download": {
        "tr": "Yeni Sürümü İndir",
        "en": "Download Latest Release",
        "de": "Neueste Version herunterladen",
    },
    "upd_checking": {
        "tr": "GitHub üzerinden son sürüm kontrol ediliyor...",
        "en": "Checking GitHub for the latest release...",
        "de": "Suche auf GitHub nach der neuesten Version...",
    },
    "upd_up_to_date": {
        "tr": "Güncel sürümü kullanıyorsunuz (v{cur}).",
        "en": "You are running the latest version (v{cur}).",
        "de": "Sie verwenden bereits die neueste Version (v{cur}).",
    },
    "upd_available": {
        "tr": "Yeni sürüm mevcut: v{latest} (Mevcut: v{cur})",
        "en": "New version available: v{latest} (Current: v{cur})",
        "de": "Neue Version verfügbar: v{latest} (Aktuell: v{cur})",
    },
    "upd_error": {
        "tr": "Güncelleme kontrol edilemedi (çevrimdışı olabilirsiniz): {err}",
        "en": "Could not check for updates (you may be offline): {err}",
        "de": "Updateprüfung fehlgeschlagen (möglicherweise offline): {err}",
    },
    # --- Cutting List PDF & 2D CAD Drawings ---
    "pdf_cutting_title": {"tr": "KESİM LİSTESİ", "en": "CUTTING LIST", "de": "SCHNITTLISTE"},
    "pdf_date": {"tr": "Tarih", "en": "Date", "de": "Datum"},
    "pdf_page": {"tr": "Sayfa", "en": "Page", "de": "Seite"},
    "pdf_project": {"tr": "Proje", "en": "Project", "de": "Projekt"},
    "pdf_stage": {"tr": "Aşama", "en": "Phase", "de": "Abschnitt"},
    "pdf_scope": {"tr": "Kapsam", "en": "Scope", "de": "Umfang"},
    "pdf_col_pos": {"tr": "Poz", "en": "Pos", "de": "Pos"},
    "pdf_col_qty": {"tr": "Adet", "en": "Qty", "de": "Anz."},
    "pdf_col_profile": {"tr": "Profil", "en": "Profile", "de": "Profil"},
    "pdf_col_len": {"tr": "Uzunluk (mm)", "en": "Length (mm)", "de": "Länge (mm)"},
    "pdf_col_angle": {"tr": "Açı / Kesim", "en": "Angle / Cut", "de": "Winkel / Schnitt"},
    "pdf_col_wt": {"tr": "Ağırlık (kg)", "en": "Weight (kg)", "de": "Gewicht (kg)"},
    "pdf_straight": {"tr": "Düz", "en": "Straight", "de": "Gerade"},
    "pdf_angled": {"tr": "Açılı", "en": "Angled", "de": "Gehrung"},
    "pdf_total": {"tr": "Toplam", "en": "Total", "de": "Summe"},
    "pdf_grand_total": {"tr": "GENEL TOPLAM", "en": "GRAND TOTAL", "de": "GESAMTSUMME"},
    "pdf_pcs": {"tr": "Adet", "en": "Pcs", "de": "Stk"},
    "pdf_pcs_upper": {"tr": "ADET", "en": "PCS", "de": "STK"},
    "pdf_full_len": {"tr": "TAM BOY", "en": "FULL LEN", "de": "GESAMTLÄNGE"},
    "pdf_dual_cut": {"tr": "ÇİFT AÇI (90° ÇEVİR)", "en": "DUAL CUT (ROTATE 90°)", "de": "DOPPELWINKEL (90° DREHEN)"},
    "pdf_unit_wt": {"tr": "Tekil", "en": "Unit", "de": "Einzel"},
    "pdf_view_lbl": {"tr": "Görünüş", "en": "View", "de": "Ansicht"},
    "pdf_cut_done": {"tr": "☐ Kesildi", "en": "☐ Cut", "de": "☐ Gesägt"},
    "pdf_kpi_total_pcs": {"tr": "TOPLAM PARÇA", "en": "TOTAL PIECES", "de": "GESAMTSTÜCK"},
    "pdf_kpi_straight": {"tr": "DÜZ KESİM", "en": "STRAIGHT CUTS", "de": "GERADE SCHNITTE"},
    "pdf_kpi_angled": {"tr": "AÇILI KESİM", "en": "ANGLED CUTS", "de": "GEHRUNGSSCHNITTE"},
    "pdf_kpi_total_wt": {"tr": "TOPLAM AĞIRLIK", "en": "TOTAL WEIGHT", "de": "GESAMTGEWICHT"},
    "cad_section": {"tr": "KESİT", "en": "SECTION", "de": "SCHNITT"},
    "cad_side_view": {"tr": "YAN GÖRÜNÜŞ", "en": "SIDE VIEW", "de": "SEITENANSICHT"},
    "cad_top_view": {"tr": "ÜST GÖRÜNÜŞ", "en": "TOP VIEW", "de": "DRAUFSICHT"},
    "cad_cut1_side": {"tr": "1. KESİM — YAN GÖRÜNÜŞ", "en": "1. CUT — SIDE VIEW", "de": "1. SCHNITT — SEITENANSICHT"},
    "cad_cut2_top": {
        "tr": "2. KESİM (90° ÇEVİR) — ÜST GÖRÜNÜŞ",
        "en": "2. CUT (ROTATE 90°) — TOP VIEW",
        "de": "2. SCHNITT (90° DREHEN) — DRAUFSICHT",
    },
    "cad_top_flange": {"tr": "ÜST BAŞLIK", "en": "TOP FLANGE", "de": "OBERFLANSCH"},
    "cad_bot_flange": {"tr": "ALT BAŞLIK", "en": "BOT FLANGE", "de": "UNTERFLANSCH"},
    "cad_top": {"tr": "ÜST", "en": "TOP", "de": "OBEN"},
    "cad_bot": {"tr": "ALT", "en": "BOT", "de": "UNTEN"},
    "cad_back": {"tr": "SIRT", "en": "BACK", "de": "RÜCKEN"},
    "cad_open": {"tr": "AĞIZ", "en": "OPEN", "de": "OFFEN"},
    "cad_view_side": {"tr": "YAN (Gövde)", "en": "SIDE (Web)", "de": "SEITE (Steg)"},
    "cad_view_top": {"tr": "ÜST (Başlık)", "en": "TOP (Flange)", "de": "DRAUF (Flansch)"},
    "cad_view_dual": {
        "tr": "ÇİFT EKSEN (YAN + ÜST — 90° ÇEVİR)",
        "en": "DUAL AXIS (SIDE + TOP — ROTATE 90°)",
        "de": "DOPPELACHSE (SEITE + DRAUF — 90° DREHEN)",
    },
    "cad_square_cut": {
        "tr": "90° DÜZ KESİM",
        "en": "90° SQUARE CUT",
        "de": "90° GERADER SCHNITT",
    },
    # --- Main Workspace / Filter / Table / Inspector ---
    "search_placeholder": {
        "tr": "Profil, kalite veya poz ara...",
        "en": "Search profile, grade or pos...",
        "de": "Profil, Güte oder Pos suchen...",
    },
    "cmb_all_materials": {"tr": "Tüm Kaliteler", "en": "All Grades", "de": "Alle Güten"},
    "cmb_all_classes": {"tr": "Tüm Class", "en": "All Classes", "de": "Alle Klassen"},
    "cmb_all_phases": {"tr": "Tüm Fazlar", "en": "All Phases", "de": "Alle Phasen"},
    "cmb_all_profiles": {"tr": "Tüm Profiller", "en": "All Profiles", "de": "Alle Profile"},
    "chk_split_mat": {"tr": "Kaliteye Göre Ayır", "en": "Split by Grade", "de": "Nach Güte trennen"},
    "btn_clear_filter": {"tr": "Filtreyi Temizle", "en": "Clear Filter", "de": "Filter zurücksetzen"},
    "btn_restore_excluded": {
        "tr": "Silinenleri Geri Al ({n})",
        "en": "Restore Removed ({n})",
        "de": "Entfernte herstellen ({n})",
    },
    "kpi_net_title": {"tr": "PROJE NET AĞIRLIĞI", "en": "PROJECT NET WEIGHT", "de": "PROJEKT-NETTOGEWICHT"},
    "kpi_net_sub": {
        "tr": "{tons} ton proje neti",
        "en": "{tons} t project net",
        "de": "{tons} t Projekt-Netto",
    },
    "kpi_gross_title": {"tr": "SİPARİŞ BRÜT AĞIRLIĞI", "en": "ORDER GROSS WEIGHT", "de": "BESTELL-BRUTTOGEWICHT"},
    "kpi_gross_sub": {
        "tr": "Net farkı: {pct} (ticari boy & fire)",
        "en": "Net delta: {pct} (bar length & scrap)",
        "de": "Netto-Diff.: {pct} (Stablänge & Verschnitt)",
    },
    "kpi_plate_title": {"tr": "PLAKALAR (NET / BRÜT)", "en": "PLATES (NET / GROSS)", "de": "BLECHE (NETTO / BRUTTO)"},
    "kpi_plate_sub": {
        "tr": "{groups} kalınlık grubu • {pieces} parça",
        "en": "{groups} thickness groups • {pieces} pcs",
        "de": "{groups} Dickensätze • {pieces} Stk",
    },
    "kpi_stock_title": {"tr": "STOK TASARRUFU & BOYA", "en": "STOCK SAVINGS & PAINT", "de": "LAGERABZUG & FLÄCHE"},
    "kpi_stock_val": {"tr": "{kg} kg stok", "en": "{kg} kg stock", "de": "{kg} kg Lager"},
    "kpi_stock_sub": {
        "tr": "Boya yüzeyi: {area} m²",
        "en": "Paint area: {area} m²",
        "de": "Beschichtungsfläche: {area} m²",
    },
    "tbl_plate_row": {"tr": "Plaka Kesimleri", "en": "Plate Cuts", "de": "Blechzuschnitte"},
    "tbl_in_details": {"tr": "Detayda", "en": "In Details", "de": "Im Detail"},
    "tbl_grand_total": {"tr": "GENEL TOPLAM", "en": "GRAND TOTAL", "de": "GESAMTSUMME"},
    "order_from_stock": {"tr": "Stoktan Karşılandı", "en": "Covered by Stock", "de": "Aus Lager gedeckt"},
    "order_custom": {"tr": "Özel", "en": "Custom", "de": "Sonder"},
    "bar_unit": {"tr": "Boy", "en": "Bars", "de": "Stangen"},
    "piece_unit": {"tr": "parça", "en": "pcs", "de": "Stk"},
    "grade_lbl": {"tr": "Kalite", "en": "Grade", "de": "Güte"},
    "cat_profile": {"tr": "Profil", "en": "Profile", "de": "Profil"},
    "cat_purlin": {"tr": "Aşık", "en": "Purlin", "de": "Pfette"},
    "cat_plate": {"tr": "Plaka", "en": "Plate", "de": "Blech"},
    "insp_select_row": {"tr": "Bir satır seçin", "en": "Select a row", "de": "Zeile wählen"},
    "insp_detail": {"tr": "Detay", "en": "Details", "de": "Details"},
    "insp_stock_hdr": {"tr": "ELDEKİ STOK DÜŞÜMÜ", "en": "ON-HAND STOCK DEDUCTION", "de": "LAGERBESTAND-ABZUG"},
    "insp_btn_reset": {"tr": "Sıfırla", "en": "Reset", "de": "Zurücksetzen"},
    "insp_bar_hdr": {"tr": "TİCARİ BOY SEÇİMİ", "en": "COMMERCIAL BAR LENGTH", "de": "HANDELSLÄNGE"},
    "insp_bar_custom": {
        "tr": "Özel Boy (Yuvarlamasız)",
        "en": "Custom Length (No Rounding)",
        "de": "Sonderlänge (ohne Rundung)",
    },
    "bd_need": {"tr": "Gereken Boy:", "en": "Required Length:", "de": "Bedarfslänge:"},
    "bd_stock": {"tr": "Eldeki Stok:", "en": "On-Hand Stock:", "de": "Lagerbestand:"},
    "bd_net_m": {"tr": "Net İhtiyaç:", "en": "Net Required:", "de": "Nettobedarf:"},
    "bd_order": {"tr": "Ticari Sipariş:", "en": "Commercial Order:", "de": "Bestellung:"},
    "bd_unit": {"tr": "Birim Brüt:", "en": "Unit Weight:", "de": "Metergewicht:"},
    "bd_net_kg": {"tr": "Proje Net:", "en": "Project Net:", "de": "Projekt-Netto:"},
    "bd_gross_kg": {"tr": "Sipariş Brüt:", "en": "Order Gross:", "de": "Bestell-Brutto:"},
    "bd_area": {"tr": "Boya Alanı:", "en": "Paint Area:", "de": "Fläche:"},
    "insp_pnl_hdr": {
        "tr": "PANEL İSMİ (PANEL LİSTESİ İLE SENKRON)",
        "en": "PANEL NAME (SYNCED WITH PANEL LIST)",
        "de": "PANEELNAME (MIT PANEELLISTE SYNCHRON)",
    },
    "insp_pnl_ph": {"tr": "Yeni panel ismi...", "en": "New panel name...", "de": "Neuer Paneelname..."},
    "insp_pnl_save": {"tr": "Kaydet", "en": "Save", "de": "Speichern"},
    "insp_exclude": {"tr": "✕  Projeden Çıkar (Sil)", "en": "✕  Remove from Project", "de": "✕  Aus Projekt entfernen"},
    "insp_in_plates_tab": {"tr": "Plakalar sekmesinde", "en": "In Plates tab", "de": "Im Tab Bleche"},
    # --- Panel List PDF & Dialog ---
    "panel_pdf_title": {"tr": "PANEL LİSTESİ", "en": "PANEL LIST", "de": "PANEELLISTE"},
    "panel_col_qty": {"tr": "Adet", "en": "Qty", "de": "Anz."},
    "panel_col_len": {"tr": "Uzunluk (mm)", "en": "Length (mm)", "de": "Länge (mm)"},
    "panel_col_tot_len": {"tr": "Toplam Uzunluk (mm)", "en": "Total Length (mm)", "de": "Gesamtlänge (mm)"},
    "panel_total": {"tr": "TOPLAM", "en": "TOTAL", "de": "SUMME"},
    "panel_grand_total": {"tr": "GENEL TOPLAM", "en": "GRAND TOTAL", "de": "GESAMTSUMME"},
    "panel_dlg_title": {
        "tr": "FerroCore — Panel İsimlendirme",
        "en": "FerroCore — Panel Naming",
        "de": "FerroCore — Paneelbenennung",
    },
    "panel_dlg_hdr": {
        "tr": "Panel İsimlerini Belirleyin",
        "en": "Assign Panel Names",
        "de": "Paneelbezeichnungen festlegen",
    },
    "panel_dlg_sub": {
        "tr": "Modelde {count} adet PNL profili bulundu. PDF listesinde görünecek isimleri girin:",
        "en": "Found {count} PNL profile(s) in the model. Enter the display names for the Panel List PDF:",
        "de": "{count} PNL-Profil(e) im Modell gefunden. Geben Sie die Bezeichnungen für die Paneelliste (PDF) ein:",
    },
    "panel_dlg_c0": {"tr": "Tekla Profili", "en": "Tekla Profile", "de": "Tekla-Profil"},
    "panel_dlg_c1": {"tr": "Miktar / Toplam Uzunluk", "en": "Qty / Total Length", "de": "Menge / Gesamtlänge"},
    "panel_dlg_c2": {"tr": "Yeni İsim (Panel Listesi PDF)", "en": "New Name (Panel List PDF)", "de": "Neue Bezeichnung (PDF)"},
    "btn_cancel": {"tr": "İptal", "en": "Cancel", "de": "Abbrechen"},
    "btn_create_pdf": {"tr": "PDF Oluştur", "en": "Create PDF", "de": "PDF erstellen"},
    # --- Excel Proposal ---
    "xls_banner_main": {
        "tr": "TEKLİF LİSTESİ VE METRAJ ÖZETİ",
        "en": "STEEL ESTIMATION & PROPOSAL SUMMARY",
        "de": "ANGEBOTS- UND MASSENÜBERSICHT",
    },
    "xls_banner_plate": {
        "tr": "PLAKA KALINLIK VE KALİTE DETAY TABLOSU",
        "en": "PLATE THICKNESS & GRADE BREAKDOWN",
        "de": "BLECHDICKE UND GÜTE — DETAILTABELLE",
    },
    "xls_sec_steel": {
        "tr": "1. ÇELİK PROFİL, AŞIK VE PLAKA METRAJ LİSTESİ",
        "en": "1. STRUCTURAL PROFILES, PURLINS & PLATES",
        "de": "1. STAHLPROFILE, PFETTEN UND BLECHE",
    },
    "xls_sec_fast": {
        "tr": "2. BAĞLANTI ELEMANLARI & GİJON LİSTESİ",
        "en": "2. FASTENERS & ANCHOR RODS",
        "de": "2. VERBINDUNGSMITTEL & ANKERSTANGEN",
    },
    "xls_sec_company": {
        "tr": "ŞİRKET & YETKİLİ BİLGİLERİ",
        "en": "COMPANY & AUTHORIZED SIGNATORY",
        "de": "FIRMENDATEN & ANSPRECHPARTNER",
    },
    "xls_firm": {"tr": "Firma", "en": "Company", "de": "Firma"},
    "xls_signatory": {"tr": "Yetkili", "en": "Authorized", "de": "Bearbeiter"},
    "xls_contact": {"tr": "İletişim", "en": "Contact", "de": "Kontakt"},
    "xls_content": {"tr": "İçerik", "en": "Scope", "de": "Inhalt"},
}


def t(key: str, lang: str = "tr", **kwargs) -> str:
    """Look up localized string for key in lang ('tr' | 'en' | 'de')."""
    code = normalize_lang(lang)
    entry = _STRINGS.get(key)
    if not entry:
        return key
    val = entry.get(code) or entry.get("en") or entry.get("tr") or key
    if kwargs:
        try:
            return val.format(**kwargs)
        except Exception:
            return val
    return val
