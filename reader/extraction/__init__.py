"""Deterministic, local extraction from already positioned Reader evidence."""
from . import _fields, _tables
from ._page import Page, identifier, require

VERSION = "extraction-v1"


def extract_page(page, width, height, pixels, *, template=None, check=lambda: None):
    """Read one upright greyscale copy and its validated, caller-bound words.

    Omit a selection for automatic detection or pass [] to disable it.
    A deadline or cancellation callback should raise to discard the result.
    See docs/extraction.md for the supported settings and limits.
    """
    require(callable(check))
    check()
    view = Page(page, width, height, pixels, check)
    if template is None:
        template = {}
    else:
        require(type(template) is dict and identifier(template.get("version"))
                and template.keys() <= {"version", "fields", "tables"})
    fields = _fields.settings(view, template["fields"]) if "fields" in template else None
    tables = _tables.settings(view, template["tables"]) if "tables" in template else None
    tables, excluded, warnings = _tables.extract(view, tables)
    fields = _fields.extract(view, fields, excluded)
    check()
    return dict(version=VERSION, page=page["page"], copy_version=page["copy_version"],
                template_version=template.get("version"), fields=fields, tables=tables,
                warnings=warnings)
