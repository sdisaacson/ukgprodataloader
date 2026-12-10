import { type ResolvedColumnStyle } from "../column_style.ts";
import type { CellStyleModel } from "./types.ts";
import type { ColumnType } from "@perspective-dev/client";
interface CellMetaWithExtras {
    _is_hidden_by_aggregate_depth?: boolean;
    user?: number;
    dy: number;
    column_header?: string[];
}
export declare function cell_style_numeric(model: CellStyleModel, plugin: ResolvedColumnStyle | undefined, type: ColumnType | undefined, td: HTMLElement, metadata: CellMetaWithExtras, is_settings_open: boolean): void;
export {};
