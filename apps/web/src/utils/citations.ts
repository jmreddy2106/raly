export interface CitationInput {
  paper_id: string;
  title: string;
  authors?: string[];
  year?: number | null;
  venue?: string | null;
  publisher?: string | null;
  doi?: string | null;
  arxiv_id?: string | null;
  url?: string | null;
}

function makeCiteKey(item: CitationInput): string {
  const firstAuthor = (item.authors?.[0] || "raly")
    .split(/\s+/)
    .pop()
    ?.toLowerCase()
    .replace(/[^a-z0-9]/g, "") || "raly";
  const yr = item.year ? String(item.year) : "nd";
  const slug = item.paper_id.toLowerCase().replace(/[^a-z0-9]/g, "").slice(-6) || "paper";
  return `${firstAuthor}${yr}${slug}`;
}

export function paperToBibTeX(item: CitationInput): string {
  const key = makeCiteKey(item);
  const authors = item.authors && item.authors.length > 0 ? item.authors.join(" and ") : "Unknown";
  const fields: string[] = [
    `  title = {${item.title}}`,
    `  author = {${authors}}`,
  ];
  if (item.year) fields.push(`  year = {${item.year}}`);
  if (item.venue || item.publisher) fields.push(`  journal = {${item.venue || item.publisher}}`);
  if (item.doi) fields.push(`  doi = {${item.doi}}`);
  if (item.arxiv_id) fields.push(`  eprint = {${item.arxiv_id}}`);
  if (item.url) fields.push(`  url = {${item.url}}`);
  return `@article{${key},\n${fields.join(",\n")}\n}`;
}

export function paperToRIS(item: CitationInput): string {
  const lines: string[] = ["TY  - JOUR", `TI  - ${item.title}`];
  for (const author of item.authors || []) {
    lines.push(`AU  - ${author}`);
  }
  if (item.year) lines.push(`PY  - ${item.year}`);
  if (item.venue || item.publisher) lines.push(`JO  - ${item.venue || item.publisher}`);
  if (item.doi) lines.push(`DO  - ${item.doi}`);
  if (item.url) lines.push(`UR  - ${item.url}`);
  lines.push("ER  - ");
  return lines.join("\n");
}

function triggerDownload(filename: string, content: string, mime: string): void {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function downloadBibTeX(items: CitationInput[], filename = "raly-references.bib"): void {
  const body = items.map(paperToBibTeX).join("\n\n");
  triggerDownload(filename, body, "application/x-bibtex");
}

export function downloadRIS(items: CitationInput[], filename = "raly-references.ris"): void {
  const body = items.map(paperToRIS).join("\n");
  triggerDownload(filename, body, "application/x-research-info-systems");
}
