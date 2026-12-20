using System;
using System.Diagnostics;
using System.IO;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;
using Tekla.Structures.Model;
using Tekla.Structures.Model.Operations;
using Tekla.Structures.Model.UI;

namespace Tekla.Technology.Akit.UserScript
{
    public class Script
    {
        private const string TemplateName = "-- Panel_Listesi.tmetraj";

        public static void Run(Tekla.Technology.Akit.IScript akit)
        {
            Model model = new Model();
            if (!model.GetConnectionStatus())
            {
                MessageBox.Show("Tekla modeline baglanilamadi.", "FerroCore Panel Listesi", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            ModelInfo info = model.GetInfo();
            string modelPath = info != null ? (info.ModelPath ?? "") : "";
            string modelName = info != null ? (info.ModelName ?? "") : "";
            string reportsDir = Path.Combine(modelPath, "Reports");
            if (!string.IsNullOrEmpty(modelPath) && !Directory.Exists(reportsDir))
            {
                Directory.CreateDirectory(reportsDir);
            }

            string outFile = Path.Combine(reportsDir, "Panel_Listesi.tmetraj");
            if (File.Exists(outFile))
            {
                try { File.Delete(outFile); } catch { }
            }

            int selCount = 0;
            try
            {
                Tekla.Structures.Model.UI.ModelObjectSelector selector = new Tekla.Structures.Model.UI.ModelObjectSelector();
                ModelObjectEnumerator sel = selector.GetSelectedObjects();
                if (sel != null) selCount = sel.GetSize();
            }
            catch
            {
                selCount = 0;
            }

            bool ok = false;
            if (selCount > 0)
            {
                DialogResult ans = MessageBox.Show(
                    string.Format("Modelde {0} adet secili oge var.\n\nEvet = Sadece Secili Elemanlar (Panel Listesi PDF)\nHayir = Tum Model\nIptal = Vazgec", selCount),
                    "FerroCore Panel Listesi",
                    MessageBoxButtons.YesNoCancel,
                    MessageBoxIcon.Question
                );
                if (ans == DialogResult.Cancel) return;
                ok = (ans == DialogResult.Yes)
                    ? Operation.CreateReportFromSelected(TemplateName, outFile, "SECILI ELEMANLAR", modelName, "")
                    : Operation.CreateReportFromAll(TemplateName, outFile, "TUM MODEL", modelName, "");
            }
            else
            {
                ok = Operation.CreateReportFromAll(TemplateName, outFile, "TUM MODEL", modelName, "");
            }

            if (!ok)
            {
                MessageBox.Show("Panel raporu olusturulamadi. Sablon adi: " + TemplateName, "FerroCore Panel Listesi", MessageBoxButtons.OK, MessageBoxIcon.Error);
                return;
            }

            for (int i = 0; i < 60; i++)
            {
                if (File.Exists(outFile) && !IsFileLocked(outFile)) break;
                Thread.Sleep(250);
            }

            if (!File.Exists(outFile))
            {
                MessageBox.Show("Rapor dosyasi bulunamadi:\n" + outFile, "FerroCore Panel Listesi", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }

            // Headless PDF-only mode: opens ONLY the PDF directly without showing the app window!
            LaunchFerroCore(outFile, "--panel-pdf");
        }

        private static void LaunchFerroCore(string filePath, string extraArg)
        {
            string exe = FindFerroCoreExe();
            if (!string.IsNullOrEmpty(exe) && File.Exists(exe))
            {
                ProcessStartInfo psi = new ProcessStartInfo();
                psi.FileName = exe;
                psi.Arguments = string.Format("\"{0}\" {1}", filePath, extraArg);
                psi.UseShellExecute = false;
                Process.Start(psi);
            }
            else
            {
                ProcessStartInfo psi = new ProcessStartInfo();
                psi.FileName = filePath;
                psi.UseShellExecute = true;
                Process.Start(psi);
            }
        }

        private static string FindFerroCoreExe()
        {
            try
            {
                object v = Registry.GetValue(@"HKEY_CURRENT_USER\Software\FerroCore", "InstallDir", null)
                        ?? Registry.GetValue(@"HKEY_LOCAL_MACHINE\Software\FerroCore", "InstallDir", null);
                if (v != null)
                {
                    string c = Path.Combine(v.ToString(), "FerroCore.exe");
                    if (File.Exists(c)) return c;
                }
            }
            catch { }

            string[] candidates = new string[]
            {
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "FerroCore", "FerroCore.exe"),
                Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", "FerroCore", "FerroCore.exe"),
            };
            foreach (string c in candidates)
            {
                if (File.Exists(c)) return c;
            }
            return null;
        }

        private static bool IsFileLocked(string path)
        {
            FileStream stream = null;
            try
            {
                stream = new FileStream(path, FileMode.Open, FileAccess.ReadWrite, FileShare.None);
                return false;
            }
            catch
            {
                return true;
            }
            finally
            {
                if (stream != null) stream.Close();
            }
        }
    }
}
