// SPDX-FileCopyrightText: 2026 Borislav Borisov
// SPDX-License-Identifier: AGPL-3.0-only

/** `/bg/opengraph-image`, `/en/akt/gpk/twitter-image` …: the home page's image has nothing between
 *  the locale and the file name. */
export function isLocaleImage(pathname: string): boolean {
  return /^\/(bg|en)(\/.+)?\/(opengraph|twitter)-image$/.test(pathname);
}
