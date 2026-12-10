import type { DatagridModel, RegularTable } from "../types.ts";
type RowHeaderCell = string | HTMLElement | null | {
    toString(): string;
};
/**
 * Format a single cell of the `group_by` tree header for __ROW_PATH__ data.
 */
export declare function format_tree_header_row_path(this: DatagridModel, paths: unknown[][] | undefined, row_headers: string[], regularTable: RegularTable): Generator<RowHeaderCell[]>;
export declare function format_flat_header_row_path(this: DatagridModel, paths: unknown[][] | undefined, row_headers: string[], regularTable: RegularTable): Generator<RowHeaderCell[]>;
/**
 * Format a single cell of the `group_by` tree header.
 */
export declare function format_tree_header(this: DatagridModel, paths: unknown[][] | undefined, row_headers: string[], regularTable: RegularTable): Generator<unknown[]>;
export {};
