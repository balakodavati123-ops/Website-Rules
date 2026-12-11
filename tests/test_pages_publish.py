"""Every script the dashboard loads must be published with it. docs/payoff.js and docs/flow.js were left off the Pages workflow's
fixed file list on 11 Dec 2026, so the live site loaded them as 404s and the two panels never appeared."""
import fnmatch
import glob
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_every_script_the_page_loads_is_published():
    html = (ROOT / "docs" / "index.html").read_text()
    wf = (ROOT / ".github" / "workflows" / "pages.yml").read_text()
    local = [s for s in re.findall(r'<script src="([^"]+)"', html) if not s.startswith(("http:", "https:", "//"))]
    assert local, "no local scripts found in index.html"
    copied = set()
    for m in re.findall(r"cp ([^\n&]+?) site/", wf):
        for pat in m.split():
            copied |= {Path(p).name for p in glob.glob(str(ROOT / pat))}
    trig = re.search(r"paths: \[([^\]]+)\]", wf).group(1)
    pats = [p.strip().strip('"') for p in trig.split(",")]
    for s in local:
        assert s in copied, f"{s} is loaded by index.html but not copied to the site by pages.yml"
        assert any(fnmatch.fnmatch(f"docs/{s}", p) for p in pats), f"a change to docs/{s} would not redeploy the page"
