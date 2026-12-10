import type { DatagridPluginElement, RegularTable } from "../types.ts";
import type { DataResponse } from "regular-table/dist/esm/types.js";
import type { HTMLPerspectiveViewerElement } from "@perspective-dev/viewer";
/**
 * Creates a new DataListener, suitable for passing to `regular-table`'s
 * `.setDataListener()` method. This should be called as a method on the
 * plugin.
 *
 * @returns A data listener for the plugin.
 */
export declare function createDataListener(viewer: HTMLPerspectiveViewerElement, plugin: DatagridPluginElement): (regularTable: RegularTable, x0: number, y0: number, x1: number, y1: number) => Promise<DataResponse>;
