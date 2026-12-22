using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace FerroCoreInstaller
{
    static class Program
    {
        public const string AppName = "FerroCore";
        public const string AppVersion = "1.3.0";
        public const string PayloadRes = "FerroCore_Payload.zip";

        [STAThread]
        static int Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);

            bool silent = false;
            bool uninstall = false;
            string customDir = null;
            string cliLang = "";

            foreach (string a in args)
            {
                string u = a.Trim().ToUpperInvariant();
                if (u == "/S" || u == "--SILENT") silent = true;
                else if (u == "/UNINSTALL" || u == "--UNINSTALL") uninstall = true;
                else if (u.StartsWith("/D=")) customDir = a.Substring(3).Trim('"');
                else if (u.StartsWith("/LANG=")) cliLang = a.Substring(6).Trim('"').ToLowerInvariant();
            }

            if (uninstall)
            {
                return RunUninstall(silent);
            }

            string defaultDir = customDir ?? Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "Programs",
                AppName
            );

            if (silent)
            {
                try
                {
                    InstallCore(defaultDir, true, true, cliLang, null);
                    return 0;
                }
                catch
                {
                    return 1;
                }
            }

            using (var form = new SetupForm(defaultDir))
            {
                Application.Run(form);
                return form.Succeeded ? 0 : 1;
            }
        }

        public static void InstallCore(
            string targetDir,
            bool createDesktopShortcut,
            bool deployTekla,
            string langCode,
            Action<int, string> onProgress)
        {
            Report(onProgress, 5, "Kurulum klasörü hazırlanıyor...");
            Directory.CreateDirectory(targetDir);

            string tempZip = Path.Combine(Path.GetTempPath(), "FerroCore_Payload_" + Guid.NewGuid().ToString("N") + ".zip");
            try
            {
                Report(onProgress, 15, "Kurulum paketi açılıyor...");
                Assembly asm = Assembly.GetExecutingAssembly();
                using (Stream res = asm.GetManifestResourceStream(PayloadRes))
                {
                    if (res == null)
                        throw new InvalidOperationException("Gömülü kurulum paketi bulunamadı.");
                    using (FileStream fs = File.Create(tempZip))
                    {
                        res.CopyTo(fs);
                    }
                }

                Report(onProgress, 30, "FerroCore dosyaları kopyalanıyor...");
                using (ZipArchive archive = ZipFile.OpenRead(tempZip))
                {
                    int total = Math.Max(1, archive.Entries.Count);
                    int done = 0;
                    foreach (ZipArchiveEntry entry in archive.Entries)
                    {
                        string destPath = Path.Combine(targetDir, entry.FullName.Replace('/', Path.DirectorySeparatorChar));
                        if (string.IsNullOrEmpty(entry.Name))
                        {
                            Directory.CreateDirectory(destPath);
                        }
                        else
                        {
                            string parent = Path.GetDirectoryName(destPath);
                            if (!string.IsNullOrEmpty(parent)) Directory.CreateDirectory(parent);
                            entry.ExtractToFile(destPath, true);
                        }
                        done++;
                        if (done % 15 == 0 || done == total)
                        {
                            int pct = 30 + (int)(45.0 * done / total);
                            Report(onProgress, pct, string.Format("Dosyalar kopyalanıyor ({0}/{1})...", done, total));
                        }
                    }
                }
            }
            finally
            {
                try { if (File.Exists(tempZip)) File.Delete(tempZip); } catch { }
            }

            string exePath = Path.Combine(targetDir, "FerroCore.exe");
            string uninstPath = Path.Combine(targetDir, "Uninstall_FerroCore.exe");
            try
            {
                string selfPath = Assembly.GetExecutingAssembly().Location;
                if (!string.Equals(selfPath, uninstPath, StringComparison.OrdinalIgnoreCase))
                {
                    File.Copy(selfPath, uninstPath, true);
                }
            }
            catch { }

            Report(onProgress, 80, "Windows dosya ilişkilendirmesi ve kayıt defteri ayarlanıyor...");
            RegisterWindowsIntegration(targetDir, exePath, uninstPath);

            Report(onProgress, 86, "Kısayollar oluşturuluyor...");
            string startMenuDir = Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.Programs),
                AppName
            );
            Directory.CreateDirectory(startMenuDir);
            CreateShortcut(Path.Combine(startMenuDir, AppName + ".lnk"), exePath, "", targetDir, "FerroCore — Çelik Metraj & Kesim Stüdyosu");
            CreateShortcut(Path.Combine(startMenuDir, "Tekla Entegrasyonunu Güncelle.lnk"), exePath, "--install-tekla", targetDir, "Tekla şablon ve makrolarını güncelle");

            if (createDesktopShortcut)
            {
                string desktopLnk = Path.Combine(
                    Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),
                    AppName + ".lnk"
                );
                CreateShortcut(desktopLnk, exePath, "", targetDir, "FerroCore — Çelik Metraj & Kesim Stüdyosu");
            }

            if (deployTekla && File.Exists(exePath))
            {
                Report(onProgress, 92, "Tekla Structures (19.0 - 2026.0) şablonları ve makroları kuruluyor...");
                try
                {
                    var psi = new ProcessStartInfo();
                    psi.FileName = exePath;
                    psi.Arguments = string.IsNullOrEmpty(langCode)
                        ? "--install-tekla --silent"
                        : ("--install-tekla --silent --lang " + langCode);
                    psi.UseShellExecute = false;
                    psi.CreateNoWindow = true;
                    using (Process p = Process.Start(psi))
                    {
                        if (p != null) p.WaitForExit(30000);
                    }
                }
                catch { }
            }

            Report(onProgress, 100, "FerroCore kurulumu başarıyla tamamlandı!");
        }

        private static void RegisterWindowsIntegration(string targetDir, string exePath, string uninstPath)
        {
            using (RegistryKey k = Registry.CurrentUser.CreateSubKey(@"Software\FerroCore"))
            {
                k.SetValue("InstallDir", targetDir);
                k.SetValue("Version", AppVersion);
            }

            using (RegistryKey k = Registry.CurrentUser.CreateSubKey(@"Software\Classes\.tmetraj"))
                k.SetValue("", "FerroCore.Document");
            using (RegistryKey k = Registry.CurrentUser.CreateSubKey(@"Software\Classes\FerroCore.Document"))
                k.SetValue("", "FerroCore Tekla Raporu");
            using (RegistryKey k = Registry.CurrentUser.CreateSubKey(@"Software\Classes\FerroCore.Document\DefaultIcon"))
                k.SetValue("", "\"" + exePath + "\",0");
            using (RegistryKey k = Registry.CurrentUser.CreateSubKey(@"Software\Classes\FerroCore.Document\shell\open\command"))
                k.SetValue("", "\"" + exePath + "\" \"%1\"");

            using (RegistryKey k = Registry.CurrentUser.CreateSubKey(@"Software\Classes\.ferro"))
                k.SetValue("", "FerroCore.Project");
            using (RegistryKey k = Registry.CurrentUser.CreateSubKey(@"Software\Classes\FerroCore.Project"))
                k.SetValue("", "FerroCore Projesi");
            using (RegistryKey k = Registry.CurrentUser.CreateSubKey(@"Software\Classes\FerroCore.Project\DefaultIcon"))
                k.SetValue("", "\"" + exePath + "\",0");
            using (RegistryKey k = Registry.CurrentUser.CreateSubKey(@"Software\Classes\FerroCore.Project\shell\open\command"))
                k.SetValue("", "\"" + exePath + "\" \"%1\"");

            using (RegistryKey k = Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\FerroCore"))
            {
                k.SetValue("DisplayName", AppName + " " + AppVersion);
                k.SetValue("DisplayVersion", AppVersion);
                k.SetValue("Publisher", "FerroCore Steel Engineering");
                k.SetValue("InstallLocation", targetDir);
                k.SetValue("DisplayIcon", exePath + ",0");
                k.SetValue("UninstallString", "\"" + uninstPath + "\" /UNINSTALL");
                k.SetValue("NoModify", 1, RegistryValueKind.DWord);
                k.SetValue("NoRepair", 1, RegistryValueKind.DWord);
            }
        }

        private static void CreateShortcut(string lnkPath, string targetExe, string args, string workDir, string desc)
        {
            try
            {
                Type shellType = Type.GetTypeFromProgID("WScript.Shell");
                object shell = Activator.CreateInstance(shellType);
                object sc = shellType.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { lnkPath });
                Type scType = sc.GetType();
                scType.InvokeMember("TargetPath", BindingFlags.SetProperty, null, sc, new object[] { targetExe });
                scType.InvokeMember("Arguments", BindingFlags.SetProperty, null, sc, new object[] { args ?? "" });
                scType.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, sc, new object[] { workDir });
                scType.InvokeMember("Description", BindingFlags.SetProperty, null, sc, new object[] { desc });
                scType.InvokeMember("IconLocation", BindingFlags.SetProperty, null, sc, new object[] { targetExe + ",0" });
                scType.InvokeMember("Save", BindingFlags.InvokeMethod, null, sc, null);
            }
            catch { }
        }

        private static int RunUninstall(bool silent)
        {
            if (!silent)
            {
                DialogResult ans = MessageBox.Show(
                    "FerroCore bilgisayarınızdan kaldırılsın mı?\n(Kullanıcı veritabanı %LOCALAPPDATA%\\FerroCore korunur.)",
                    "FerroCore Kaldır",
                    MessageBoxButtons.YesNo,
                    MessageBoxIcon.Question
                );
                if (ans != DialogResult.Yes) return 0;
            }

            string installDir = null;
            try
            {
                object v = Registry.GetValue(@"HKEY_CURRENT_USER\Software\FerroCore", "InstallDir", null);
                if (v != null) installDir = v.ToString();
            }
            catch { }

            try
            {
                string desktopLnk = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), AppName + ".lnk");
                if (File.Exists(desktopLnk)) File.Delete(desktopLnk);
            }
            catch { }

            try
            {
                string startDir = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), AppName);
                if (Directory.Exists(startDir)) Directory.Delete(startDir, true);
            }
            catch { }

            try { Registry.CurrentUser.DeleteSubKeyTree(@"Software\FerroCore", false); } catch { }
            try { Registry.CurrentUser.DeleteSubKeyTree(@"Software\Classes\.ferro", false); } catch { }
            try { Registry.CurrentUser.DeleteSubKeyTree(@"Software\Classes\FerroCore.Project", false); } catch { }
            try { Registry.CurrentUser.DeleteSubKeyTree(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\FerroCore", false); } catch { }

            if (!string.IsNullOrEmpty(installDir) && Directory.Exists(installDir))
            {
                try
                {
                    var psi = new ProcessStartInfo("cmd.exe", "/C ping 127.0.0.1 -n 2 > nul & rmdir /S /Q \"" + installDir + "\"");
                    psi.CreateNoWindow = true;
                    psi.UseShellExecute = false;
                    Process.Start(psi);
                }
                catch { }
            }

            if (!silent)
                MessageBox.Show("FerroCore başarıyla kaldırıldı.", "FerroCore Kaldır", MessageBoxButtons.OK, MessageBoxIcon.Information);
            return 0;
        }

        private static void Report(Action<int, string> cb, int pct, string msg)
        {
            if (cb != null) cb(pct, msg);
        }
    }

    class SetupForm : Form
    {
        public bool Succeeded { get; private set; }

        private Label lblSub;
        private Label lblLang;
        private ComboBox cmbLang;
        private Label lblPath;
        private TextBox txtDir;
        private Button btnBrowse;
        private CheckBox chkDesktop;
        private CheckBox chkTekla;
        private CheckBox chkLaunch;
        private ProgressBar prg;
        private Label lblStatus;
        private Button btnInstall;
        private Button btnClose;

        private string SelectedLangCode()
        {
            if (cmbLang.SelectedIndex == 1) return "en";
            if (cmbLang.SelectedIndex == 2) return "de";
            return "tr";
        }

        private void ApplySetupLanguage()
        {
            string l = SelectedLangCode();
            if (l == "en")
            {
                Text = "FerroCore v" + Program.AppVersion + " Setup";
                lblSub.Text = "Steel Estimation, Stock Deduction & 2D Cutting List for Tekla Structures";
                lblLang.Text = "Language (App & Tekla .rpt names):";
                lblPath.Text = "Installation Folder:";
                btnBrowse.Text = "Browse...";
                chkDesktop.Text = "Create Desktop shortcut";
                chkTekla.Text = "Deploy Tekla Structures (19.0 - 2026.0) templates & macros";
                chkLaunch.Text = "Launch FerroCore after setup";
                lblStatus.Text = "Ready to install. No external dependencies required.";
                btnInstall.Text = "Install";
                btnClose.Text = "Close";
            }
            else if (l == "de")
            {
                Text = "FerroCore v" + Program.AppVersion + " Installation";
                lblSub.Text = "Stahlmassenermittlung, Lagerabzug & 2D-Schnittliste für Tekla Structures";
                lblLang.Text = "Sprache (Programm & Tekla-.rpt-Namen):";
                lblPath.Text = "Installationsordner:";
                btnBrowse.Text = "Durchsuchen...";
                chkDesktop.Text = "Desktop-Verknüpfung erstellen";
                chkTekla.Text = "Tekla Structures (19.0 - 2026.0) Vorlagen & Makros installieren";
                chkLaunch.Text = "FerroCore nach der Installation starten";
                lblStatus.Text = "Installationsbereit. Keine externen Abhängigkeiten erforderlich.";
                btnInstall.Text = "Installieren";
                btnClose.Text = "Schließen";
            }
            else
            {
                Text = "FerroCore v" + Program.AppVersion + " Kurulum Sihirbazı";
                lblSub.Text = "Tekla Structures Çelik Metraj, Stok & 2D Kesim Listesi Kurulumu";
                lblLang.Text = "Dil (Uygulama & Tekla .rpt şablon isimleri):";
                lblPath.Text = "Kurulum Klasörü:";
                btnBrowse.Text = "Gözat...";
                chkDesktop.Text = "Masaüstüne FerroCore kısayolu oluştur";
                chkTekla.Text = "Tekla Structures (19.0 - 2026.0) şablon ve makrolarını otomatik kur";
                chkLaunch.Text = "Kurulum bitince FerroCore'u başlat";
                lblStatus.Text = "Kurulumu başlatmaya hazır.";
                btnInstall.Text = "Kurulumu Başlat";
                btnClose.Text = "Kapat";
            }
        }

        public SetupForm(string defaultDir)
        {
            Text = "FerroCore v" + Program.AppVersion + " Kurulum Sihirbazı";
            ClientSize = new Size(520, 412);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Color.White;
            Font = new Font("Segoe UI", 9.5f);
            try { Icon = Icon.ExtractAssociatedIcon(Assembly.GetExecutingAssembly().Location); } catch { }

            var banner = new Panel { Dock = DockStyle.Top, Height = 76, BackColor = Color.FromArgb(15, 23, 42) };
            var lblTitle = new Label
            {
                Text = "FerroCore v" + Program.AppVersion,
                ForeColor = Color.White,
                Font = new Font("Segoe UI", 16f, FontStyle.Bold),
                AutoSize = true,
                Location = new Point(22, 14)
            };
            lblSub = new Label
            {
                Text = "Tekla Structures Çelik Metraj, Stok & 2D Kesim Listesi Kurulumu",
                ForeColor = Color.FromArgb(148, 163, 184),
                Font = new Font("Segoe UI", 9.2f),
                AutoSize = true,
                Location = new Point(24, 46)
            };
            banner.Controls.Add(lblTitle);
            banner.Controls.Add(lblSub);
            Controls.Add(banner);

            lblLang = new Label { Text = "Dil (Uygulama & Tekla .rpt şablon isimleri):", Location = new Point(24, 92), AutoSize = true, Font = new Font("Segoe UI", 9.2f, FontStyle.Bold) };
            Controls.Add(lblLang);

            cmbLang = new ComboBox
            {
                DropDownStyle = ComboBoxStyle.DropDownList,
                Location = new Point(24, 114),
                Width = 240
            };
            cmbLang.Items.AddRange(new object[] { "Türkçe (TR)", "English (EN)", "Deutsch (DE)" });
            cmbLang.SelectedIndex = 0;
            cmbLang.SelectedIndexChanged += (s, e) => ApplySetupLanguage();
            Controls.Add(cmbLang);

            lblPath = new Label { Text = "Kurulum Klasörü:", Location = new Point(24, 148), AutoSize = true, Font = new Font("Segoe UI", 9.2f, FontStyle.Bold) };
            Controls.Add(lblPath);

            txtDir = new TextBox { Text = defaultDir, Location = new Point(24, 170), Width = 374 };
            Controls.Add(txtDir);

            btnBrowse = new Button { Text = "Gözat...", Location = new Point(406, 168), Width = 90, Height = 27 };
            btnBrowse.Click += (s, e) =>
            {
                using (var dlg = new FolderBrowserDialog { SelectedPath = txtDir.Text })
                {
                    if (dlg.ShowDialog() == DialogResult.OK)
                        txtDir.Text = Path.Combine(dlg.SelectedPath, Program.AppName);
                }
            };
            Controls.Add(btnBrowse);

            chkDesktop = new CheckBox { Text = "Masaüstüne FerroCore kısayolu oluştur", Checked = true, Location = new Point(24, 208), AutoSize = true };
            chkTekla = new CheckBox { Text = "Tekla Structures (19.0 - 2026.0) şablon ve makrolarını otomatik kur", Checked = true, Location = new Point(24, 234), AutoSize = true };
            chkLaunch = new CheckBox { Text = "Kurulum bitince FerroCore'u başlat", Checked = true, Location = new Point(24, 260), AutoSize = true };
            Controls.Add(chkDesktop);
            Controls.Add(chkTekla);
            Controls.Add(chkLaunch);

            prg = new ProgressBar { Location = new Point(24, 298), Width = 472, Height = 20, Minimum = 0, Maximum = 100 };
            Controls.Add(prg);

            lblStatus = new Label { Text = "Kurulumu başlatmaya hazır.", ForeColor = Color.FromArgb(71, 85, 105), Location = new Point(24, 324), Width = 472, Height = 22 };
            Controls.Add(lblStatus);

            btnInstall = new Button
            {
                Text = "Kurulumu Başlat",
                Location = new Point(268, 360),
                Width = 136,
                Height = 34,
                BackColor = Color.FromArgb(14, 116, 144),
                ForeColor = Color.White,
                FlatStyle = FlatStyle.Flat,
                Font = new Font("Segoe UI", 9.5f, FontStyle.Bold)
            };
            btnInstall.FlatAppearance.BorderSize = 0;
            btnInstall.Click += OnInstallClick;
            Controls.Add(btnInstall);

            btnClose = new Button { Text = "Kapat", Location = new Point(414, 360), Width = 82, Height = 34 };
            btnClose.Click += (s, e) => Close();
            Controls.Add(btnClose);
        }

        private void OnInstallClick(object sender, EventArgs e)
        {
            string dir = txtDir.Text.Trim();
            if (string.IsNullOrEmpty(dir)) return;

            btnInstall.Enabled = false;
            txtDir.Enabled = false;
            cmbLang.Enabled = false;
            chkDesktop.Enabled = false;
            chkTekla.Enabled = false;

            bool mkDesk = chkDesktop.Checked;
            bool doTekla = chkTekla.Checked;
            bool doLaunch = chkLaunch.Checked;
            string lang = SelectedLangCode();

            var worker = new Thread(() =>
            {
                try
                {
                    Program.InstallCore(dir, mkDesk, doTekla, lang, (pct, msg) =>
                    {
                        BeginInvoke((Action)(() =>
                        {
                            prg.Value = Math.Max(0, Math.Min(100, pct));
                            lblStatus.Text = msg;
                        }));
                    });
                    Succeeded = true;
                    BeginInvoke((Action)(() =>
                    {
                        btnInstall.Text = "OK";
                        if (doLaunch)
                        {
                            string exe = Path.Combine(dir, "FerroCore.exe");
                            if (File.Exists(exe)) Process.Start(exe);
                        }
                        Close();
                    }));
                }
                catch (Exception ex)
                {
                    BeginInvoke((Action)(() =>
                    {
                        MessageBox.Show(ex.Message, "FerroCore Setup", MessageBoxButtons.OK, MessageBoxIcon.Error);
                        btnInstall.Enabled = true;
                        txtDir.Enabled = true;
                        cmbLang.Enabled = true;
                    }));
                }
            });
            worker.IsBackground = true;
            worker.Start();
        }
    }
}
