import type { RegularTable, DatagridModel, SelectedPositionMap } from "../../types.ts";
import type { HTMLPerspectiveViewerElement } from "@perspective-dev/viewer";
export declare function keydownListener(model: DatagridModel, table: RegularTable, _viewer: HTMLPerspectiveViewerElement, selected_position_map: SelectedPositionMap, event: KeyboardEvent): void;
