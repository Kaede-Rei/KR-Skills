"""Check the active Studio reference or the historic v0.6.3 snapshot."""

import argparse
from pathlib import Path
import re
import struct
import subprocess

CURRENT = "6b36ad7462cffc10ee899f110559ca683c4a486c"
TAG = "v0.6.3"
HISTORICAL = "0658e38697faf4bc868e7379dd191a49ea4006a6"
ASSETS = Path(__file__).resolve().parents[1] / "assets"
RENDERER = "apps/launcher/renderer/"


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args])


def verify_current(repo):
    sources = git(repo, "ls-tree", "-r", "--name-only", CURRENT, "--", "apps/launcher").decode().splitlines()
    paths = [
        RENDERER + name for name in (
            "index.html", "app.js", "styles.css", "studio.css", "studio-parameters.css",
            "studio-onboarding.css", "studio-motion.js", "studio-layout.js", "studio-workspaces.js",
            "studio-stations.js", "station-workbench.js", "model-view.js", "studio-commissioning-feedback.js",
        )
    ] + ["apps/launcher/backend/" + name for name in ("commissioning.py", "profile_library.py", "workspace_scene.py")]
    paths += ["apps/launcher/scripts/" + name for name in (
        "verify-workspace-navigation.cjs", "verify-layout-controls.cjs", "verify-parameter-center.cjs",
        "verify-profile-layout.cjs", "verify-model-lifecycle.cjs", "render-studio-ui.cjs",
        "verify_workspace_scene.py", "verify_native_session.py",
    )]
    if missing := set(paths) - set(sources):
        raise SystemExit(f"Missing Studio source at {CURRENT}: {sorted(missing)}")

    captures = ASSETS / "studio-main"
    if CURRENT not in (captures / "README.md").read_text():
        raise SystemExit("The current screenshot provenance must name the reference commit")
    expected = {
        "parameters-mapping-wide.png": (1400, 900),
        "parameters-mapping-narrow.png": (1000, 720),
        "commissioning.png": (1400, 900),
        "position-limits.png": (1400, 900),
        "parameter-review.png": (1340, 820),
        "gravity-permission.png": (1400, 900),
        "model-view.png": (1400, 900),
        "csp-response.png": (1400, 900),
    }
    for file, size in expected.items():
        with (captures / file).open("rb") as screenshot:
            header = screenshot.read(24)
        if len(header) != 24 or header[:16] != b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR":
            raise SystemExit(f"Invalid PNG header: {file}")
        if struct.unpack(">II", header[16:24]) != size:
            raise SystemExit(f"Unexpected screenshot dimensions: {file}")
    print(f"Studio main {CURRENT}: {len(paths)} source paths and {len(expected)} screenshot dimensions match")


def verify_historical(repo):
    def blob(path):
        return git(repo, "show", f"{HISTORICAL}:{path}")

    tag = git(repo, "rev-parse", TAG + "^{}").decode().strip()
    if tag != HISTORICAL:
        raise SystemExit(f"{TAG} resolves to {tag}, expected {HISTORICAL}")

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

    images = git(repo, "ls-tree", "--name-only", f"{HISTORICAL}:docs/images").decode().splitlines()
    for name in images:
        if name.startswith("launcher-") and name.endswith(".png"):
            if (ASSETS / "theme-previews" / name).read_bytes() != blob("docs/images/" + name):
                raise SystemExit(f"Screenshot mismatch: {name}")
    print(f"{TAG} {HISTORICAL}: sources, release images and CSS cascade match")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", help="local SerialArm-Core checkout containing the reference commit")
    parser.add_argument("--historical", action="store_true", help="compare the v0.6.3 asset snapshot")
    args = parser.parse_args()
    (verify_historical if args.historical else verify_current)(args.repo)
