# SPDX-FileCopyrightText: 2026 Alethia Labs
# SPDX-License-Identifier: Apache-2.0
"""OCR of a ДВ issue PDF that has no text layer (the scans of 1990–1992).

Only for :mod:`murtvi.bulk.pre2003`, on a GitHub runner (``poppler-utils``,
``tesseract-ocr`` with ``tesseract-ocr-bul``): each page is rendered at 300 dpi and read
with the Bulgarian model, page segmentation automatic (the issue is set in columns). The
text is used only when the cut passes the same checks as a text layer's
(:func:`murtvi.bulk.pre2003.check`); a law built on it says so (``ocr: true`` in its
recipe). Lines come out one per physical line, an empty line between blocks, as
:func:`murtvi.parse.dvpdf.tsv_text` gives them.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

DPI = 300


def _page(png: Path) -> str:
    proc = subprocess.run(
        ["tesseract", str(png), "-", "-l", "bul", "--psm", "3"],
        capture_output=True,
        check=True,
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
    )
    return proc.stdout.decode("utf-8", errors="replace")


def ocr_text(pdf: Path) -> str:
    """The OCR text of every page of ``pdf``, in page order."""
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(
            ["pdftoppm", "-r", str(DPI), "-gray", "-png", str(pdf), f"{d}/p"],
            check=True,
            capture_output=True,
        )
        pages = sorted(Path(d).glob("p-*.png"))
        with ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
            texts = list(ex.map(_page, pages))
    return "\n\n".join(t.replace("\f", "") for t in texts) + "\n"


__all__ = ["ocr_text"]
