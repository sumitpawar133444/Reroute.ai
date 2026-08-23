import { describe, expect, it } from "vitest";

import { parseMarkdown } from "./markdown";

describe("parseMarkdown", () => {
  it("turns a pipe table into headings and rows", () => {
    expect(parseMarkdown("| Route | Status |\n| --- | --- |\n| SIN–RTM | Delayed |"))
      .toEqual([{ type: "table", headers: ["Route", "Status"], rows: [["SIN–RTM", "Delayed"]] }]);
  });

  it("keeps raw HTML as visible text rather than executable markup", () => {
    expect(parseMarkdown("<script>alert('x')</script>"))
      .toEqual([{ type: "paragraph", content: "<script>alert('x')</script>" }]);
  });
});
