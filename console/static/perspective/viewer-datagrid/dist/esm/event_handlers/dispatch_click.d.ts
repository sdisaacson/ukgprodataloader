import { RegularTableElement } from "regular-table";
import type { DatagridModel } from "../types.ts";
import type { HTMLPerspectiveViewerElement } from "@perspective-dev/viewer";
export declare function createDispatchClickListener(model: DatagridModel, table: RegularTableElement, viewer: HTMLPerspectiveViewerElement, plugin: HTMLElement): EventListener;
