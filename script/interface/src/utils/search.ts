/** Ranks things by how much they look like what was typed: ignores accents and case, accepts typos and any word order. */

export const normalize = (text: string): string =>
  text
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9\s]/g, " ")
    .replace(/\s+/g, " ")
    .trim();

/** Edit distance between two short words (insert, delete, replace, swap of neighbours). */
function distance(a: string, b: string): number {
  const rows = a.length + 1;
  const cols = b.length + 1;
  const table: number[][] = Array.from({ length: rows }, (_, row) => Array.from({ length: cols }, (_, col) => (row === 0 ? col : col === 0 ? row : 0)));
  for (let i = 1; i < rows; i++) {
    for (let j = 1; j < cols; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      table[i][j] = Math.min(table[i - 1][j] + 1, table[i][j - 1] + 1, table[i - 1][j - 1] + cost);
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) table[i][j] = Math.min(table[i][j], table[i - 2][j - 2] + 1);
    }
  }
  return table[a.length][b.length];
}

const isSubsequence = (needle: string, haystack: string): boolean => {
  let at = 0;
  for (const letter of haystack) if (letter === needle[at]) at += 1;
  return at === needle.length;
};

/** 0 to 1: how well one typed word matches one word of the text. */
function wordScore(token: string, word: string): number {
  if (word === token) return 1;
  if (word.startsWith(token)) return 0.9;
  if (word.includes(token)) return 0.7;
  if (token.length >= 3) {
    // a typo: compare with the same number of letters from the start of the word, and with the whole word
    const allowed = token.length >= 7 ? 2 : 1;
    const gap = Math.min(distance(token, word.slice(0, token.length)), distance(token, word));
    if (gap <= allowed) return 0.6 - gap * 0.1;
    if (isSubsequence(token, word)) return 0.35;
  }
  return 0;
}

/** 0 when the text does not look like the query; higher is more alike. */
export function similarity(query: string, text: string): number {
  const q = normalize(query);
  const t = normalize(text);
  if (!q || !t) return 0;
  if (t === q) return 100;

  const words = t.split(" ");
  const tokens = q.split(" ");
  let total = 0;
  for (const token of tokens) {
    const best = Math.max(...words.map((word) => wordScore(token, word)));
    if (best === 0) return 0; // every typed word has to find something
    total += best;
  }

  let score = (total / tokens.length) * 60;
  if (t.startsWith(q)) score += 30;
  else if (t.includes(q)) score += 20;
  // a shorter title that matches is a closer match than a long one that happens to contain it
  score -= Math.min(words.length, 10) * 0.4;
  return score;
}

export interface Searchable {
  title: string;
  /** Other words that should find it (type, file name...). */
  keywords?: string;
}

/** The items that look like the query, most alike first. */
export function rank<T extends Searchable>(query: string, items: T[], limit = 8): T[] {
  return items
    .map((item) => ({ item, score: Math.max(similarity(query, item.title), similarity(query, `${item.title} ${item.keywords ?? ""}`) * 0.85) }))
    .filter(({ score }) => score > 0)
    .sort((a, b) => b.score - a.score)
    .slice(0, limit)
    .map(({ item }) => item);
}
