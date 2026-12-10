import type { ColumnType } from "@perspective-dev/client";
import type { ThemeStyle } from "./theme_style.ts";
/**
 * Where in the `ViewConfig` a column being configured appears, which is a
 * different axis from its plugin column slot.
 */
export type ColumnRole = "column" | "group_by" | "split_by";
/**
 * A cell of the 3×3 alignment grid: corners `"top-left"` etc., edges
 * `"top"`/`"left"`/`"right"`/`"bottom"`, or `"center"`.
 */
export type Align = "top-left" | "top" | "top-right" | "left" | "center" | "right" | "bottom-left" | "bottom" | "bottom-right";
export declare const ALIGNS: readonly Align[];
/** CSS generic font families, which are never quoted when applied. */
export declare const GENERIC_FONT_FAMILIES: readonly string[];
/** The CSS `font-family` value for a `font_family` config value. */
export declare function css_font_family(family: string): string;
export type ControlSpec = Record<string, unknown> & {
    kind: string;
};
export interface ColumnConfigSchema {
    fields: ControlSpec[];
}
/**
 * A column's `date_format` / `number_format` controls, which are the only ones
 * that apply to a value rendered as a pivot label rather than a cell.
 */
export declare function format_fields(type: ColumnType): ControlSpec[];
/**
 * The `"color"` group of a column of `type`: its `fg_mode` / `bg_mode`
 * selectors and the value controls `current_value`'s modes gate in, or
 * `undefined` for a type with no modes.
 */
export declare function color_group(type: ColumnType, current_value: Record<string, unknown> | null, theme: () => ThemeStyle): ControlSpec | undefined;
