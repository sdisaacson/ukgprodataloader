import type { CellScalar } from "regular-table/dist/esm/types.js";
import type { DatagridModel } from "../types.ts";
/**
 * A column header area, `[level][absolute column]`, sparse in the column axis.
 */
export type ColumnPathArea = (CellScalar | null)[][];
/**
 * Write one window of `View.column_paths` into `area` at `start_col`, growing
 * the level count if the view's `split_by` has since changed.
 */
export declare function write_area(area: ColumnPathArea, window_area: (CellScalar | null)[][], start_col: number): void;
/**
 * Synthesize the single-level area of an unpivoted view from the data keys it
 * was already given, which saves the engine call entirely.
 */
export declare function write_flat_area(area: ColumnPathArea, paths: string[], start_col: number): void;
/**
 * The name of column `x`, which always occupies the area's last level.
 */
export declare function column_name(model: DatagridModel, x: number): string;
/**
 * How many levels column `x` pivots on, which is fewer than `split_by.length`
 * for a subtotal or grand total under `split_rollup_mode: "rollup"`.
 */
export declare function split_depth(model: DatagridModel, x: number): number;
/**
 * The split values of column `x`, excluding its name and the levels it does
 * not pivot on.
 */
export declare function split_levels(model: DatagridModel, x: number): (CellScalar | null)[];
/**
 * Whether column `x` has been loaded into the area at all.
 */
export declare function is_loaded(model: DatagridModel, x: number): boolean;
