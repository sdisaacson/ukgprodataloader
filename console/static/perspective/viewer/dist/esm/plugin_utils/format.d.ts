import type { ColumnType } from "@perspective-dev/client";
import { type DateFormatConfig, type Formatter, type NumberFormatConfig } from "./native.ts";
type FormatConfig = {
    date_format?: DateFormatConfig;
    number_format?: NumberFormatConfig;
};
/**
 * The formatter of a column of `type` styled by `style`, created on first
 * use and kept for the life of the `style` object.
 */
export declare function format_raw(type: ColumnType, style: FormatConfig): Formatter | undefined;
/** Release every formatter `format_raw` created for the style objects in `styles`. */
export declare function free_formatters(styles: Record<string, object>): void;
export {};
