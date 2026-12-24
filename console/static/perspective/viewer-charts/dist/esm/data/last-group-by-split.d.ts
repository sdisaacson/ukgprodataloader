import type { ColumnDataMap } from "./view-reader";
import type { DateFormatModifiers } from "@perspective-dev/viewer";
export interface LastGroupBySplit {
    columns: ColumnDataMap;
    numRows: number;
    groupBy: string[];
    values: string[];
    sourceRow: Int32Array;
    prefixes: Map<string, {
        value: number;
        facet: string;
    }>;
}
type DataArray = Int32Array | Float32Array | Float64Array;
/**
 * Grow-only buffers a chart holds across builds so a streaming update
 * re-runs the transpose without allocating.
 */
export interface LastGroupBySplitScratch {
    categoryOf: Int32Array;
    valueOf: Int32Array;
    firstRowOf: Int32Array;
    sourceRow: Int32Array;
    slots: {
        data: DataArray;
        valid: Uint8Array;
    }[];
}
export declare function createLastGroupBySplitScratch(): LastGroupBySplitScratch;
export declare function lastGroupBySplit(columns: ColumnDataMap, numRows: number, groupBy: string[], levelTypes: string[], dateModifiers: DateFormatModifiers | undefined, scratch: LastGroupBySplitScratch): LastGroupBySplit | null;
export {};
