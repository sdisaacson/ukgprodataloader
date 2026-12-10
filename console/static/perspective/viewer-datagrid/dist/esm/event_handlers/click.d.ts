import type { DatagridModel, SelectedPositionMap } from "../types.ts";
import { RegularTableElement } from "regular-table";
import type { HTMLPerspectiveViewerElement } from "@perspective-dev/viewer";
export declare function createKeydownListener(model: DatagridModel, table: RegularTableElement, viewer: HTMLPerspectiveViewerElement, selected_position_map: SelectedPositionMap): EventListener;
export declare function createEditClickListener(model: DatagridModel, table: RegularTableElement, viewer: HTMLPerspectiveViewerElement): EventListener;
