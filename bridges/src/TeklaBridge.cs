using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Text;
using Tekla.Structures;
using Tekla.Structures.Model;
using Tekla.Structures.Model.UI;

namespace TeklaMetrajBridge
{
    internal static class Program
    {
        private static readonly List<string> ProbeDirs = new List<string>();

        private static int Main(string[] args)
        {
            Console.OutputEncoding = Encoding.UTF8;
            if (args.Length == 0)
            {
                Console.Error.WriteLine("Kullanim: TeklaBridge.exe <info|extract> [--tekla-bin <dir>] [--scope <selected|all>] [--include-part-bolts <true|false>] [--out <dosya>]");
                return 2;
            }

            string command = args[0].ToLowerInvariant();
            string teklaBin = "";
            string scope = "all";
            bool includePartBolts = true;
            string outPath = "";

            for (int i = 1; i < args.Length; i++)
            {
                string a = args[i];
                if (a == "--tekla-bin" && i + 1 < args.Length)
                {
                    teklaBin = args[++i];
                }
                else if (a == "--scope" && i + 1 < args.Length)
                {
                    scope = args[++i].ToLowerInvariant();
                }
                else if (a == "--include-part-bolts" && i + 1 < args.Length)
                {
                    string v = args[++i].ToLowerInvariant();
                    includePartBolts = (v == "true" || v == "1" || v == "yes");
                }
                else if (a == "--out" && i + 1 < args.Length)
                {
                    outPath = args[++i];
                }
            }

            ConfigureProbeDirs(teklaBin);
            AppDomain.CurrentDomain.AssemblyResolve += OnAssemblyResolve;

            try
            {
                if (command == "info")
                {
                    return RunInfo();
                }
                if (command == "extract")
                {
                    if (string.IsNullOrEmpty(outPath))
                    {
                        Console.Error.WriteLine("--out parametresi zorunludur.");
                        return 2;
                    }
                    return RunExtract(scope, includePartBolts, outPath);
                }
                Console.Error.WriteLine("Bilinmeyen komut: " + command);
                return 2;
            }
            catch (Exception ex)
            {
                Console.Error.WriteLine("TeklaBridge hata: " + ex.Message);
                return 1;
            }
        }

        private static void ConfigureProbeDirs(string explicitBin)
        {
            if (!string.IsNullOrEmpty(explicitBin) && Directory.Exists(explicitBin))
            {
                AddProbeDir(explicitBin);
                AddProbeDir(Path.Combine(explicitBin, "Net48Runtime"));
                AddProbeDir(Path.Combine(explicitBin, @"applications\Tekla\Model\ObjectBrowser"));
            }

            string exeDir = Path.GetDirectoryName(System.Reflection.Assembly.GetExecutingAssembly().Location) ?? "";
            string verFolder = Path.GetFileName(exeDir);
            string autoBin = Path.Combine(@"C:\Program Files\Tekla Structures", verFolder, "bin");
            if (Directory.Exists(autoBin))
            {
                AddProbeDir(autoBin);
                AddProbeDir(Path.Combine(autoBin, "Net48Runtime"));
                AddProbeDir(Path.Combine(autoBin, @"applications\Tekla\Model\ObjectBrowser"));
            }

            string autoNtPlugins = Path.Combine(@"C:\Program Files\Tekla Structures", verFolder, @"nt\bin\plugins");
            if (Directory.Exists(autoNtPlugins))
            {
                AddProbeDir(autoNtPlugins);
            }

            string autoNtBin = Path.Combine(@"C:\Program Files\Tekla Structures", verFolder, @"nt\bin");
            if (Directory.Exists(autoNtBin))
            {
                AddProbeDir(autoNtBin);
            }
        }

        private static void AddProbeDir(string dir)
        {
            if (!string.IsNullOrEmpty(dir) && Directory.Exists(dir) && !ProbeDirs.Contains(dir))
            {
                ProbeDirs.Add(dir);
            }
        }

        private static System.Reflection.Assembly OnAssemblyResolve(object sender, ResolveEventArgs args)
        {
            string simpleName = new AssemblyName(args.Name).Name + ".dll";
            foreach (string dir in ProbeDirs)
            {
                string candidate = Path.Combine(dir, simpleName);
                if (File.Exists(candidate))
                {
                    try
                    {
                        return System.Reflection.Assembly.LoadFrom(candidate);
                    }
                    catch
                    {
                    }
                }
            }
            return null;
        }

