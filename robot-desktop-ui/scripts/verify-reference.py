"""Compare this skill's Studio sources and release screenshots to the v0.6.3 Git tree."""

import argparse
from pathlib import Path
import re
import subprocess

TAG = "v0.6.3"
REVISION = "0658e38697faf4bc868e7379dd191a49ea4006a6"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
RENDERER = "apps/launcher/renderer/"


def verify(repo):
    def git(*args):
        return subprocess.check_output(["git", "-C", repo, *args])

    def blob(path):
        return git("show", f"{REVISION}:{path}")

    tag = git("rev-parse", TAG + "^{}").decode().strip()
    if tag != REVISION:
        raise SystemExit(f"{TAG} resolves to {tag}, expected {REVISION}")

    css = re.findall(r'<link rel="stylesheet" href="([^/"]+\.css)">', blob(RENDERER + "index.html").decode())
    snapshot = ASSETS / "studio-v0.6.3"
    expected = {file: RENDERER + file for file in css + [
        "gain-live.css", "studio-motion.js", "studio-layout.js", "fonts/OFL.txt",
        "fonts/maple-mono-cn-italic.woff2", "fonts/maple-mono-cn-medium-italic.woff2",
        "fonts/maple-mono-cn-semibold-italic.woff2",
    ]}
    expected.update({"LICENSE": "LICENSE", "licenses/kudu.txt": "packaging/linux/licenses/kudu.txt",
                     "licenses/lucide.txt": "packaging/linux/licenses/lucide.txt"})
    actual = {p.relative_to(snapshot).as_posix() for p in snapshot.rglob("*") if p.is_file()}
    if actual != set(expected) | {"main-window.css"}:
        raise SystemExit(f"Unexpected source inventory: {actual ^ (set(expected) | {'main-window.css'})}")
    for file, source in expected.items():
        if (snapshot / file).read_bytes() != blob(source):
            raise SystemExit(f"Source mismatch: {file}")
    imports = re.findall(r'@import url\("([^"]+)"\);', (snapshot / "main-window.css").read_text())
    if imports != css:
        raise SystemExit("Unexpected main-window stylesheet order")

    images = git("ls-tree", "--name-only", f"{REVISION}:docs/images").decode().splitlines()
    for name in images:
        if name.startswith("launcher-") and name.endswith(".png"):
            if (ASSETS / "theme-previews" / name).read_bytes() != blob("docs/images/" + name):
                raise SystemExit(f"Screenshot mismatch: {name}")
    print(f"{TAG} {REVISION}: sources, release images and CSS cascade match")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="local SerialArm-Core checkout containing v0.6.3")
    verify(parser.parse_args().repo)
