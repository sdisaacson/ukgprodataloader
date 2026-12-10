import type { RegularTable, DatagridModel } from "../types.ts";
import type { HTMLPerspectiveViewerElement } from "@perspective-dev/viewer";
export declare function createMousedownListener(model: DatagridModel, regularTable: RegularTable, viewer: HTMLPerspectiveViewerElement): EventListener;
export declare function createDblclickListener(model: DatagridModel, regularTable: RegularTable, viewer: HTMLPerspectiveViewerElement): EventListener;
export declare function createClickListener(regularTable: RegularTable): EventListener;