        [MethodImpl(MethodImplOptions.NoInlining)]
        private static int RunInfo()
        {
            Model model = new Model();
            bool connected = false;
            try
            {
                connected = model.GetConnectionStatus();
            }
            catch
            {
                connected = false;
            }

            if (!connected)
            {
                Console.WriteLine("{\"connected\":false,\"version\":\"\",\"modelName\":\"\",\"modelPath\":\"\",\"selectedCount\":0}");
                return 0;
            }

            ModelInfo info = model.GetInfo();
            string ver = "";
            try
            {
                ver = TeklaStructuresInfo.GetCurrentProgramVersion() ?? "";
            }
            catch
            {
                ver = "";
            }

            int selCount = 0;
            try
            {
                Tekla.Structures.Model.UI.ModelObjectSelector uiSel = new Tekla.Structures.Model.UI.ModelObjectSelector();
                ModelObjectEnumerator selEnum = uiSel.GetSelectedObjects();
                if (selEnum != null)
                {
                    selCount = selEnum.GetSize();
                }
            }
            catch
            {
                selCount = 0;
            }

            string json = string.Format(
                CultureInfo.InvariantCulture,
                "{{\"connected\":true,\"version\":\"{0}\",\"modelName\":\"{1}\",\"modelPath\":\"{2}\",\"selectedCount\":{3}}}",
                EscapeJson(ver),
                EscapeJson(info != null ? (info.ModelName ?? "") : ""),
                EscapeJson(info != null ? (info.ModelPath ?? "") : ""),
                selCount
            );
            Console.WriteLine(json);
            return 0;
        }

