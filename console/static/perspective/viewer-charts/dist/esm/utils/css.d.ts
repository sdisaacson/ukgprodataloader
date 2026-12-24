export declare function parseCSSColorToVec3(colorStr: string): [number, number, number];
/**
 * Format a `[0, 1]`-range RGB triple as a plain `#rrggbb` string.
 */
export declare function vec3ToHexColor(c: [number, number, number]): string;
/**
 * The alpha channel of a CSS color string, `1` when the string carries none.
 */
export declare function parseCSSColorAlpha(colorStr: string): number;
