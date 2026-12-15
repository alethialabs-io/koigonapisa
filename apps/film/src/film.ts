// The facts and strings as scripts/facts.mjs read them from data/export. src/film.json is
// generated, never edited by hand: run `node scripts/facts.mjs` before a still or a render.
import film from "./film.json";

export const FILM = film;
export const COPY = film.copy;
