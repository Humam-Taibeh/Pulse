"""
The module page header must never cut off its own title.

At 1360px "Maintenance & Security" rendered as "Maintenance & Secu": the
search box and status filter had fixed widths, so when the row ran out of
room the two plain labels were squeezed below their text and clipped.
"""
from __future__ import annotations

import pytest

from conftest import WINDOWS_ONLY, settle
from frontend.menu_structure import CATEGORIES

pytestmark = [WINDOWS_ONLY, pytest.mark.native]


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_titles_and_controls_fit_at_every_width(window, qapp, lang):
    original = window.size()
    original_lang = window._language
    try:
        window._apply_language(lang)
        # ascending on purpose: see the skipped shrink-after-widening case
        # in test_layout_contract.py
        for width in (window.minimumWidth(), 1180, 1360, 1700):
            window.resize(width, 860)
            for index in range(len(CATEGORIES)):
                window.open_category(index)
                settle(qapp, 150)
                page = window.pages[index]
                where = f"module {index} at {width}px ({lang})"

                for label in (page._title, page._tagline):
                    assert label.width() >= label.sizeHint().width(), (
                        f"{where}: {label.text()!r} has {label.width()}px "
                        f"and needs {label.sizeHint().width()}px")

                for control in (page._search_field, page._filter,
                                page._count_chip, page._applied_chip):
                    if not control.isVisible():
                        continue
                    left = control.mapTo(page, control.rect().topLeft()).x()
                    right = control.mapTo(page, control.rect().topRight()).x()
                    assert 0 <= left and right < page.width(), (
                        f"{where}: {control.objectName() or control} spans "
                        f"{left}..{right} of {page.width()}px")
    finally:
        window._apply_language(original_lang)
        window.go_home()
        window.resize(original)
        settle(qapp, 150)
