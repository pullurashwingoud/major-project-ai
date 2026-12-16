import { describe, expect, it } from "vitest";

function format(value: number | undefined, suffix = "%") {
  return typeof value === "number" && Number.isFinite(value) ? `${value.toFixed(1)}${suffix}` : "—";
}

describe("metric formatting", () => {
  it("formats numeric utilization and throughput", () => {
    expect(format(64.24)).toBe("64.2%");
    expect(format(12, " Mbps")).toBe("12.0 Mbps");
  });
  it("does not display missing or invalid values as metrics", () => {
    expect(format(undefined)).toBe("—");
    expect(format(Number.NaN)).toBe("—");
  });
});
