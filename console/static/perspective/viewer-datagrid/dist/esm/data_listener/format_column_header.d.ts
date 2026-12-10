import type { DatagridModel, ResolvedColumnsConfig } from "../types.ts";
import type { CellScalar } from "regular-table/dist/esm/types.js";
/**
 * A formatted `split_by` column header label.
 */
export type ColumnHeaderLabel = {
    toString(): string;
};
/**
 * Formats `split_by` column path levels with their source column's
 * `date_format` / `number_format`, one cached label object per split group.
 */
export declare class ColumnHeaderLabels {
    private _view;
    private _labels;
    format(model: DatagridModel, levels: (CellScalar | null)[], level: number, plugins: ResolvedColumnsConfig): string | ColumnHeaderLabel;
}
