import { type GradientStop } from "./gradient.ts";
import type { Theme } from "./theme.ts";
import type { Vec3 } from "./palette.ts";
/**
 * Per-column color-scale overrides from the viewer's `columns_config`,
 * patched into the resolved `Theme`'s `seriesPalette` / `gradientStops`
 * fields.
 */
export declare function applyColumnColorOverrides(theme: Theme, columnsConfig: Record<string, any> | undefined, colorColumn: string | null): Theme;
/**
 * Parse a stored `palette` value into the `seriesPalette` shape, or
 * `null` on anything malformed.
 */
export declare function parsePaletteOverride(raw: unknown): Vec3[] | null;
/**
 * Parse a stored `gradient` value into sorted `GradientStop[]`, or
 * `null` on malformed input or fewer than 2 stops.
 */
export declare function parseGradientOverride(raw: unknown): GradientStop[] | null;
