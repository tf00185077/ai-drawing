import { render, screen, within } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import ReleasePanel from "./ReleasePanel";

vi.mock("../api/release", () => ({
  releaseId: "a".repeat(40), releasePath: "/api/system/release",
}));

afterEach(() => vi.unstubAllGlobals());

it("distinguishes passing, open, failed and unverified operations without granting control", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({
    stage: "partial", enabled: ["generation", "discord", "mcp", "delivery", "patreon"],
    opened: ["generation", "mcp"], admitted: ["generation"],
    checks: [
      { id: "generation", status: "passed" }, { id: "discord", status: "failed", reason: "gateway_offline" },
      { id: "mcp", status: "passed" }, { id: "patreon", status: "passed" },
    ],
  }))));
  render(<ReleasePanel />);
  expect(await screen.findByText("部分開放")).toBeInTheDocument();
  expect(within(screen.getByText("生圖與影片").closest("tr")!).getByText("已開放")).toBeInTheDocument();
  expect(within(screen.getByText("MCP").closest("tr")!).getByText("未開放")).toBeInTheDocument();
  expect(within(screen.getByText("Patreon Skill 檔案").closest("tr")!).getByText("僅檢查檔案")).toBeInTheDocument();
  expect(screen.getByText("開放 1 / 4")).toBeInTheDocument();
  expect(screen.getByText("gateway_offline")).toBeInTheDocument();
  expect(screen.getByText("未驗證")).toBeInTheDocument();
  expect(screen.getAllByRole("button")).toHaveLength(1);
});
