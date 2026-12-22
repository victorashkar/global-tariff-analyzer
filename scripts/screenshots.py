"""Start the app and take the README's screenshots with headless Chrome.

    python scripts/screenshots.py
    python scripts/screenshots.py --chrome /path/to/chrome

Each page in SHOTS is saved in both themes, as docs/screenshots/<name>.png (light) and <name>_dark.png (dark): the
system colour scheme is emulated, which the pages follow when no theme has been picked with the header button. Chrome is found in the usual places or given with
--chrome. It is driven through its DevTools protocol over a pipe, so only the standard library is needed, and a shot
can start at an element (the shipment's worksheet) instead of the top of the page. Nothing is fetched from the
internet: the pages and the map's D3 are served by the local app.
"""
import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from smoke_test import SHIPMENT, free_port, wait_until_up  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "screenshots"
# The two-row scenario worked by hand in docs/HOW_IT_WORKS.md.
SCENARIO = ("country=CHN&group=Textiles+and+Clothing&mode=points&duty=20"
            "&country=VNM&group=Textiles+and+Clothing&mode=points&duty=10")

THEMES = ("light", "dark")
# name, path, element the shot starts at (None: top of the page), width, height
PAGES = [
    ("map", "/", None, 1400, 1000),
    ("shipment", "/shipment?" + SHIPMENT, "#worksheet", 1400, 760),
    ("us_imports", "/us-imports?base=2024&latest=2025", None, 1400, 900),
    ("scenario", "/scenario?" + SCENARIO, None, 1400, 1100),
]
# every page once per theme: (file name, path, element, width, height, theme)
SHOTS = [(name + ("" if theme == "light" else "_" + theme), path, selector, width, height, theme)
         for name, path, selector, width, height in PAGES for theme in THEMES]
MARGIN = 16      # pixels kept above the element a shot starts at
SETTLE_MS = 1500  # time for the map's script to draw after the page has loaded

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
]


def find_chrome(given=None):
    for candidate in ([given] if given else CHROME_CANDIDATES):
        found = candidate if os.path.isfile(candidate) else shutil.which(candidate)
        if found:
            return found
    raise SystemExit("Chrome was not found; pass its path with --chrome")


def clip_for(top, width, height):
    """The area to capture: `height` pixels from MARGIN above the element's top, or from the page top if None."""
    start = 0 if top is None else max(0, int(top) - MARGIN)
    return {"x": 0, "y": start, "width": width, "height": height, "scale": 1}


class Browser:
    """Headless Chrome with its DevTools protocol on file descriptors 3 (commands in) and 4 (replies out)."""

    def __init__(self, chrome, profile):
        to_chrome, self._send = os.pipe()
        self._receive, from_chrome = os.pipe()

        def wire():
            os.dup2(to_chrome, 3)
            os.dup2(from_chrome, 4)

        self.process = subprocess.Popen(
            [chrome, "--headless=new", "--remote-debugging-pipe", "--hide-scrollbars", "--no-first-run",
             "--user-data-dir=%s" % profile, "about:blank"],
            preexec_fn=wire, close_fds=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(to_chrome)
        os.close(from_chrome)
        self._buffer = b""
        self._next_id = 0
        self.session = None

    def _read_message(self):
        while b"\0" not in self._buffer:
            chunk = os.read(self._receive, 1 << 16)
            if not chunk:
                raise SystemExit("Chrome closed its DevTools pipe")
            self._buffer += chunk
        message, self._buffer = self._buffer.split(b"\0", 1)
        return json.loads(message)

    def call(self, method, session=True, **params):
        self._next_id += 1
        message = {"id": self._next_id, "method": method, "params": params}
        if session and self.session:
            message["sessionId"] = self.session
        os.write(self._send, json.dumps(message).encode() + b"\0")
        while True:
            reply = self._read_message()
            if reply.get("id") == self._next_id:
                if "error" in reply:
                    raise SystemExit("%s failed: %s" % (method, reply["error"].get("message")))
                return reply.get("result", {})

    def wait_for(self, event):
        while self._read_message().get("method") != event:
            pass

    def open_tab(self):
        target = self.call("Target.createTarget", session=False, url="about:blank")["targetId"]
        self.session = self.call("Target.attachToTarget", session=False, targetId=target, flatten=True)["sessionId"]
        self.call("Page.enable")

    def evaluate(self, expression):
        return self.call("Runtime.evaluate", expression=expression, awaitPromise=True,
                         returnByValue=True)["result"].get("value")

    def shoot(self, url, selector, width, height, theme="light"):
        self.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1,
                  mobile=False)
        self.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": theme}])
        self.call("Page.navigate", url=url)
        self.wait_for("Page.loadEventFired")
        self.evaluate("new Promise(done => setTimeout(done, %d))" % SETTLE_MS)
        top = None
        if selector:
            top = self.evaluate("(() => { const e = document.querySelector(%s);"
                                " return e ? e.getBoundingClientRect().top + window.scrollY : null; })()"
                                % json.dumps(selector))
            if top is None:
                raise SystemExit("%s has no element %s" % (url, selector))
        shot = self.call("Page.captureScreenshot", format="png", clip=clip_for(top, width, height),
                         captureBeyondViewport=True)
        return base64.b64decode(shot["data"])

    def close(self):
        try:
            self.call("Browser.close", session=False)
        except SystemExit:
            pass  # Chrome may shut the pipe before it answers
        self.process.wait(timeout=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--chrome")
    chrome = find_chrome(parser.parse_args().chrome)
    port = free_port()
    base = "http://127.0.0.1:%d" % port
    server = subprocess.Popen([sys.executable, "-m", "tariffatlas", "--port", str(port)],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    OUT.mkdir(parents=True, exist_ok=True)
    try:
        wait_until_up(server, base)
        with tempfile.TemporaryDirectory() as profile:
            browser = Browser(chrome, profile)
            try:
                browser.open_tab()
                for name, path, selector, width, height, theme in SHOTS:
                    target = OUT / ("%s.png" % name)
                    target.write_bytes(browser.shoot(base + path, selector, width, height, theme))
                    print("saved", target.relative_to(ROOT))
            finally:
                browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)


if __name__ == "__main__":
    main()
