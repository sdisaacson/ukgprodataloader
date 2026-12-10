import { type RegularTable, type DatagridModel } from "../../types.ts";
import type { HTMLPerspectiveViewerElement } from "@perspective-dev/viewer";
export declare function write_cell(table: RegularTable, model: DatagridModel, active_cell: HTMLElement): boolean;
export declare function clickListener(model: DatagridModel, table: RegularTable, _viewer: HTMLPerspectiveViewerElement, event: MouseEvent): void;
