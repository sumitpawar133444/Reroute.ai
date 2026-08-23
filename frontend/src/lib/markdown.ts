export type MarkdownBlock =
  | { type: "heading"; level: 1 | 2 | 3; content: string }
  | { type: "paragraph"; content: string }
  | { type: "list"; ordered: boolean; items: string[] }
  | { type: "quote"; content: string }
  | { type: "code"; language: string; content: string }
  | { type: "table"; headers: string[]; rows: string[][] };

const dividerPattern = /^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$/;
const orderedPattern = /^\s*\d+[.)]\s+(.+)$/;
const unorderedPattern = /^\s*[-*+]\s+(.+)$/;
const headingPattern = /^(#{1,3})\s+(.+)$/;

function cells(line: string): string[] {
  return line.trim().replace(/^\||\|$/g, "").split("|").map((cell) => cell.trim());
}

function isTableStart(lines: string[], index: number): boolean {
  return lines[index].includes("|") && dividerPattern.test(lines[index + 1] ?? "");
}

export function parseMarkdown(input: string): MarkdownBlock[] {
  const lines = input.replace(/\r\n?/g, "\n").split("\n");
  const blocks: MarkdownBlock[] = [];
  let index = 0;

  while (index < lines.length) {
    const line = lines[index];
    if (!line.trim()) {
      index += 1;
      continue;
    }

    if (line.startsWith("```")) {
      const language = line.slice(3).trim();
      const codeLines: string[] = [];
      index += 1;
      while (index < lines.length && !lines[index].startsWith("```")) {
        codeLines.push(lines[index]);
        index += 1;
      }
      if (index < lines.length) index += 1;
      blocks.push({ type: "code", language, content: codeLines.join("\n") });
      continue;
    }

    if (isTableStart(lines, index)) {
      const headers = cells(line);
      const rows: string[][] = [];
      index += 2;
      while (index < lines.length && lines[index].includes("|") && lines[index].trim()) {
        const row = cells(lines[index]);
        // Ensure row has same number of columns as headers
        const normalizedRow = headers.map((_, column) => row[column] ?? "");
        rows.push(normalizedRow);
        index += 1;
      }
      blocks.push({ type: "table", headers, rows });
      continue;
    }

    const heading = line.match(headingPattern);
    if (heading) {
      blocks.push({ type: "heading", level: heading[1].length as 1 | 2 | 3, content: heading[2] });
      index += 1;
      continue;
    }

    if (line.startsWith(">")) {
      // Collect multi-line blockquotes
      const quoteLines: string[] = [];
      while (index < lines.length && lines[index].startsWith(">")) {
        quoteLines.push(lines[index].replace(/^>\s?/, ""));
        index += 1;
      }
      blocks.push({ type: "quote", content: quoteLines.join(" ") });
      continue;
    }

    const firstOrdered = line.match(orderedPattern);
    const firstUnordered = line.match(unorderedPattern);
    if (firstOrdered || firstUnordered) {
      const ordered = Boolean(firstOrdered);
      const pattern = ordered ? orderedPattern : unorderedPattern;
      const items: string[] = [];
      while (index < lines.length) {
        const match = lines[index].match(pattern);
        if (!match) break;
        items.push(match[1]);
        index += 1;
      }
      blocks.push({ type: "list", ordered, items });
      continue;
    }

    // Paragraph - collect consecutive non-special lines
    const paragraph: string[] = [line.trim()];
    index += 1;
    while (index < lines.length && lines[index].trim() && !lines[index].startsWith("```") && !isTableStart(lines, index)
      && !headingPattern.test(lines[index]) && !lines[index].startsWith(">") && !orderedPattern.test(lines[index]) && !unorderedPattern.test(lines[index])) {
      paragraph.push(lines[index].trim());
      index += 1;
    }
    blocks.push({ type: "paragraph", content: paragraph.join(" ") });
  }

  return blocks;
}