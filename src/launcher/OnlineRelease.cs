using System;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Net;
using System.Runtime.Serialization;
using System.Runtime.Serialization.Json;
using System.Security.Cryptography;
using System.Text.RegularExpressions;
using System.Reflection;

internal sealed class OnlineRelease
{
    const string Repo = "pmanyeh/Wing-Commander-3-for-ZH";
    const string Releases = "https://github.com/"+Repo+"/releases/";
    internal const string Latest = Releases+"latest";
    const int Limit = 64*1024*1024;
    internal Version Version;
    string digest;
    int size;
    internal string Name { get { return "WC3-ZH-"+Version+"-Windows"; } }

    [DataContract] class Release
    {
        [DataMember(IsRequired=true)] public string tag_name {get;set;}
        [DataMember(IsRequired=true)] public bool draft {get;set;}
        [DataMember(IsRequired=true)] public bool prerelease {get;set;}
        [DataMember(IsRequired=true)] public Asset[] assets {get;set;}
    }
    [DataContract] class Asset
    {
        [DataMember] public string name {get;set;}
        [DataMember] public string digest {get;set;}
        [DataMember] public long size {get;set;}
    }

    internal static OnlineRelease Parse(Stream input)
    {
        var release = (Release)new DataContractJsonSerializer(typeof(Release)).ReadObject(input);
        if (release==null || release.draft || release.prerelease || release.assets==null ||
            !Regex.IsMatch(release.tag_name??"", @"^v[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}\z"))
            throw new InvalidDataException("找不到格式相符的正式版。");
        var result = new OnlineRelease { Version = new Version(release.tag_name.Substring(1)) };
        var zip = release.assets.SingleOrDefault(a=>a.name==result.Name+".zip");
        if (zip==null || zip.size<=0 || zip.size>Limit ||
            !Regex.IsMatch(zip.digest??"",@"^sha256:[0-9a-fA-F]{64}\z"))
            throw new InvalidDataException("缺少 Windows 套件或 SHA-256，請查看發行頁。");
        result.digest = zip.digest.Substring(7);
        result.size = (int)zip.size;
        return result;
    }

    static void Fetch(string url,Stream output,int limit,Action<int> report)
    {
        ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;
        for (int hop=0;hop<5;hop++)
        {
            var uri = new Uri(url);
            if (uri.Scheme!="https" || !uri.IsDefaultPort ||
                !(uri.Host=="github.com" || uri.Host=="api.github.com" || uri.Host=="release-assets.githubusercontent.com" ||
                  uri.Host=="objects.githubusercontent.com"))
                throw new InvalidDataException("下載位置不在允許的 GitHub 網域內。");
            var req = (HttpWebRequest)WebRequest.Create(uri);
            req.UserAgent = "WC3-ZH/"+Launcher.VersionNumber;
            req.AllowAutoRedirect = false;
            req.Timeout = 15000;
            req.ReadWriteTimeout = 20000;
            using (var response = (HttpWebResponse)req.GetResponse())
            {
                if ((int)response.StatusCode>=300 && (int)response.StatusCode<400)
                {
                    url = new Uri(uri,response.Headers["Location"]).AbsoluteUri;
                    continue;
                }
                if (response.StatusCode!=HttpStatusCode.OK || response.ContentLength>limit)
                    throw new InvalidDataException("GitHub 回應異常或檔案過大。");
                using (var input = response.GetResponseStream())
                {
                    var block = new byte[65536];
                    int n, last=-1;
                    while ((n=input.Read(block,0,block.Length))>0)
                    {
                        if (output.Length+n>limit) throw new InvalidDataException("下載超過預期大小。");
                        output.Write(block,0,n);
                        int percent = (int)(output.Length*90/limit);
                        if (report!=null && last!=percent) report(last=percent);
                    }
                }
                return;
            }
        }
        throw new InvalidDataException("GitHub 重新導向次數過多。");
    }

