import type { GradientStopRgb, RGB } from "../../../dist/wasm/perspective-viewer.js";
export type { GradientStopRgb, RGB };
/** A color and the strings derived from it, as `make_color_record` builds them. */
export type ColorRecord = [
    string,
    number,
    number,
    number,
    string,
    string,
    string
];
/** HSL color as `[h, s, l]` with `h` in degrees `[0, 360)` and `s`, `l` in `[0, 1]`. */
export type HSL = [number, number, number];
/** Parse any CSS color string into an `RGB` triple. Tries hex and `rgb()` fast paths, then falls back to a canvas-based parser for named colors, `hsl()`, etc. Results are memoized per input. */
export declare function parseColor(input: string): RGB;
/** Format an `RGB` triple as a `#rrggbb` hex string. Channels are clamped to `[0, 255]`. */
export declare function rgbToHex([r, g, b]: RGB): string;
/**
 * Piecewise-linear color sample over `stops` (sorted by offset) at
 * `t` ∈ [0, 1], clamped to the first/last stop outside their offsets.
 */
export declare function sampleGradientRgb(stops: GradientStopRgb[], t: number): RGB;
/** Convert sRGB to HSL. Output `h` is in degrees `[0, 360)`; `s` and `l` are in `[0, 1]`. */
export declare function rgbToHsl([r, g, b]: RGB): HSL;
/** Convert HSL to sRGB. `h` is wrapped into `[0, 360)`; `s` and `l` are expected in `[0, 1]`. Output channels are rounded to integers in `[0, 255]`. */
export declare function hslToRgb([h, s, l]: HSL): RGB;
/**
 * Blend two `RGB` colors using LRGB (gamma-naive linear) interpolation,
 * matching chroma-js's default `mix` mode. `f` is the weight of `b` in `[0, 1]`
 * (0 returns `a`, 1 returns `b`).
 */
export declare function mixRgb(a: RGB, b: RGB, f?: number): RGB;
/** 50/50 LRGB blend of CSS color `a` with `RGB`-ish triple `b`, returned as `#rrggbb`. */
export declare function blend(a: string, b: number[]): string;
/** Composite a premultiplied-style `RGBA` cell color over `source` (default white) and return the resulting opaque `RGB`. Used to flatten heatmap cells against the background. */
export declare function rgbaToRgb([r, g, b, a]: [number, number, number, number], source?: [number, number, number]): [number, number, number];
/** Pick a readable foreground (`#161616` or `#ffffff`) for the given background using a perceptual luminance threshold. */
export declare function infer_foreground_from_background([r, g, b]: [
    number,
    number,
    number
]): string;
/** Precompute the tuple of derived color strings (RGB channels, gradient, opaque/transparent rgba) cached on the model for a configured plugin color. */
export declare function make_color_record(color: string): ColorRecord;
