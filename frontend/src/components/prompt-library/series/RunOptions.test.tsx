import { useState } from "react";
import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import type { GenerationForm, RecipeSampling } from "../../../types/api";
import { RunOptions, runOptionError } from "./RunOptions";

const defaults: RecipeSampling = {
  seed_policy: "fixed", seed: "9223372036854775807",
  sampler_name: "euler", scheduler: "normal", steps: 25, cfg: 5, denoise: 1, width: 512, height: 768,
};
const forms: GenerationForm[] = [{
  id: "example", display_name: "Example", model_family: "sdxl",
  recipe: {
    min_loras: 0, max_loras: 0, lora_strength_fields: [], fixed_components: {},
    fields: [
      { name: "seed", kind: "seed", default: "0" },
      { name: "sampler_name", kind: "select", options: ["euler", "dpmpp_2m"] },
      { name: "scheduler", kind: "select", options: ["normal", "karras"] },
      { name: "steps", kind: "number", maximum: 80 },
      { name: "cfg", kind: "number" },
      { name: "denoise", kind: "number" },
      { name: "width", kind: "number" },
      { name: "height", kind: "number" },
    ],
  },
}];

function setup() {
  const changed = vi.fn();
  function Editor() {
    const [value, setValue] = useState<Partial<RecipeSampling>>({});
    return <RunOptions forms={forms} template="example" defaults={defaults} value={value}
      onChange={next => { changed(next); setValue(next); }} />;
  }
  render(<Editor />);
  return changed;
}

it("defaults to random even for a fixed recipe and preserves exact fixed seeds until switched back", () => {
  const changed = setup();
  expect(screen.getByRole("button", { name: "每張隨機 Seed", pressed: true })).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: "固定 Seed" }));
  const seed = screen.getByLabelText("Seed 值");
  expect(seed).toHaveValue("9223372036854775807");
  fireEvent.change(seed, { target: { value: "9223372036854775806" } });
  expect(changed).toHaveBeenLastCalledWith({ seed_policy: "fixed", seed: "9223372036854775806" });
  fireEvent.click(screen.getByRole("button", { name: "每張隨機 Seed" }));
  expect(changed).toHaveBeenLastCalledWith({ seed_policy: "random" });
});

it("supplies an explicit fixed seed when the saved recipe has no seed", () => {
  const changed = vi.fn();
  render(<RunOptions forms={forms} template="example" defaults={{ ...defaults, seed_policy: "random", seed: null }}
    value={{ seed_policy: "random", cfg: 7 }} onChange={changed} />);
  fireEvent.click(screen.getByRole("button", { name: "固定 Seed" }));
  expect(changed).toHaveBeenCalledWith({ seed_policy: "fixed", seed: "0", cfg: 7 });
});

it("overrides only edited sampling parameters and resets to the saved values with a random seed", () => {
  const changed = setup();
  fireEvent.click(screen.getByText(/取樣與尺寸/));
  fireEvent.change(screen.getByLabelText("取樣器"), { target: { value: "dpmpp_2m" } });
  fireEvent.change(screen.getByLabelText("排程器"), { target: { value: "karras" } });
  fireEvent.change(screen.getByLabelText("寬度"), { target: { value: "1024" } });
  fireEvent.change(screen.getByLabelText("去噪"), { target: { value: "0" } });
  expect(changed).toHaveBeenLastCalledWith({ sampler_name: "dpmpp_2m", scheduler: "karras", width: 1024, denoise: 0 });
  fireEvent.click(screen.getByRole("button", { name: "重設本次參數" }));
  expect(changed).toHaveBeenLastCalledWith({ seed_policy: "random" });
  expect(screen.getByLabelText("寬度")).toHaveValue(512);
  expect(screen.getByLabelText("取樣器")).toHaveValue("euler");
});

it("blocks preview while a run-specific seed or workflow number is invalid", () => {
  const error = (value: Partial<RecipeSampling>) => runOptionError(value, forms, "example");
  expect(error(defaults)).toBe("");
  expect(error({ seed_policy: "fixed", seed: "9223372036854775808" })).toContain("Seed");
  expect(error({ steps: 81 })).toContain("步數");
  expect(error({ width: 512.5 })).toContain("寬度");
  expect(error({ height: NaN })).toContain("高度");
  expect(error({ steps: 80, cfg: 4.5, denoise: 0 })).toBe("");
});
