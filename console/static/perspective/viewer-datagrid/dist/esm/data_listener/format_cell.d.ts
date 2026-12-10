import type { DatagridModel, ResolvedColumnsConfig } from "../types.ts";
/**
 * Format a single cell's text content as the content of a `<td>` or `<th>`.
 */
export declare function format_cell(this: DatagridModel, title: string, val: unknown, plugins?: ResolvedColumnsConfig, use_table_schema?: boolean): string | HTMLElement | null;
/**
 * Format every cell of `column` as `format_cell` does, in one call to the
 * column's formatter when it has one.
 */
export declare function format_column(this: DatagridModel, title: string, column: unknown[], plugins?: ResolvedColumnsConfig): (string | HTMLElement | null)[];
