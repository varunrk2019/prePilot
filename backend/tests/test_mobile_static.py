import json
import re
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "app" / "static" / "m"


def test_app_is_served_at_m_with_a_strict_csp(make_client):
    c = make_client()
    r = c.get("/m/")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    assert "<title>PrepPilot</title>" in r.text and 'type="module" src="app.js"' in r.text
    csp = r.headers["content-security-policy"]
    assert "script-src 'self'" in csp and "frame-ancestors 'none'" in csp and "unsafe-eval" not in csp
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "content-security-policy" not in c.get("/health").headers      # only the phone pages get it


def test_root_redirects_to_the_app(make_client):
    r = make_client().get("/", follow_redirects=False)
    assert r.status_code in (302, 307) and r.headers["location"] == "/m/"


def test_manifest_and_service_worker_are_installable(make_client):
    c = make_client()
    m = c.get("/m/manifest.webmanifest")
    assert m.status_code == 200 and "json" in m.headers["content-type"]
    manifest = m.json()
    assert manifest["display"] == "standalone" and manifest["start_url"] == "/m/" and manifest["scope"] == "/m/"
    sizes = {i["sizes"] for i in manifest["icons"]}
    assert {"192x192", "512x512"} <= sizes
    for icon in manifest["icons"]:
        assert c.get("/m/" + icon["src"]).headers["content-type"] == "image/png"
    sw = c.get("/m/sw.js")
    assert sw.status_code == 200 and "javascript" in sw.headers["content-type"]
    assert sw.headers["cache-control"] == "no-cache"


def test_every_module_the_service_worker_precaches_exists():
    sw = (STATIC / "sw.js").read_text()
    raw = re.search(r"const SHELL = (\[.*?\]);", sw, re.S).group(1)
    shell = json.loads(re.sub(r",\s*\]", "]", raw))  # JS allows a trailing comma, JSON does not
    missing = [f for f in shell if f != "./" and not (STATIC / f).is_file()]
    assert missing == []


def test_every_local_import_resolves():
    for js in STATIC.rglob("*.js"):
        for rel in re.findall(r'from "(\.{1,2}/[^"]+)"', js.read_text()):
            assert (js.parent / rel).resolve().is_file(), f"{js.name} imports missing {rel}"


def test_page_never_uses_innerhtml_or_eval():
    # Model output is shown as text only: markup injection must be impossible by construction.
    for js in STATIC.rglob("*.js"):
        src = js.read_text()
        for bad in (".innerHTML", "outerHTML", "insertAdjacentHTML", "eval(", "new Function", "document.write"):
            assert bad not in src, f"{js.name} uses {bad}"


def test_the_api_is_still_protected(make_client):
    c = make_client()
    c.headers.pop("Authorization")
    assert c.get("/sessions").status_code == 401
