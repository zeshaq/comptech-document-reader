"""Optional WebKitGTK functional check of a generated local Reader preview."""
import json
from pathlib import Path
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import GLib, Gtk, WebKit2


def check(path, width, height):
    uri = path.resolve(strict=True).as_uri()
    program = Path(__file__).with_name("check-languages.js").read_text(encoding="utf-8")
    window = Gtk.OffscreenWindow()
    window.set_default_size(width, height)
    browser = WebKit2.WebView.new_with_context(WebKit2.WebContext.new_ephemeral())
    window.add(browser)
    requests, results = [], []

    def capture(view, resource, req):
        address = req.get_uri()
        if not address.startswith("data:"):
            requests.append(address == uri)

    def finished(view, result, context):
        try:
            output = view.evaluate_javascript_finish(result).to_string()
            results.append(json.loads(output))
        except (GLib.Error, ValueError):
            pass
        finally:
            Gtk.main_quit()

    def loaded(view, event):
        if event == WebKit2.LoadEvent.FINISHED:
            js = "JSON.stringify([innerWidth,innerHeight," + program + "])"
            view.evaluate_javascript(js, -1, None, None, None, finished, None)

    def expire():
        Gtk.main_quit()
        return GLib.SOURCE_REMOVE

    browser.connect("resource-load-started", capture)
    browser.connect("load-changed", loaded)
    timeout = GLib.timeout_add_seconds(40, expire)
    try:
        window.show_all()
        browser.load_uri(uri)
        Gtk.main()
    finally:
        if GLib.MainContext.default().find_source_by_id(timeout):
            GLib.source_remove(timeout)
        window.destroy()
    if results != [[width, height, {"pages": 15, "selections": 253}]] or requests != [True]:
        raise SystemExit(f"WebKit language check failed at {width} × {height}")
    print(f"WebKit {width} × {height} · 15 samples and 253 selections passed")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Use python3 -B -m ui.check_webkit preview/reader.html")
    for dimensions in [(1366, 820), (390, 844), (320, 568)]:
        check(Path(sys.argv[1]), *dimensions)
