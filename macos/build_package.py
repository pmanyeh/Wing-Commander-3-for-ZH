"""Build a scripts-only Wine installer from a reviewed local Mac release."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
BUILD = HERE.parent / "build"
VERSION = "1.0.1"
ZIP_SHA = "1dd1a0c7702134d1f8c30a6a17a4c1365d5846dab56e13ffe3cc31204b623a45"
DLL_SHA = "b12810dc7793b514ce54409ec04e1d90704a5859b3626fa1541c9279b3e64c5b"
FILES = (
    "1_安裝.command", "2_啟動 中文版.command", "3_啟動 英文版.command",
    "runtime/tools/env.sh", "runtime/tools/swap.sh", "runtime/tools/dependencies.sh",
    "runtime/licenses/README.txt", "安裝與使用說明.html",
)


def patched_digest(data):
    for pattern in ("0fb7431e33f66685c0", "0fb7461e33db895dec6685c0"):
        old = bytes.fromhex(pattern)
        if data.count(old) != 1:
            raise ValueError("Recheck the Wine compatibility patch for this DLL")
        data = data.replace(old, bytes.fromhex("31c09090") + old[4:])
    return sha256(data).hexdigest()


def build(version, expected_zip, expected_dll):
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Expected a numeric release version")
    source = BUILD / "release" / version / f"WC3-ZH-{version}-Mac-AppleSilicon-CrossOver.zip"
    if sha256(source.read_bytes()).hexdigest() != expected_zip:
        raise ValueError("Mac release SHA-256 mismatch")
    with ZipFile(source) as archive:
        dll = archive.read("Patch/wc3en.dll")
        rows = archive.read("Files.tsv").decode().splitlines()
        if "patch\twc3en.dll\t" + sha256(dll).hexdigest() not in rows:
            raise ValueError("DLL does not match Files.tsv")
        if patched_digest(dll) != expected_dll:
            raise ValueError("Patched DLL SHA-256 mismatch")
    name = f"WC3-ZH-{version}-macOS"
    out = BUILD / "macos-package" / (name + ".zip")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    with ZipFile(tmp, "w") as archive:
        for file in FILES:
            text = (HERE / "package" / file).read_text(encoding="utf8")
            text = text.replace("@VERSION@", version).replace("@CHT_SHA@", expected_zip)
            text = text.replace("@DLL_SHA@", expected_dll)
            if re.search(r"@[A-Z_]+@", text) or "com.apple.quarantine" in text:
                raise ValueError(file)
            info = ZipInfo(name + "/" + file)
            info.create_system = 3
            info.external_attr = (0o100755 if file.endswith(".command") else 0o100644) << 16
            archive.writestr(info, text.encode(), compress_type=ZIP_DEFLATED)
    tmp.replace(out)
    digest = sha256(out.read_bytes()).hexdigest()
    out.with_suffix(".zip.sha256").write_bytes(f"{digest}  {out.name}\n".encode())
    print(out, digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", nargs="?", default=VERSION)
    parser.add_argument("zip_sha", nargs="?")
    parser.add_argument("dll_sha", nargs="?")
    args = parser.parse_args()
    if args.version != VERSION and not (args.zip_sha and args.dll_sha):
        parser.error("Supply both the reviewed ZIP and patched DLL hashes for new versions")
    build(args.version, args.zip_sha or ZIP_SHA, args.dll_sha or DLL_SHA)
