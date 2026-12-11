import { describe, expect, it } from "vitest";
import { metricPresentation } from "./presentation";

describe("percentage presentation", () => {
  it("spells out a low bound without implying zero", () => {
    expect(
      metricPresentation({
        value: 0.1,
        unit: "percent",
        rounding: "threshold_bound",
        operator: "lt",
      }),
    ).toEqual({
      number: "0,1",
      bound: "Moins de",
      spoken: "Moins de 0,1 pour cent",
    });
  });
  it("keeps French decimal formatting for a rounded estimate", () => {
    expect(
      metricPresentation({
        value: 7.7,
        unit: "percent",
        rounding: "one_decimal_half_up",
        operator: "eq",
      }),
    ).toEqual({
      number: "7,7",
      bound: "",
      spoken: "7,7 pour cent",
    });
  });
  it("does not imply certainty at the upper end", () => {
    expect(
      metricPresentation({
        value: 99.9,
        unit: "percent",
        rounding: "threshold_bound",
        operator: "gt",
      }).spoken,
    ).toBe("Plus de 99,9 pour cent");
  });
});
