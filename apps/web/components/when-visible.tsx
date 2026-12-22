// SPDX-FileCopyrightText: 2026 Alethia Labs
// SPDX-License-Identifier: AGPL-3.0-only

"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";

/**
 * Renders `children` once the place they go nears the screen. The act page's structure tree is
 * thousands of rows; drawing it on load cost most of the page's blocking time (docs/DESIGN.md
 * „Performance budget“). Until then a box of `minHeight` holds the place.
 */
export function WhenVisible({ children, minHeight = 400, fallback }: { children: ReactNode; minHeight?: number; fallback?: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (typeof IntersectionObserver === "undefined") {
      const id = window.setTimeout(() => setShown(true), 0);
      return () => window.clearTimeout(id);
    }
    const io = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setShown(true);
          io.disconnect();
        }
      },
      { rootMargin: "600px 0px" },
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return shown ? (
    <>{children}</>
  ) : (
    <div ref={ref} style={{ minHeight }}>
      {fallback}
    </div>
  );
}
