import { renderToStaticMarkup } from "react-dom/server";
import { expect, it } from "vitest";

import { MarkdownMessage } from "./MarkdownMessage";

it("renders a table with column headings", () => {
  const markup = renderToStaticMarkup(
    <MarkdownMessage content={"| Route | Status |\n| --- | --- |\n| SIN–RTM | Delayed |"} />,
  );

  expect(markup).toContain("<th>Route</th>");
  expect(markup).toContain("<td>Delayed</td>");
});
