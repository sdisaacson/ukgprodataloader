import type { ColumnConfigSchema } from "@perspective-dev/viewer";
import type { CommandColumn, DatagridPluginElement } from "../types.ts";
export declare const COMMAND_COLUMNS: readonly CommandColumn[];
/** A `command_column` value from a token, `"left"` for anything else. */
export declare function parse_command_column(raw: unknown): CommandColumn;
/** Line height of a wrapped cell's block, as a multiple of its font size. */
export declare const WRAP_LINE_HEIGHT = 1.2;
/**
 * The number of `WRAP_LINE_HEIGHT` lines of `font_size` that fit in a row's
 * content box (`row_height` less its 1px top border), never fewer than one.
 */
export declare function wrap_lines(row_height: number, font_size: number): number;
/**
 * A positive pixel length read from `elem`'s computed style, else
 * `fallback`.
 */
export declare function measure_px(elem: Element, property: string, fallback: number): number;
/**
 * The theme's zebra stripe color as opaque `#rrggbb`, a 6% blend of text
 * into background when the theme defines none.
 */
export declare function default_zebra_color(elem: Element): string;
/**
 * The Datagrid's plugin-level settings schema, advertising `zebra_color`
 * only while `zebra_rows >= 1`, and `"EDIT"` only while the server supports
 * `Table::update`.
 */
export default function plugin_config_schema(this: DatagridPluginElement, _view_config?: Record<string, unknown>, current_value?: Record<string, unknown> | null): ColumnConfigSchema;