        [MethodImpl(MethodImplOptions.NoInlining)]
        private static int RunExtract(string scope, bool includePartBolts, string outPath)
        {
            Model model = new Model();
            if (!model.GetConnectionStatus())
            {
                Console.Error.WriteLine("Bu Tekla Structures surumunde acik bir oturuma baglanilamadi.");
                return 3;
            }

#if !TEKLA_19
            ModelObjectEnumerator.AutoFetch = true;
#endif
            ModelInfo info = model.GetInfo();
            string ver = "";
            try
            {
                ver = TeklaStructuresInfo.GetCurrentProgramVersion() ?? "";
            }
            catch
            {
                ver = "";
            }

            List<Part> parts = new List<Part>();
            List<BoltGroup> bolts = new List<BoltGroup>();
            HashSet<int> seenParts = new HashSet<int>();
            HashSet<int> seenBolts = new HashSet<int>();
            HashSet<int> seenAssemblies = new HashSet<int>();

            if (scope == "selected")
            {
                Tekla.Structures.Model.UI.ModelObjectSelector uiSel = new Tekla.Structures.Model.UI.ModelObjectSelector();
                ModelObjectEnumerator sel = uiSel.GetSelectedObjects();
                while (sel.MoveNext())
                {
                    CollectObject(sel.Current, seenParts, seenBolts, seenAssemblies, parts, bolts);
                }

                if (parts.Count == 0 && bolts.Count == 0)
                {
                    Console.Error.WriteLine("Tekla modelinde secili eleman bulunamadi. Lutfen bina/parcalari secip tekrar deneyin veya 'Tum Model' secenegini kullanin.");
                    return 4;
                }

                if (includePartBolts)
                {
                    foreach (Part p in parts)
                    {
                        try
                        {
                            ModelObjectEnumerator pb = p.GetBolts();
                            if (pb == null) continue;
                            while (pb.MoveNext())
                            {
                                BoltGroup bg = pb.Current as BoltGroup;
                                if (bg != null && seenBolts.Add(bg.Identifier.ID))
                                {
                                    bolts.Add(bg);
                                }
                            }
                        }
                        catch
                        {
                        }
                    }
                }
            }
            else
            {
                ModelObjectEnumerator all = model.GetModelObjectSelector().GetAllObjectsWithType(
                    new Type[] { typeof(Part), typeof(BoltGroup) }
                );
                while (all.MoveNext())
                {
                    Part p = all.Current as Part;
                    if (p != null)
                    {
                        if (seenParts.Add(p.Identifier.ID))
                        {
                            parts.Add(p);
                        }
                        continue;
                    }
                    BoltGroup bg = all.Current as BoltGroup;
                    if (bg != null && seenBolts.Add(bg.Identifier.ID))
                    {
                        bolts.Add(bg);
                    }
                }
            }

            ArrayList strProps = new ArrayList();
            strProps.Add("PROFILE");
            strProps.Add("PROFILE_TYPE");
            strProps.Add("MATERIAL");
            strProps.Add("MATERIAL_TYPE");
            strProps.Add("NAME");
            strProps.Add("PART_POS");
            strProps.Add("ASSEMBLY.ASSEMBLY_POS");

            ArrayList dblProps = new ArrayList();
            dblProps.Add("LENGTH");
            dblProps.Add("WIDTH");
            dblProps.Add("WEIGHT_NET");
            dblProps.Add("WEIGHT_GROSS");
            dblProps.Add("WEIGHT");
            dblProps.Add("WEIGHT_M");
            dblProps.Add("AREA");
            dblProps.Add("END1_ANGLE_Y");
            dblProps.Add("END1_ANGLE_Z");
            dblProps.Add("END2_ANGLE_Y");
            dblProps.Add("END2_ANGLE_Z");

            ArrayList intProps = new ArrayList();
            intProps.Add("PHASE");

            string dir = Path.GetDirectoryName(outPath);
            if (!string.IsNullOrEmpty(dir))
            {
                Directory.CreateDirectory(dir);
            }

            using (StreamWriter sw = new StreamWriter(outPath, false, new UTF8Encoding(false)))
            {
                string modelName = info != null ? (info.ModelName ?? "") : "";
                string modelPath = info != null ? (info.ModelPath ?? "") : "";
                string scopeLabel = scope == "selected" ? "SEÇİLİ ELEMANLAR" : "TÜM MODEL";
                string today = DateTime.Now.ToString("dd.MM.yyyy", CultureInfo.InvariantCulture);

                sw.WriteLine(string.Join("|", new string[] {
                    "H",
                    CleanField(modelName),
                    "",
                    CleanField(modelName),
                    today,
                    CleanField(modelPath),
                    CleanField(ver),
                    scopeLabel,
                    "END"
                }));

                foreach (Part p in parts)
                {
                    Hashtable vals = new Hashtable();
                    try
                    {
#if TEKLA_19
                        Hashtable strVals = new Hashtable();
                        Hashtable dblVals = new Hashtable();
                        Hashtable intVals = new Hashtable();
                        p.GetStringReportProperties(strProps, ref strVals);
                        p.GetDoubleReportProperties(dblProps, ref dblVals);
                        p.GetIntegerReportProperties(intProps, ref intVals);
                        foreach (DictionaryEntry de in strVals) vals[de.Key] = de.Value;
                        foreach (DictionaryEntry de in dblVals) vals[de.Key] = de.Value;
                        foreach (DictionaryEntry de in intVals) vals[de.Key] = de.Value;
#else
                        p.GetAllReportProperties(strProps, dblProps, intProps, ref vals);
#endif
                    }
                    catch
                    {
                        continue;
                    }

                    string matType = GetStr(vals, "MATERIAL_TYPE");
                    if (string.Equals(matType, "CONCRETE", StringComparison.OrdinalIgnoreCase))
                    {
                        continue;
                    }

                    string profile = GetStr(vals, "PROFILE");
                    if (string.IsNullOrEmpty(profile)) continue;

                    string profileType = GetStr(vals, "PROFILE_TYPE");
                    string material = GetStr(vals, "MATERIAL");
                    string name = GetStr(vals, "NAME");
                    string partClass = p.Class ?? "";
                    int phase = GetInt(vals, "PHASE");
                    string partPos = GetStr(vals, "PART_POS");
                    string asmPos = GetStr(vals, "ASSEMBLY.ASSEMBLY_POS");

                    double lengthMm = GetDbl(vals, "LENGTH");
                    double widthMm = GetDbl(vals, "WIDTH");
                    double weight = GetDbl(vals, "WEIGHT");
                    double weightNet = GetDbl(vals, "WEIGHT_NET");
                    double weightGross = GetDbl(vals, "WEIGHT_GROSS");
                    if (weightNet <= 0 && weight > 0) weightNet = weight;
                    if (weightGross <= 0 && weight > 0) weightGross = weightNet > 0 ? weightNet : weight;
                    double weightM = GetDbl(vals, "WEIGHT_M");
                    double areaMm2 = GetDbl(vals, "AREA");
                    double e1y = GetDbl(vals, "END1_ANGLE_Y");
                    double e1z = GetDbl(vals, "END1_ANGLE_Z");
                    double e2y = GetDbl(vals, "END2_ANGLE_Y");
                    double e2z = GetDbl(vals, "END2_ANGLE_Z");

                    sw.WriteLine(string.Format(
                        CultureInfo.InvariantCulture,
                        "P|{0}|{1}|{2}|{3}|{4}|{5}|{6}|{7}|{8:0.###}|{9:0.###}|{10:0.####}|{11:0.####}|{12:0.####}|{13:0.##}|1|{14:0.##}|{15:0.##}|{16:0.##}|{17:0.##}|END",
                        CleanField(profile),
                        CleanField(profileType),
                        CleanField(material),
                        CleanField(name),
                        CleanField(partClass),
                        phase,
                        CleanField(partPos),
                        CleanField(asmPos),
                        lengthMm,
                        widthMm,
                        weightNet,
                        weightGross,
                        weightM,
                        areaMm2,
                        e1y,
                        e1z,
                        e2y,
                        e2z
                    ));
                }

                foreach (BoltGroup bg in bolts)
                {
                    int nPos = bg.BoltPositions != null ? bg.BoltPositions.Count : 0;
                    if (nPos <= 0) continue;

                    double diam = bg.BoltSize;
                    double bLen = bg.Length;
                    string std = bg.BoltStandard ?? "";
                    string siteShop = bg.BoltType == BoltGroup.BoltTypeEnum.BOLT_TYPE_SITE ? "Şantiye" : "Atölye";

                    double bWeight = 0.0;
                    try
                    {
                        bg.GetReportProperty("WEIGHT", ref bWeight);
                    }
                    catch
                    {
                        bWeight = 0.0;
                    }

                    if (bg.Bolt)
                    {
                        sw.WriteLine(string.Format(
                            CultureInfo.InvariantCulture,
                            "B|{0:0.##}|{1:0.##}|{2}|{3}|{4}|{5:0.####}|END",
                            diam, bLen, CleanField(std), CleanField(siteShop), nPos, bWeight
                        ));
                    }

                    int nutFactor = (bg.Nut1 ? 1 : 0) + (bg.Nut2 ? 1 : 0);
                    if (nutFactor > 0)
                    {
                        sw.WriteLine(string.Format(
                            CultureInfo.InvariantCulture,
                            "N|{0:0.##}|{1}|{2}|0|END",
                            diam, CleanField(std), nPos * nutFactor
                        ));
                    }

                    int washerFactor = (bg.Washer1 ? 1 : 0) + (bg.Washer2 ? 1 : 0) + (bg.Washer3 ? 1 : 0);
                    if (washerFactor > 0)
                    {
                        sw.WriteLine(string.Format(
                            CultureInfo.InvariantCulture,
                            "W|{0:0.##}|{1}|{2}|0|END",
                            diam, CleanField(std), nPos * washerFactor
                        ));
                    }
                }
            }

            Console.WriteLine(string.Format(
                CultureInfo.InvariantCulture,
                "{{\"ok\":true,\"parts\":{0},\"bolts\":{1},\"out\":\"{2}\"}}",
                parts.Count, bolts.Count, EscapeJson(outPath)
            ));
            return 0;
        }

