// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import { chat } from "./api";
import { ChatAssistant } from "./ChatAssistant";

vi.mock("./api", () => ({ chat: vi.fn() }));

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

it("submits a suggested prompt", async () => {
  const user = userEvent.setup();
  vi.mocked(chat).mockResolvedValue({ answer: "Current network health is 96%.", intent: "dashboard", record_ids: [], read_only: true });
  render(<ChatAssistant />);

  await user.click(screen.getByRole("button", { name: /open control tower assistant/i }));
  await user.click(screen.getByRole("button", { name: "Dashboard summary" }));

  expect(chat).toHaveBeenCalledWith("Dashboard summary");
});

it("offers retry after a request fails", async () => {
  const user = userEvent.setup();
  vi.mocked(chat).mockRejectedValueOnce(new Error("Service unavailable"));
  render(<ChatAssistant />);

  await user.click(screen.getByRole("button", { name: /open control tower assistant/i }));
  await user.type(screen.getByRole("textbox", { name: /chat input/i }), "Show open incidents");
  await user.click(screen.getByRole("button", { name: /send/i }));

  expect(await screen.findByRole("button", { name: /retry/i })).toBeTruthy();
});
