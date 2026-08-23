import { Fragment, type ReactNode } from "react";

import { parseMarkdown } from "../lib/markdown";

function safeUrl(value: string): string | null {
  try {
    const url = new URL(value);
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : null;
  } catch {
    return null;
  }
}

function renderInline(content: string): ReactNode[] {
  // Split by markdown inline elements but keep the delimiters
  const tokens = content.split(/(`[^`]+`|\*\*[^*]+\*\*|__[^_]+__|\*[^*]+\*|\[[^\]]+\]\([^)]*\))/g);

  return tokens.filter(Boolean).map((token, index) => {
    if (token.startsWith("`") && token.endsWith("`")) {
      return <code key={index}>{token.slice(1, -1)}</code>;
    }
    if ((token.startsWith("**") && token.endsWith("**")) || (token.startsWith("__") && token.endsWith("__"))) {
      return <strong key={index}>{token.slice(2, -2)}</strong>;
    }
    if ((token.startsWith("*") && token.endsWith("*") && token.length > 2) ||
        (token.startsWith("_") && token.endsWith("_") && token.length > 2)) {
      return <em key={index}>{token.slice(1, -1)}</em>;
    }
    const link = token.match(/^\[([^\]]+)\]\(([^)]*)\)$/);
    if (link) {
      const href = safeUrl(link[2]);
      return href
        ? <a key={index} href={href} target="_blank" rel="noreferrer noopener">{link[1]}</a>
        : <Fragment key={index}>{link[1]}</Fragment>;
    }
    return <Fragment key={index}>{token}</Fragment>;
  });
}

export function MarkdownMessage({ content }: { content: string }) {
  const blocks = parseMarkdown(content);

  if (blocks.length === 0) {
    return <div className="markdown-message"><p>{content}</p></div>;
  }

  return (
    <div className="markdown-message">
      {blocks.map((block, index) => {
        switch (block.type) {
          case "heading": {
            const Tag = `h${block.level}` as "h1" | "h2" | "h3";
            return <Tag key={index}>{renderInline(block.content)}</Tag>;
          }
          case "paragraph":
            return <p key={index}>{renderInline(block.content)}</p>;
          case "quote":
            return <blockquote key={index}>{renderInline(block.content)}</blockquote>;
          case "list": {
            const Tag = block.ordered ? "ol" : "ul";
            return (
              <Tag key={index}>
                {block.items.map((item, itemIndex) => (
                  <li key={itemIndex}>{renderInline(item)}</li>
                ))}
              </Tag>
            );
          }
          case "code":
            return (
              <pre key={index} data-language={block.language || undefined}>
                <code>{block.content}</code>
              </pre>
            );
          case "table":
            return (
              <div className="chat-table-scroll" key={index}>
                <table>
                  <thead>
                    <tr>
                      {block.headers.map((header, column) => (
                        <th key={column}>{renderInline(header)}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {block.rows.map((row, rowIndex) => (
                      <tr key={rowIndex}>
                        {row.map((cell, column) => (
                          <td key={column}>{renderInline(cell)}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
        }
      })}
    </div>
  );
}