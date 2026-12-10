import type { CellScalar } from "regular-table/dist/esm/types.js";
import type { ColumnPathArea } from "../model/column_path_area.ts";
export type EdgeState = "none" | "full" | "miter-start" | "miter-end" | "miter-both";
export interface CellBorders {
    top: EdgeState;
    right: EdgeState;
    bottom: EdgeState;
    left: EdgeState;
}
export interface HeaderCellInput {
    area: ColumnPathArea;
    split_by_len: number;
    x?: number;
    colspan: number;
    y: number;
    row_kind: "group" | "name" | "menu";
    is_corner: boolean;
    corner_needs_border?: boolean;
    is_last_header_row: boolean;
    single_header_row: boolean;
}
export declare function split_levels(area: ColumnPathArea, split_by_len: number, x: number): (CellScalar | null)[];
export declare function boundary_depth(area: ColumnPathArea, split_by_len: number, x: number): number | null;
export declare function classify_header_cell(input: HeaderCellInput): CellBorders;
export declare const ALL_BORDER_CLASSES: string[];
export declare function apply_borders(element: Element, borders: CellBorders): void;
