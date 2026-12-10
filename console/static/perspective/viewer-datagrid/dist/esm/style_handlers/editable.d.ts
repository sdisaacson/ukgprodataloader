import { RegularTableElement } from "regular-table";
import type { DatagridModel } from "../types.ts";
import type { HTMLPerspectiveViewerElement } from "@perspective-dev/viewer";
import { CollectedHeaderRow } from "./types.ts";
/**
 * Apply styles to column header rows.
 */
export declare function applyColumnHeaderStyles(model: DatagridModel, headerRows: CollectedHeaderRow[], regularTable: RegularTableElement, viewer: HTMLPerspectiveViewerElement): void;
