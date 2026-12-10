import { RegularTableElement } from "regular-table";
export type TextAlignment = "left" | "right" | "center";
export type VerticalAlignment = "top" | "middle" | "bottom";
/** The resolved alignment of one column's cells. */
export interface ColumnAlignment {
    text: TextAlignment;
    vertical: VerticalAlignment;
}
/**
 * Column alignment via `regular-table`'s dedicated column classes
 * (`setDataListener()`'s `column_classes` option): one generated rule per
 * visible column `size_key` targeting `td.rt-col-{k}, th.rt-col-{k}`,
 * instead of a per-cell alignment class on every cell of every draw.
 */
export declare function sync_column_alignment(regularTable: RegularTableElement, wanted: Map<number, ColumnAlignment>): void;
