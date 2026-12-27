import json, datetime, sys
from pathlib import Path

r = json.loads(Path("RELEASE.json").read_text())
v = r["version"]
deb = v.replace("-", "~")
if len(sys.argv) > 1:
    print(
        {
            "deb": deb,
            "tag": "v" + v,
            "title": r["name"] + " " + v.replace(".0-beta.", " Beta "),
            "channel": r["channel"],
            "version": v,
        }[sys.argv[1]]
    )
else:
    date = datetime.date.fromisoformat(r["date"]).strftime("%a, %d %b %Y")
    maint = next(
        x[12:]
        for x in Path("debian/control").read_text().splitlines()
        if x.startswith("Maintainer: ")
    )
    Path("debian/changelog").write_text(
        f"flashkit ({deb}) unstable; urgency=medium\n\n  * Redesign image selection and improve target handling.\n\n -- {maint}  {date} 00:00:00 +0000\n"
    )
    for source, dest in [
        ("data/meta.xml.in", "data/io.github.nullxdead.FlashKit.metainfo.xml"),
        ("snap/template.in", "snap/snapcraft.yaml"),
    ]:
        Path(dest).write_text(
            Path(source)
            .read_text()
            .replace("@VERSION@", v)
            .replace("@DATE@", r["date"])
        )
