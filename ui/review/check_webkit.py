"""Optional offscreen WebKitGTK check of the six-page local review trial."""
import json
from pathlib import Path
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import GLib, Gtk, WebKit2


def check(uri, width, height):
    window = Gtk.OffscreenWindow()
    window.set_default_size(width, height)
    browser = WebKit2.WebView.new_with_context(WebKit2.WebContext.new_ephemeral())
    window.add(browser)
    program = Path(__file__).with_name("check-webkit.js").read_text(encoding="utf-8")
    amounts = Path(__file__).with_name("check-amounts.js").read_text(encoding="utf-8")
    issues = Path(__file__).with_name("check-issues.js").read_text(encoding="utf-8")
    requests, results = [], []

    def capture(view, resource, request):
        address = request.get_uri()
        # WebKit supplies its own SVG data URI for the search field's clear button.
        if not address.startswith(("data:image/png;base64,", "data:image/svg+xml;")):
            requests.append(address == uri)

    def finished(view, result):
        try:
            value = view.call_async_javascript_function_finish(result)
            results.append(json.loads(value.to_string()))
        except (GLib.Error, ValueError) as error:
            print(error, file=sys.stderr)
        finally:
            Gtk.main_quit()

    def loaded(view, event):
        if event == WebKit2.LoadEvent.FINISHED:
            body = amounts + "\n" + issues + "\nreturn JSON.stringify(await " + program + ")"
            view.call_async_javascript_function(body, -1, None, None, None, None, finished)

    browser.connect("resource-load-started", capture)
    browser.connect("load-changed", loaded)
    timeout = GLib.timeout_add_seconds(40, Gtk.main_quit)
    try:
        window.show_all()
        browser.load_uri(uri)
        Gtk.main()
    finally:
        if GLib.MainContext.default().find_source_by_id(timeout):
            GLib.source_remove(timeout)
        window.destroy()
    if requests != [True]:
        raise SystemExit(f"Unexpected WebKit resources at {width} × {height}")
    # The script checks selection and suggestion counts against the actual trial variant.
    if len(results) != 1 or len(results[0]) != 7 or results[0][:3] != [width, height, 24]:
        raise SystemExit(f"WebKit review failed at {width} × {height}")
    _, _, _, selections, suggestions, crops, visits = results[0]
    print(f"WebKit {width} × {height} · 24 page views, {selections:,} keyboard selections, "
          f"{suggestions} digit suggestions, {crops} numeric crops, {visits} issue jumps and privacy passed")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Use python3 -B -m ui.review.check_webkit preview/review.html")
    file_uri = Path(sys.argv[1]).resolve(strict=True).as_uri()
    for dimensions in [(1366, 820), (390, 844), (320, 568)]:
        check(file_uri, *dimensions)
