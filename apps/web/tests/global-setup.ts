// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

import { createStore, defaultCacheDir, resolveDataDir } from "../lib/data";

/**
 * Build the data layer's cache (catalog, unit lists, search index: lib/data.ts) once, before any
 * test file runs, so no test's own timeout pays for the one pass over every act (about half a
 * minute on the certified export) while other files wait on the cache's lock.
 */
export default function setup() {
  createStore({ dir: resolveDataDir(), cacheDir: defaultCacheDir() });
}