        private static void CollectObject(
            ModelObject obj,
            HashSet<int> seenParts,
            HashSet<int> seenBolts,
            HashSet<int> seenAssemblies,
            List<Part> parts,
            List<BoltGroup> bolts)
        {
            if (obj == null) return;

            Part p = obj as Part;
            if (p != null)
            {
                if (seenParts.Add(p.Identifier.ID)) parts.Add(p);
                return;
            }

            BoltGroup bg = obj as BoltGroup;
            if (bg != null)
            {
                if (seenBolts.Add(bg.Identifier.ID)) bolts.Add(bg);
                return;
            }

            Tekla.Structures.Model.Assembly asm = obj as Tekla.Structures.Model.Assembly;
            if (asm != null && seenAssemblies.Add(asm.Identifier.ID))
            {
                Part main = asm.GetMainPart() as Part;
                if (main != null && seenParts.Add(main.Identifier.ID)) parts.Add(main);

                ArrayList secs = asm.GetSecondaries();
                if (secs != null)
                {
                    foreach (object sec in secs)
                    {
                        CollectObject(sec as ModelObject, seenParts, seenBolts, seenAssemblies, parts, bolts);
                    }
                }

                ArrayList subs = asm.GetSubAssemblies();
                if (subs != null)
                {
                    foreach (object sub in subs)
                    {
                        CollectObject(sub as ModelObject, seenParts, seenBolts, seenAssemblies, parts, bolts);
                    }
                }
            }
        }

        private static string GetStr(Hashtable h, string key)
        {
            if (h != null && h.ContainsKey(key) && h[key] != null)
            {
                return Convert.ToString(h[key], CultureInfo.InvariantCulture) ?? "";
            }
            return "";
        }

        private static double GetDbl(Hashtable h, string key)
        {
            if (h != null && h.ContainsKey(key) && h[key] != null)
            {
                try { return Convert.ToDouble(h[key], CultureInfo.InvariantCulture); }
                catch { return 0.0; }
            }
            return 0.0;
        }

        private static int GetInt(Hashtable h, string key)
        {
            if (h != null && h.ContainsKey(key) && h[key] != null)
            {
                try { return Convert.ToInt32(h[key], CultureInfo.InvariantCulture); }
                catch { return 0; }
            }
            return 0;
        }

        private static string CleanField(string val)
        {
            if (string.IsNullOrEmpty(val)) return "";
            return val.Replace("|", "/").Replace("\r", " ").Replace("\n", " ").Trim();
        }

        private static string EscapeJson(string val)
        {
            if (string.IsNullOrEmpty(val)) return "";
            return val.Replace("\\", "\\\\").Replace("\"", "\\\"").Replace("\r", "").Replace("\n", "");
        }
    }
}
