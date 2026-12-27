// Offline test. Supply a local game fixture plus the Beta and release Windows ZIPs.
using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Text;
using System.Security.Cryptography;
using System.Windows.Forms;
using System.Drawing;

static class CheckUpdates
{
    static void Require(bool result,string name)
    {
        if (!result) throw new Exception(name);
    }
    static void Reject(Action action)
    {
        try { action(); }
        catch (InvalidDataException) { return; }
        catch (IOException) { return; }
        throw new Exception("Expected rejection");
    }
    static string Digest(byte[] data)
    {
        using (var sha = SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(data)).Replace("-","");
    }
    static OnlineRelease Metadata(byte[] zip,bool preview=false)
    {
        string v=Launcher.VersionNumber;
        string body="{\"tag_name\":\"v"+v+"\",\"draft\":false,\"prerelease\":"+(preview?"true":"false")+
            ",\"assets\":[{\"name\":\"WC3-ZH-"+v+"-Windows.zip\",\"size\":"+zip.Length+
            ",\"digest\":\"sha256:"+Digest(zip)+"\"}]}";
        return OnlineRelease.Parse(new MemoryStream(Encoding.UTF8.GetBytes(body)));
    }
    static void Run(string scratch,string[] args)
    {
        var zip=File.ReadAllBytes(args[2]);
        var release=Metadata(zip);
        Reject(()=>Metadata(zip,true));
        string patch=Path.Combine(Path.GetDirectoryName(release.Extract(new MemoryStream(zip),scratch)),"Patch");
        Reject(()=>release.Extract(new MemoryStream(zip),scratch)); // no overwrite
        zip[0]^=1;
        Reject(()=>release.Extract(new MemoryStream(zip),Path.Combine(scratch,"bad")));
        using (var bytes=new MemoryStream())
        {
            using (var archive=new ZipArchive(bytes,ZipArchiveMode.Create,true))
                archive.CreateEntry("Patch/../../outside.txt");
            Reject(()=>Metadata(bytes.ToArray()).Extract(bytes,Path.Combine(scratch,"unsafe")));
        }
        Require(!File.Exists(Path.Combine(scratch,"unsafe","outside.txt")),"ZIP path check");
        string beta=Path.Combine(scratch,"beta");
        ZipFile.ExtractToDirectory(args[1],beta);
        string game=Path.Combine(scratch,"old copy");
        Directory.Move(Path.Combine(beta,"Patch"),game);
        foreach (var path in Directory.GetFiles(args[0]))
        {
            string file=Path.GetFileName(path);
            if (file=="WC3W.EXE" || file=="SFOSAVED.DAT" || file.EndsWith(".ini") || file.EndsWith(".WSG"))
                File.Copy(path,Path.Combine(game,file));
        }
        File.AppendAllText(Path.Combine(game,"wc3w_en.ini"),"\r\n; update fixture\r\n");
        var original=Directory.GetFiles(game,"*",SearchOption.AllDirectories).ToDictionary(p=>p,p=>Digest(File.ReadAllBytes(p)));
        Func<bool> intact=()=>original.All(p=>Digest(File.ReadAllBytes(p.Key))==p.Value);
        var names=Installation.Changes(game,patch);
        Require(names.Length>1,"Expected old kit");
        if (args.Length==4 && args[3]=="--ui")
        {
            using (var home=new Launcher(game))
            {
                home.ShowInTaskbar=false;
                home.StartPosition=FormStartPosition.Manual;
                home.Location=new Point(-10000,-10000);
                home.Show();
                home.Controls.OfType<Button>().Single(b=>b.Text=="更新與關於").PerformClick();
                var panel=home.Controls.OfType<Panel>().Single(p=>p.Visible);
                var buttons=panel.Controls.OfType<Button>().ToList();
                buttons.Single(b=>b.Text=="驗證本機檔案").PerformClick();
                Require(buttons.Single(b=>b.Text=="套用並切換").Enabled &&
                    !buttons.Single(b=>b.Text=="下載新版").Enabled,"Initial update actions");
                foreach (var button in buttons)
                    Require(!panel.Controls.OfType<Label>().Any(l=>l.Bounds.IntersectsWith(button.Bounds)),
                        "Overlapping control: "+button.Text);
                using(var image=new Bitmap(panel.Width,panel.Height))
                {
                    panel.DrawToBitmap(image,panel.ClientRectangle);
                    image.Save(Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"Updates.png"));
                }
                home.Close();
            }
        }
        using (var held=File.OpenRead(Path.Combine(game,names.Last())))
            Reject(()=>Installation.Upgrade(game,patch));
        Require(intact(),"Failure rollback");
        var backup=Installation.Upgrade(game,patch);
        Installation.CheckInstalled(game);
        Require(Installation.Changes(game,patch).Length==0 && Installation.Upgrade(game,patch)==null,"Idempotency");
        Require(original.Where(p=>!names.Any(n=>Path.Combine(game,n).Replace('/','\\')==p.Key))
            .All(p=>Digest(File.ReadAllBytes(p.Key))==p.Value),"Unchanged saves, settings and game files");
        var log=Path.Combine(backup,"restore.tsv");
        var before=File.ReadAllBytes(log);
        File.AppendAllText(log,"bad");
        Reject(()=>Installation.UndoPatch(game));
        File.WriteAllBytes(log,before);
        Installation.UndoPatch(game);
        Require(intact() && !File.Exists(Path.Combine(game,"WC3-ZH.version")),"Legacy rollback");
        Installation.Upgrade(game,patch);
        string folder=Path.Combine(game,"Master_FMVs_Source");
        Directory.CreateDirectory(folder);
        File.WriteAllText(Path.Combine(folder,".wc3-zh-source-v1"),"");
        var sub=Directory.GetFiles(Path.Combine(game,"Master_FMVs_Upscaled","subtitles")).First();
        File.Delete(sub);
        File.Delete(Path.Combine(game,"wc3en.dll"));
        File.Delete(Path.Combine(game,"License_Files","wc3enh-MIT.txt"));
        Installation.Upgrade(game,patch);
        Require(Installation.Changes(game,patch).Length==0 && File.Exists(sub),"Repair and Source subtitles");
        Installation.UndoPatch(game);
        Require(!File.Exists(sub) && !File.Exists(Path.Combine(game,"wc3en.dll")),"Undo new files");
        Installation.Upgrade(game,patch);
        File.WriteAllText(Path.Combine(game,"WC3-ZH.version"),"999.0.0");
        Reject(()=>Installation.Upgrade(game,patch));
        Console.WriteLine("PASS release metadata, ZIP, {0} changes, {1} saves/index, locked file, undo, missing files, Source, downgrade",names.Length,original.Keys.Count(k=>k.EndsWith(".WSG")));
    }
    [STAThread]
    static int Main(string[] args)
    {
        string scratch=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"update-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(scratch);
        try { Run(scratch,args); return 0; }
        catch(Exception ex) { Console.Error.WriteLine(ex); return 1; }
        finally { Directory.Delete(scratch,true); }
    }
}
