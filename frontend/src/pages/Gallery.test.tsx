import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import Gallery from "./Gallery";

function response(data: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => data,
    text: async () => JSON.stringify(data),
  } as Response;
}

const item = {
  id: 42,
  image_path: "image.png",
  checkpoint: "model.safetensors",
  lora: null,
  seed: 1,
  steps: 20,
  cfg: 7,
  prompt: "cat",
  negative_prompt: null,
  created_at: "2026-07-31T00:00:00",
};

afterEach(() => {
  sessionStorage.clear();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("Gallery publishing filters", () => {
  function galleryResults({ conflict = false } = {}) {
    let removed = false;
    const reads: URLSearchParams[] = [];
    const writes: unknown[] = [];
    vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
      if (init?.method === "POST") {
        const body = JSON.parse(String(init.body));
        writes.push(body);
        if (conflict && writes.length === 1) {
          return response({ error: { code: "scope_changed", message: "批次已更新", hint: "請重新確認" } }, 409);
        }
        if (url.endsWith("/withdraw")) removed = true;
        return response({
          image_ids: body.image_ids, captured_batches: { 5: "2026-12-16T09:03:07+08:00" }, folder_error: "file_locked",
        });
      }
      const query = new URL(url, location.origin).searchParams;
      reads.push(query);
      const status = query.get("publish_status");
      const batch = query.get("batch_id");
      const chosen = batch === "5";
      const total = batch === "8" ? 0 : chosen ? (removed ? 20 : 21) : 45;
      const offset = Number(query.get("offset"));
      const checked = query.get("checked_ids")?.split(",").map(Number);
      const publish_state = {
        approved: true, batch_id: 5, published: false, previous_batch_id: 3,
        captured_at: "2026-12-16T09:03:07+08:00", verification_pending: true,
      };
      return response({
        items: total ? [{ ...item, id: offset ? 63 : 42, publish_state }] : [], total,
        matching_ids: checked?.filter((id) => !conflict || !writes.length || id !== 42).reverse(),
        status_counts: { all: 100, unapproved: 15, approved: 20, batched: removed ? 44 : 45, published: 20 },
        batches: status === "batched" ? [
          { id: 5, name: "海邊", count: removed ? 20 : 21, status: "ready" },
          { id: 8, name: null, count: 0, status: "draft" },
        ] : [],
      });
    }));
    return { reads, writes };
  }

  const chooseBatch = async () => {
    fireEvent.click(await screen.findByRole("button", { name: "已有批次 45" }));
    const batch = await screen.findByRole("combobox", { name: "篩選批次" });
    await screen.findByRole("option", { name: "#8 未命名 · 0 張 · 草稿" });
    fireEvent.change(batch, { target: { value: "5" } });
    await screen.findByText("共 21 張");
  };

  it("keeps one status, optional batch and page on return, then clears the batch on a status switch", async () => {
    const { reads, writes } = galleryResults();
    const { unmount } = render(<Gallery />);
    expect(await screen.findByRole("button", { name: "全部 100" })).toHaveAttribute("aria-pressed", "true");
    fireEvent.change(screen.getByPlaceholderText("篩選 LoRA"), { target: { value: "花" } });
    await chooseBatch();
    fireEvent.click(screen.getByRole("button", { name: "下一頁" }));
    await screen.findByLabelText("選取 #63");
    unmount();
    render(<Gallery />);
    expect(await screen.findByLabelText("選取 #63")).toBeInTheDocument();
    expect(Object.fromEntries(reads[reads.length - 1])).toMatchObject({
      lora: "花", limit: "20", offset: "20", publish_status: "batched", batch_id: "5",
    });
    expect(screen.getByRole("link", { name: /曾發布於 #3/ })).toHaveAttribute("href", "/publishing#history-3");
    expect(screen.getByText(/待核對/)).toBeInTheDocument();
    expect(screen.getByText(/09:03:07/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "已發布 20" }));
    await screen.findByLabelText("選取 #42");
    expect(screen.getByRole("combobox", { name: "篩選批次" })).toHaveValue("");
    expect(reads[reads.length - 1].has("batch_id")).toBe(false);
    expect(writes).toEqual([]);
  });

  it("retains checked order across pages and never uses a browsing filter as approval destination", async () => {
    const { reads, writes } = galleryResults();
    render(<Gallery />);
    await chooseBatch();
    fireEvent.click(screen.getByLabelText("選取 #42"));
    fireEvent.click(screen.getByRole("button", { name: "下一頁" }));
    fireEvent.click(await screen.findByLabelText("選取 #63"));
    fireEvent.click(screen.getByRole("button", { name: "重新整理" }));
    await screen.findByText("已選 2 張");
    expect(reads.map((q) => q.get("checked_ids")).filter(Boolean)).toEqual(["42", "42,63"]);
    fireEvent.click(screen.getByRole("button", { name: "核准選取" }));
    fireEvent.click(screen.getByRole("button", { name: "確認核准" }));
    await waitFor(() => expect(writes).toEqual([{
      image_ids: [42, 63], via: "web", expected_scope: { publish_status: "batched", batch_id: 5 },
    }]));
    expect(await screen.findByText("已選 0 張")).toBeInTheDocument();
  });

  it("drops checked images moved out of scope on conflict before another withdrawal", async () => {
    const { writes } = galleryResults({ conflict: true });
    render(<Gallery />);
    await chooseBatch();
    fireEvent.click(screen.getByLabelText("選取 #42"));
    fireEvent.click(screen.getByRole("button", { name: "下一頁" }));
    fireEvent.click(await screen.findByLabelText("選取 #63"));
    fireEvent.click(screen.getByRole("button", { name: "撤回選取" }));
    await screen.findByText(/請重新確認/);
    expect(screen.getByText("已選 1 張")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "撤回選取" }));
    const expected_scope = { publish_status: "batched", batch_id: 5 };
    await waitFor(() => expect(writes).toEqual([
      { image_ids: [42, 63], expected_scope }, { image_ids: [63], expected_scope },
    ]));
  });

  it("allows cancelling or clearing a checked selection before switching to an empty batch", async () => {
    const { reads, writes } = galleryResults();
    const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
    render(<Gallery />);
    await chooseBatch();
    fireEvent.click(screen.getByLabelText("選取 #42"));
    const batch = screen.getByRole("combobox", { name: "篩選批次" });
    const changeBatch = () => fireEvent.change(batch, { target: { value: "8" } });
    changeBatch();
    expect(screen.getByLabelText("選取 #42")).toBeChecked();
    expect(batch).toHaveValue("5");
    changeBatch();
    await screen.findByText("共 0 張");
    expect(batch).toHaveValue("8");
    expect(screen.getByRole("button", { name: "核准選取" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "顯示全部批次" }));
    await screen.findByText("共 45 張");
    expect(confirm).toHaveBeenCalledTimes(2);
    expect(reads[reads.length - 1].has("batch_id")).toBe(false);
    expect(writes).toEqual([]);
  });

  it("reloads counts and fills the last valid page after a withdrawal", async () => {
    const { reads } = galleryResults();
    render(<Gallery />);
    await chooseBatch();
    fireEvent.click(screen.getByRole("button", { name: "下一頁" }));
    await screen.findByLabelText("選取 #63");
    fireEvent.click(screen.getByRole("button", { name: "撤回核准" }));
    expect(await screen.findByLabelText("選取 #42")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "已有批次 44" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByText("共 20 張")).toBeInTheDocument();
    expect(screen.getByText(/批次 #5 已於 2026-12-16 09:03:07 擷取/)).toHaveTextContent(/file_locked/);
    expect(Object.fromEntries(reads[reads.length - 1])).toMatchObject({ batch_id: "5", offset: "0" });
  });
});

describe("Gallery bulk approval", () => {
  const approval = { image_ids: [73, 42], via: "web" };
  const confirm = () => screen.getByRole("button", { name: "確認核准" });

  async function openApproval({ conflict = false, noDrafts = false } = {}) {
    const writes: unknown[] = [];
    const batches = ["ready", "draft", "failed", "published", "publishing", "needs_check"].map(
      (status, i) => ({ id: i + 7, name: status === "draft" ? "Hana" : "Unavailable", status, image_ids: [] }),
    );
    vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
      if (url.startsWith("/api/gallery/?")) {
        const publish_state = conflict && writes.length
          ? { approved: true, batch_id: 25, published: false }
          : null;
        return response({ items: [item, { ...item, id: 73, publish_state }], total: 2 });
      }
      if (url === "/api/publishing/state" && init?.method === "GET") {
        return response({ batches: noDrafts ? [] : batches });
      }
      const body = init?.body ? JSON.parse(String(init.body)) : {};
      writes.push({ url, method: init?.method, body });
      if (conflict) return response({
        error: { code: "image_in_other_batch", message: "已有批次", hint: "請確認原批次" },
      }, 409);
      const batch = body.new_batch_name
        ? { id: 14, name: body.new_batch_name, status: "draft" }
        : batches.find(b => b.id === body.batch_id);
      return response({ image_ids: body.image_ids, batch: batch && { ...batch, image_ids: body.image_ids } });
    }));
    render(<Gallery />);
    fireEvent.click(await screen.findByLabelText("選取 #73"));
    fireEvent.click(screen.getByLabelText("選取 #42"));
    fireEvent.click(screen.getByRole("button", { name: "核准選取" }));
    expect(screen.getByRole("dialog", { name: "核准選取圖片" })).toBeInTheDocument();
    return writes;
  }

  async function submit(writes: unknown[], destination = {}) {
    fireEvent.click(confirm());
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(writes).toEqual([{
      url: "/api/publishing/approvals", method: "POST", body: { ...approval, ...destination },
    }]);
    expect(await screen.findByLabelText("選取 #73")).not.toBeChecked();
  }

  it("cancels without approving or clearing the selection", async () => {
    const writes = await openApproval();
    fireEvent.click(screen.getByRole("button", { name: "取消" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(screen.getByLabelText("選取 #73")).toBeChecked();
    expect(writes).toEqual([]);
  });

  it("defaults to approval without a batch", async () => {
    const writes = await openApproval();
    expect(screen.getByRole("radio", { name: "僅核准圖片" })).toBeChecked();
    await submit(writes);
  });

  it("requires a name and creates a batch in selection order with one approval", async () => {
    const writes = await openApproval();
    fireEvent.click(screen.getByRole("radio", { name: "建立新批次" }));
    const name = screen.getByRole("textbox", { name: "批次名稱" });
    fireEvent.change(name, { target: { value: "   " } });
    expect(confirm()).toBeDisabled();
    fireEvent.change(name, { target: { value: "  春日  " } });
    await submit(writes, { new_batch_name: "春日" });
  });

  it("offers only existing drafts and submits the chosen batch ID", async () => {
    const writes = await openApproval();
    fireEvent.click(screen.getByRole("radio", { name: "加入現有草稿批次" }));
    expect(await screen.findByRole("option", { name: /Hana/ })).toBeInTheDocument();
    expect(screen.queryAllByRole("option", { name: /Unavailable/ })).toHaveLength(0);
    fireEvent.change(screen.getByRole("combobox", { name: "草稿批次" }), { target: { value: "8" } });
    await submit(writes, { batch_id: 8 });
  });

  it("prevents submission without a draft and lets the user switch to a new batch", async () => {
    const writes = await openApproval({ noDrafts: true });
    fireEvent.click(screen.getByRole("radio", { name: "加入現有草稿批次" }));
    expect(await screen.findByText(/目前沒有草稿批次/)).toBeInTheDocument();
    expect(confirm()).toBeDisabled();
    fireEvent.click(screen.getByRole("radio", { name: "建立新批次" }));
    fireEvent.change(screen.getByRole("textbox", { name: "批次名稱" }), { target: { value: "春日" } });
    await submit(writes, { new_batch_name: "春日" });
  });

  it("refreshes badges without losing the selection or recovery hint after a conflict", async () => {
    const writes = await openApproval({ conflict: true });
    fireEvent.click(screen.getByRole("radio", { name: "建立新批次" }));
    fireEvent.change(screen.getByRole("textbox", { name: "批次名稱" }), { target: { value: "春日" } });
    fireEvent.click(confirm());
    expect(await screen.findByText(/請確認原批次/)).toBeInTheDocument();
    expect(await screen.findByText("批次 #25")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "批次名稱" })).toHaveValue("春日");
    expect(await screen.findByLabelText("選取 #73")).toBeChecked();
    expect(screen.getByLabelText("選取 #42")).toBeChecked();
    expect(writes).toHaveLength(1);
  });

  it("protects the selection while a single image approval is pending", async () => {
    let complete: (value: Response) => void;
    const pending = new Promise<Response>((resolve) => { complete = resolve; });
    vi.stubGlobal("fetch", vi.fn(async (url: string) =>
      url.startsWith("/api/gallery/?")
        ? response({ items: [item, { ...item, id: 73 }], total: 2 })
        : pending,
    ));
    render(<Gallery />);
    fireEvent.click(await screen.findByLabelText("選取 #73"));
    fireEvent.click(screen.getAllByRole("button", { name: "核准發佈" })[0]);
    expect(screen.getByRole("button", { name: "核准選取" })).toBeDisabled();
    complete(response({ image_ids: [42] }));
    await waitFor(() => expect(screen.getByRole("button", { name: "核准選取" })).toBeEnabled());
    expect(screen.getByLabelText("選取 #73")).toBeChecked();
  });
});

