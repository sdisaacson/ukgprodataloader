import { type ResolvedColumnStyle } from "../column_style.ts";
import type { CellStyleModel } from "./types.ts";
interface CellMetaWithExtras {
    _is_hidden_by_aggregate_depth?: boolean;
    user?: string | null;
    column_header?: string[];
}
/** Apply a string column's foreground and background modes independently. */
export declare function cell_style_string(model: CellStyleModel, plugin: ResolvedColumnStyle | undefined, td: HTMLElement, metadata: CellMetaWithExtras): void;
export {};
