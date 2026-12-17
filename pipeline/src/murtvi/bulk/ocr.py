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


def ocr_pages(pdf: Path, out: Path, keep: str) -> None:
    """For hand-checking: every page's OCR text as ``p-NNN.txt`` under ``out``, the PDF's
    sha256 in ``sha256``, and the image (150 dpi, grey) of each page whose OCR text matches
    the regex ``keep`` as ``p-NNN.png``."""
    import hashlib  # noqa: PLC0415
    import re  # noqa: PLC0415

    out.mkdir(parents=True, exist_ok=True)
    (out / "sha256").write_text(hashlib.sha256(pdf.read_bytes()).hexdigest() + "\n")
    rx = re.compile(keep)
    with tempfile.TemporaryDirectory() as d:
        subprocess.run(
            ["pdftoppm", "-r", str(DPI), "-gray", "-png", str(pdf), f"{d}/p"],
            check=True,
            capture_output=True,
        )
        pages = sorted(Path(d).glob("p-*.png"))
        with ThreadPoolExecutor(max_workers=os.cpu_count() or 2) as ex:
            texts = list(ex.map(_page, pages))
        for k, t in enumerate(texts, 1):
            (out / f"p-{k:03}.txt").write_text(t.replace("\f", ""), encoding="utf-8")
            if rx.search(t):
                subprocess.run(
                    ["pdftoppm", "-r", "150", "-gray", "-png", "-singlefile", "-f", str(k),
                     "-l", str(k), str(pdf), str(out / f"p-{k:03}")],
                    check=True, capture_output=True,
                )  # fmt: skip


__all__ = ["ocr_pages", "ocr_text"]
