"""Build the deterministic Wildledger zip application using the standard library."""
import ast
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
MEMBERS = ("__init__.py", "__main__.py", "cli.py", "xmlread.py", "records.py", "compare.py",
           "demo.py", "report.py", "template.html", "report.css", "viewer.js")


def build(target):
    def add(name, source):
        if name.endswith(".py"):
            ast.parse(source, name, feature_version=(3, 10))
        info = ZipInfo(name)
        info.create_system = 3
        info.external_attr = 0o100644 << 16
        z.writestr(info, source.encode("utf-8"), compress_type=ZIP_DEFLATED)

    with ZipFile(target, "w") as z:
        notice = ZipInfo("LICENSE")
        notice.create_system = 3
        notice.external_attr = 0o100644 << 16
        z.writestr(notice, (ROOT / "LICENSE").read_bytes(), compress_type=ZIP_DEFLATED)
        add("__main__.py", "from wildledger.cli import entry\nraise SystemExit(entry())\n")
        for name in MEMBERS:
            rel = f"wildledger/{name}"
            add(rel, (ROOT / rel).read_text(encoding="utf-8"))


if __name__ == "__main__":
    dest = ROOT / "releases" / "wildledger-1.0.0.pyz"
    dest.parent.mkdir(exist_ok=True)
    build(dest)
    print(dest.name, dest.stat().st_size, "bytes")
