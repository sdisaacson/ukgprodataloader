import type { ColumnType } from "@perspective-dev/client";
import { type ColorRecord, type GradientStopRgb } from "./color.ts";
import { type DateFormatConfig, type NumberFormatConfig } from "./native.ts";
export { isMetaColumn } from "./meta_columns.ts";
/** Foreground treatments of an integer / float column. */
export declare const NUMBER_FG_MODES: readonly ["disabled", "color", "bar", "label-bar"];
/** Background treatments of an integer / float column. */
export declare const NUMBER_BG_MODES: readonly ["disabled", "color", "gradient", "pulse"];
/** Foreground and background treatments of a string column. */
export declare const STRING_MODES: readonly ["disabled", "color", "series"];
/** Foreground and background treatments of a date / datetime column. */
export declare const DATETIME_MODES: readonly ["disabled", "color"];
export type NumberFgMode = (typeof NUMBER_FG_MODES)[number];
export type NumberBgMode = (typeof NUMBER_BG_MODES)[number];
export type StringMode = (typeof STRING_MODES)[number];
export type DatetimeMode = (typeof DATETIME_MODES)[number];
/**
 * Every foreground treatment some column type accepts, of which a column
 * accepts `fg_modes_for(type)`.
 */
export type FgMode = NumberFgMode | StringMode | DatetimeMode;
/** Every background treatment some column type accepts, as {@link FgMode}. */
export type BgMode = NumberBgMode | StringMode | DatetimeMode;
/** The `fg_mode` values a column of `type` accepts, empty for boolean. */
export declare function fg_modes_for(type: ColumnType): readonly FgMode[];
/** The `bg_mode` values a column of `type` accepts, empty for boolean. */
export declare function bg_modes_for(type: ColumnType): readonly BgMode[];
/** `raw` as an `fg_mode` a column of `type` accepts, else `undefined`. */
export declare function parse_fg_mode(type: ColumnType, raw: unknown): FgMode | undefined;
/** `raw` as a `bg_mode` a column of `type` accepts, else `undefined`. */
export declare function parse_bg_mode(type: ColumnType, raw: unknown): BgMode | undefined;
/** The `columns_config` keys the cell style handlers and formatters read. */
export interface ColumnStyleConfig {
    fg_mode?: FgMode;
    bg_mode?: BgMode;
    fg_color?: string;
    bg_color?: string;
    fg_gradient?: number;
    bg_gradient?: number;
    link?: boolean;
    date_format?: DateFormatConfig;
    number_format?: NumberFormatConfig;
}
/** The parsed forms of a column's `fg_color` / `bg_color` strings. */
export interface ResolvedColors {
    /** `fg_color` as a single color (string / datetime `"color"` mode). */
    fg_color?: ColorRecord;
    bg_color?: ColorRecord;
    /** `fg_color` as gradient stops (numeric columns), t-ordered. */
    fg_stops?: GradientStopRgb[];
    bg_stops?: GradientStopRgb[];
    /** End colors of `fg_stops` / `bg_stops`: the last stop is positive. */
    pos_fg_color?: ColorRecord;
    neg_fg_color?: ColorRecord;
    pos_bg_color?: ColorRecord;
    neg_bg_color?: ColorRecord;
    /** `fg_color` as a palette (string `"series"` mode), `#rrggbb` each. */
    fg_palette?: string[];
    bg_palette?: string[];
}
/** `T` with its `fg_color` / `bg_color` strings replaced by their parsed forms. */
export type Resolved<T> = Omit<T, "fg_color" | "bg_color"> & ResolvedColors;
/**
 * A column's {@link ColumnStyleConfig} with its `fg_color` / `bg_color` strings
 * parsed once at `restore()`.
 */
export type ResolvedColumnStyle = Resolved<ColumnStyleConfig>;
/** `config` with its color strings parsed into every form a handler reads. */
export declare function resolve_column_style<T extends {
    fg_color?: string;
    bg_color?: string;
}>(config: T): Resolved<T>;