describe("Gallery rerun execution target", () => {
  it("defaults to local and lets the user rerun on the Windows worker", async () => {
    const fetchMock = vi.fn(async (url: string, _init?: RequestInit) =>
      url.includes("/rerun")
        ? response({ job_id: "rerun-1", status: "queued" }, 202)
        : response({ items: [item], total: 1 }),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(<Gallery />);

    fireEvent.click(await screen.findByRole("button", { name: /cat/ }));
    expect(screen.getByLabelText("執行位置")).toHaveValue("local");
    fireEvent.change(screen.getByLabelText("執行位置"), { target: { value: "worker" } });
    fireEvent.click(screen.getByRole("button", { name: "一鍵重現" }));

    await waitFor(() => expect(fetchMock.mock.calls.some(([url]) => url === "/api/gallery/42/rerun")).toBe(true));
    const call = fetchMock.mock.calls.find(([url]) => url === "/api/gallery/42/rerun") as [string, RequestInit];
    expect(call[1].headers).toEqual({ "Content-Type": "application/json" });
    expect(JSON.parse(String(call[1].body))).toEqual({ execution_target: "worker" });
  });
});


describe("Gallery exact seed display", () => {
  it.each([
    ["1224040850519066617", "1224040850519066617"],
    ["9007199254740991", "9007199254740991"],
    ["9007199254740992", "9007199254740992"],
    ["9007199254740993", "9007199254740993"],
    ["9223372036854775807", "9223372036854775807"],
    ["18446744073709551615", "18446744073709551615"],
    ["-9223372036854775808", "-9223372036854775808"],
    ["-1", "-1"],
    ["0", "0"],
    ["null", null],
  ])("preserves raw seed %s through fetch, selection and display", async (token, expected) => {
    const raw = JSON.stringify({ items: [item], total: 1 }).replace('"seed":1,', `"seed":${token},`);
    vi.stubGlobal("fetch", vi.fn(async () => ({
      ok: true, status: 200,
      text: async () => raw,
      json: async () => JSON.parse(raw),
    })));
    render(<Gallery />);
    fireEvent.click(await screen.findByRole("button", { name: /cat/ }));
    const seedLabel = screen.queryByText("Seed:");
    if (expected === null) expect(seedLabel).toBeNull();
    else expect(seedLabel?.nextElementSibling?.textContent).toBe(expected);
  });
});


describe("Gallery seed token boundaries", () => {
  it("keeps seed-like prompt text, escaped quotes and other parameters intact", async () => {
    const prompt = 'cat \"seed\":1224040850519066617 and \\ paths';
    const raw = JSON.stringify({ items: [{ ...item, prompt, cfg: 7.5 }], total: 1 })
      .replace('"seed":1,', '"seed":1224040850519066617,');
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, status: 200, text: async () => raw, json: async () => JSON.parse(raw) })));
    render(<Gallery />);
    fireEvent.click(await screen.findByRole("button", { name: /cat/ }));
    expect(screen.getByText(prompt)).toBeInTheDocument();
    expect(screen.getByText("Seed:").nextElementSibling?.textContent).toBe("1224040850519066617");
    expect(screen.getByText("CFG:").nextElementSibling?.textContent).toBe("7.5");
  });
  it.each(["true", "1.5", "1e30", "{}"])("reports invalid integer seed %s instead of displaying a guessed value", async token => {
    const raw = JSON.stringify({ items: [item], total: 1 }).replace('"seed":1,', `"seed":${token},`);
    vi.stubGlobal("fetch", vi.fn(async () => ({ ok: true, status: 200, text: async () => raw, json: async () => JSON.parse(raw) })));
    render(<Gallery />);
    expect(await screen.findByText(/Invalid Gallery seed/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /cat/ })).toBeNull();
  });
});
