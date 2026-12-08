import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, it, expect, vi } from "vitest";
import GenerationPanel from "./GenerationPanel";

const forms = [{ id: "anima", display_name: "Anima" }];
const preflight = () => null;

function response(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
  } as Response;
}

function beginGeneration() {
  fireEvent.change(screen.getByLabelText("Workflow"), { target: { value: "anima" } });
  fireEvent.click(screen.getByRole("button", { name: "開始生圖" }));
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

it("recovers a status read using the accepted job ID without resubmitting", async () => {
  vi.useFakeTimers();
  const statuses = [
    response({ detail: "Unavailable" }, 503),
    response({ job_id: "job-recovery", status: "running" }),
    response({
      job_id: "job-recovery",
      status: "failed",
      failure_code: "recording_failed",
      error: "無法存入圖庫",
      failure_hint: "請檢查圖庫的寫入權限",
    }),
  ];
  const fetchMock = vi.fn(async (url: string) => {
    if (url === "/api/generate/") return response({ job_id: "job-recovery", status: "queued" }, 202);
    if (url === "/api/generate/job/job-recovery" && statuses.length) return statuses.shift()!;
    throw new Error("Unexpected request: " + url);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<GenerationPanel forms={forms} positivePrompt="garden" negativePrompt="" preflight={preflight} />);
  beginGeneration();

  await act(async () => {});
  expect(screen.getByText(/重試/)).toBeInTheDocument();
  expect(screen.getByText(/job-recovery/)).toBeInTheDocument();

  await act(async () => { await vi.advanceTimersByTimeAsync(10000); });
  expect(screen.getByRole("alert")).toHaveTextContent("recording_failed");
  expect(screen.getByRole("alert")).toHaveTextContent("請檢查圖庫的寫入權限");
  expect(fetchMock.mock.calls.map(([url]) => url)).toEqual([
    "/api/generate/",
    "/api/generate/job/job-recovery",
    "/api/generate/job/job-recovery",
    "/api/generate/job/job-recovery",
  ]);
});

it("saves the completed canonical PNG after the editor changes", async () => {
  let finishJob!: (data: Response) => void;
  const jobStatus = new Promise<Response>((resolve) => { finishJob = resolve; });
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
    if (url === "/api/generate/") return response({ job_id: "job-capture", status: "queued" }, 202);
    if (url === "/api/generate/job/job-capture") return jobStatus;
    if (url === "/api/gallery/artifacts/303") {
      return response({
        id: 303,
        job_id: "job-capture",
        artifact_type: "image",
        mime_type: "image/png",
        source_node_type: "SaveImage",
        artifact_url: "/gallery/canonical-original.png",
        can_save_as_recipe: true,
      });
    }
    if (url === "/api/recipes/from-artifact") return response({ id: "garden-recipe" }, 201);
    throw new Error("Unexpected request: " + url);
  });
  vi.stubGlobal("fetch", fetchMock);
  const { rerender } = render(
    <GenerationPanel forms={forms} positivePrompt="original garden" negativePrompt="" preflight={preflight} />,
  );
  beginGeneration();
  await waitFor(() => expect(fetchMock).toHaveBeenCalledWith("/api/generate/job/job-capture", expect.anything()));

  rerender(<GenerationPanel forms={forms} positivePrompt="changed editor" negativePrompt="changed negative" preflight={preflight} />);
  await act(async () => finishJob(response({
    job_id: "job-capture",
    status: "completed",
    image_id: 501,
    artifacts: [
      { id: 302, artifact_type: "image", mime_type: "image/png", source_node_type: "PreviewImage" },
      { id: 303, artifact_type: "image", mime_type: "image/png", source_node_type: "SaveImage" },
    ],
  })));

  expect(await screen.findByRole("link", { name: "開啟原圖" })).toHaveAttribute("href", "/gallery/canonical-original.png");
  expect(screen.getByRole("img")).toHaveAttribute("src", "/gallery/canonical-original.png");
  fireEvent.change(screen.getByLabelText("配方 ID"), { target: { value: "garden-recipe" } });
  fireEvent.change(screen.getByLabelText("配方名稱"), { target: { value: "Garden" } });
  fireEvent.click(screen.getByRole("button", { name: "另存配方" }));

  await screen.findByText(/已儲存配方/);
  const saveCalls = fetchMock.mock.calls.filter(([url]) => url === "/api/recipes/from-artifact");
  expect(saveCalls).toHaveLength(1);
  expect(saveCalls[0][1]?.method).toBe("POST");
  expect(JSON.parse(String(saveCalls[0][1]?.body))).toEqual({
    id: "garden-recipe",
    title: "Garden",
    source_artifact_id: 303,
  });
  expect(fetchMock.mock.calls.filter(([url]) => url.includes("/api/gallery/")).map(([url]) => url)).toEqual([
    "/api/gallery/artifacts/303",
  ]);
});