    internal static OnlineRelease Check()
    {
        using (var data = new MemoryStream())
        {
            Fetch("https://api.github.com/repos/"+Repo+"/releases/latest",data,2*1024*1024,null);
            data.Position=0;
            return Parse(data);
        }
    }

    internal string Download(string parent,Action<int> report)
    {
        if (Version<=new Version(Launcher.VersionNumber)) throw new InvalidOperationException("沒有較新的正式版。");
        string path=Path.Combine(parent,"WC3-"+Guid.NewGuid().ToString("N")+".tmp");
        using (var zip=new FileStream(path,FileMode.CreateNew,FileAccess.ReadWrite,FileShare.None,65536,FileOptions.DeleteOnClose))
        {
            Fetch(Releases+"download/v"+Version+"/"+Name+".zip",zip,size,report);
            string exe=Extract(zip,parent);
            report(100);
            return exe;
        }
    }

    internal string Extract(Stream zip,string parent)
    {
        zip.Position=0;
        using (var sha = new SHA256Cng())
            if (zip.Length!=size || !String.Equals(BitConverter.ToString(sha.ComputeHash(zip)).Replace("-",""),
                    digest,StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("下載不完整或 SHA-256 不符，已停止更新。");
        zip.Position=0;
        string dest=Path.Combine(parent,Name);
        if (Directory.Exists(dest)) throw new IOException("新版資料夾已存在，請直接開啟或另選位置。");
        string stage=Path.Combine(parent,"wc3-"+Guid.NewGuid().ToString("N"));
        Directory.CreateDirectory(stage);
        try
        {
            using (var archive = new ZipArchive(zip,ZipArchiveMode.Read,true))
            {
                long total=0;
                if (archive.Entries.Count>4096) throw new InvalidDataException("套件檔案過多。");
                foreach (var entry in archive.Entries)
                {
                    string name=entry.FullName;
                    if (!(name=="WC3-ZH.exe" || name.StartsWith("Patch/",StringComparison.Ordinal) ||
                        (!name.Contains("/") && (name.EndsWith(".txt") || name.EndsWith(".pdf")))) ||
                        name.Contains("\\") || name.Split('/').Any(s=>s.Length==0 || s.EndsWith(".") ||
                            s.EndsWith(" ") || s.IndexOfAny(Path.GetInvalidFileNameChars())>=0) ||
                        entry.Length>Limit || (total+=entry.Length)>128L*1024*1024)
                        throw new InvalidDataException("套件包含不支援的項目。");
                    string file=Path.Combine(stage,name);
                    Directory.CreateDirectory(Path.GetDirectoryName(file));
                    using (var src=entry.Open())
                    using (var dst=new FileStream(file,FileMode.CreateNew,FileAccess.Write))
                    {
                        var buffer=new byte[32768];
                        int n;
                        while ((n=src.Read(buffer,0,buffer.Length))>0)
                        {
                            if (dst.Length+n>entry.Length) throw new InvalidDataException("解壓縮大小異常。");
                            dst.Write(buffer,0,n);
                        }
                        if (dst.Length!=entry.Length) throw new InvalidDataException("檔案不完整。");
                    }
                }
            }
            var assembly = AssemblyName.GetAssemblyName(Path.Combine(stage,"WC3-ZH.exe"));
            if (assembly.Version.ToString(3)!=Version.ToString() || !File.Exists(Path.Combine(stage,@"Patch\wc3en.dll")))
                throw new InvalidDataException("啟動器版本或套件內容不符。");
            // A scanner may briefly hold the newly extracted EXE open on Windows.
            for (int attempt=0;;attempt++)
            {
                try { Directory.Move(stage,dest); break; }
                catch (IOException ex)
                {
                    int code=ex.HResult & 0xffff;
                    if (attempt>=8 || Directory.Exists(dest) || (code!=5 && code!=32)) throw;
                    System.Threading.Thread.Sleep(250);
                }
            }
            return Path.Combine(dest,"WC3-ZH.exe");
        }
        finally { if (Directory.Exists(stage)) Directory.Delete(stage,true); }
    }
}
