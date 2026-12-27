using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;
using System.Security.Cryptography;

internal static partial class Installation
{
    const string VersionFile = "WC3-ZH.version";

    static string FileDigest(string path)
    {
        if (!File.Exists(path)) return "-";
        using (var file = File.OpenRead(path))
        using (var sha = new SHA256Cng())
            return BitConverter.ToString(sha.ComputeHash(file)).Replace("-", "");
    }

    static void StampCopy(string game, string id = "", string manifest = "")
    {
        File.WriteAllLines(Path.Combine(game,VersionFile),new[]{ Launcher.VersionNumber,id,manifest });
    }

    internal static Version CopyVersion(string game)
    {
        string file = Path.Combine(game,VersionFile);
        if (!File.Exists(file)) return null; // Beta and 1.0.0
        Version version;
        if (!Version.TryParse(File.ReadLines(file).FirstOrDefault(),out version))
            throw new InvalidDataException("副本版本紀錄損毀，請先備份並另建副本。");
        return version;
    }

    static void CheckUpdateTarget(string game)
    {
        Verify(game,Exe,Original[Exe]);
        bool stamped = File.Exists(Path.Combine(game,VersionFile));
        bool fonts = Directory.Exists(Path.Combine(game,@"zh-TW\fonts"));
        bool license = File.Exists(Path.Combine(game,@"License_Files\wc3enh-MIT.txt"));
        bool dll = File.Exists(Path.Combine(game,"wc3en.dll"));
        bool recognized = fonts && license;
        if (!recognized && !stamped && dll)
            recognized = Patch.Any(k=>(k.Key.StartsWith("zh-TW/fonts/") || k.Key.StartsWith("License_Files/")) &&
                !NeedsPatch(game,k.Key,k.Value));
        if (ReadMode(game)!=0 || (!stamped && !recognized) ||
            (!dll && !fonts && !license) || (dll && !NeedsPatch(game,"wc3en.dll",Original["wc3en.dll"])))
            throw new InvalidDataException("請選擇中文副本，不能更新原版遊戲。");
        Version version = CopyVersion(game);
        if (version != null && version > new Version(Launcher.VersionNumber))
            throw new InvalidDataException("此副本較新（"+version+"），請改用相同或較新的啟動器。");
    }

    static bool NeedsPatch(string game,string name,string expected)
    {
        if (!File.Exists(Path.Combine(game,name))) return true;
        try { Verify(game,name,expected); return false; }
        catch (InvalidDataException) { return true; }
    }

    static string PatchBackup(string game,string id)
    {
        Guid parsed;
        if (!Guid.TryParseExact(id,"N",out parsed)) throw new InvalidDataException("備份識別碼不正確。");
        return Path.Combine(game,"WC3-ZH-Backups","Patch-"+parsed.ToString("N"));
    }

    internal static string PreviousPatch(string game)
    {
        string file = Path.Combine(game,VersionFile);
        if (!File.Exists(file)) return null;
        var id = File.ReadLines(file).Skip(1).FirstOrDefault();
        if (String.IsNullOrEmpty(id)) return null;
        var dir = PatchBackup(game,id);
        return File.Exists(Path.Combine(dir,"restore.tsv")) ? dir : null;
    }

    // Only undo the last transaction, never use arbitrary paths from a backup.
    internal static void UndoPatch(string game)
    {
        Idle();
        CheckUpdateTarget(game);
        string backup = PreviousPatch(game);
        if (backup==null) throw new InvalidDataException("找不到上次更新的還原紀錄。");
        var allowed = new HashSet<string>(Patch.Keys,StringComparer.Ordinal);
        allowed.Add(VersionFile);
        foreach (string key in Patch.Keys.Where(k=>k.StartsWith(Upscaled)))
            allowed.Add(SourceFolder+"/"+key.Substring(Upscaled.Length));
        var names = new List<string>();
        string record=Path.Combine(backup,"restore.tsv");
        if (FileDigest(record)!=File.ReadLines(Path.Combine(game,VersionFile)).Skip(2).FirstOrDefault())
            throw new InvalidDataException("還原清單已變動，已停止還原。");
        string stage = backup+".undo-"+Guid.NewGuid().ToString("N");
        Directory.CreateDirectory(stage);
        try
        {
            foreach (string line in File.ReadLines(record))
            {
                var row = line.Split('\t');
                if (row.Length!=3 || !allowed.Remove(row[0]) ||
                    (row[0]!=VersionFile && FileDigest(Path.Combine(game,row[0]))!=row[2]) ||
                    FileDigest(Path.Combine(backup,row[0]))!=row[1])
                    throw new InvalidDataException("副本或備份已變動，已停止還原。");
                names.Add(row[0]);
                if (row[1]!="-")
                {
                    Copy(Path.Combine(backup,row[0]),Path.Combine(stage,row[0]));
                    Verify(stage,row[0],row[1]);
                }
            }
            if (!names.Contains(VersionFile) || names.Count<2)
                throw new InvalidDataException("備份清單不完整。");
            Swap(game,stage,names,stage+".previous");
        }
        finally { Directory.Delete(stage,true); }
    }
}
