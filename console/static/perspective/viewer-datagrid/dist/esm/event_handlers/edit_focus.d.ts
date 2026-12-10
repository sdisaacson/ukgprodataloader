import { type RegularTable, type DatagridModel } from "../types.ts";
import type { ColumnType } from "@perspective-dev/client";
import type { HTMLPerspectiveViewerElement } from "@perspective-dev/viewer";
/**
 * Whether a column of `type` holds text-editable cells (booleans toggle by
 * click and `link` strings navigate, so neither takes a caret).
 */
export declare function is_type_text_editable(type: ColumnType | undefined, link?: boolean): boolean;
export declare function ensure_cell_editable(table: RegularTable, td: HTMLElement): void;
export declare function release_cell_editable(table: RegularTable, td: HTMLElement): void;
export declare function createEditPointerdownListener(model: DatagridModel, table: RegularTable, _viewer: HTMLPerspectiveViewerElement): EventListener;
export declare function ensure_editable_for_focus(model: DatagridModel, table: RegularTable, td: HTMLElement): void;
