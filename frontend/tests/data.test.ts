import { describe, expect, it } from "vitest";
import {
  aggregate,
  comparison,
  historyCsv,
  measurementPoints,
  number,
  safeCsvCell,
} from "../src/lib/data";
import type { Measurement, Model, Metric } from "../src/lib/types";

describe("scientific presentation boundaries", () => {
  it("inserts only null chart breaks across absent time intervals", () => {
    const rows = [
      { observed_at: "2026-12-01T00:00:00Z", value: 12 },
      { observed_at: "2026-12-01T04:00:00Z", value: 18 },
    ] as Measurement[];
    expect(measurementPoints(rows)).toEqual([
      { at: "2026-12-01T00:00:00Z", value: 12 },
      { at: "2026-12-01T01:00:00.000Z", value: null },
      { at: "2026-12-01T04:00:00Z", value: 18 },
    ]);
  });
  it("does not substitute numbers for missing or nonfinite values", () => {
    expect(number(null)).toBe("—");
    expect(number(NaN)).toBe("—");
    expect(number(-1.94, 2)).toBe("-1.94");
  });
  it("groups by local calendar date and counts only present samples", () => {
    const result = aggregate(
      [
        { at: "2026-10-01T20:00:00Z", value: 12 },
        { at: "2026-10-02T01:00:00Z", value: 18 },
        { at: "2026-10-02T02:00:00Z", value: null },
      ],
      "day",
      "Asia/Kolkata",
    );
    expect(result).toEqual([{ at: "2026-10-02", value: 15, count: 2 }]);
  });
  it("keeps entirely missing periods null instead of zero", () => {
    expect(
      aggregate(
        [{ at: "2026-10-01T00:00:00Z", value: null }],
        "month",
        "Asia/Kolkata",
      )[0],
    ).toEqual({ at: "2026-10", value: null, count: 0 });
  });
  it("uses Monday-based weekly boundaries across month changes", () => {
    expect(
      aggregate(
        [{ at: "2026-11-01T00:00:00Z", value: 3 }],
        "week",
        "Asia/Kolkata",
      )[0].at,
    ).toBe("2026-10-26");
  });
  it("escapes spreadsheet formulas and quote characters in export", () => {
    expect(safeCsvCell(' =HYPERLINK("x")')).toBe('"\' =HYPERLINK(""x"")"');
    expect(safeCsvCell("@cmd")).toBe('"\'@cmd"');
  });
  it("exports null values, timestamps, kind, quality and source without invented values", () => {
    const fixture = {
      observed_at: "2026-01-01T00:00:00Z",
      value: null,
      unit: "µg/m³",
      period_start: "start",
      period_end: "end",
      timestamp_semantics: "instantaneous",
      quality_flags: ["TEST_ONLY"],
      status: "missing",
      provenance: {
        kind: "modelled_estimate",
        source_name: "EXPLICIT TEST FIXTURE",
        retrieved_at: "retrieved",
      },
    } as Measurement;
    const csv = historyCsv([fixture]);
    expect(csv).toContain("modelled_estimate");
    expect(csv).toContain("EXPLICIT TEST FIXTURE");
    expect(csv).toContain("TEST_ONLY");
    expect(csv).not.toContain("null");
  });
  it("never joins metrics across dataset identities", () => {
    const models = [
      { version: "a", dataset_version_id: "one" },
      { version: "b", dataset_version_id: "two" },
    ] as Model[];
    const metrics = [
      {
        model_version: "a",
        dataset_version_id: "one",
        metric: "mae",
        value: 7,
      },
      {
        model_version: "a",
        dataset_version_id: "two",
        metric: "mae",
        value: 1,
      },
    ] as Metric[];
    expect(comparison(models, metrics, "one")).toHaveLength(1);
    expect(comparison(models, metrics, "one")[0].metrics.mae.value).toBe(7);
  });
});
