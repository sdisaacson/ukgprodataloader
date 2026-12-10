import { RegularTableElement } from "regular-table";
import { type DatagridModel } from "../types.ts";
import { CollectedHeaderRow } from "./types.ts";
import type { HTMLPerspectiveViewerElement } from "@perspective-dev/viewer";
/**
 * Apply selected column styling in response to column settings toggle events.
 * This is called directly (not as a style listener) when the user opens/closes
 * the column settings panel.
 */
export declare function style_selected_column(model: DatagridModel, regularTable: RegularTableElement, viewer: HTMLPerspectiveViewerElement, selectedColumn: string | undefined): void;
/**
 * Style a single column header row.
 */
export declare function styleColumnHeaderRow(model: DatagridModel, headerRow: CollectedHeaderRow, regularTable: RegularTableElement, is_menu_row: boolean, is_last_header_row: boolean, single_header_row: boolean): void;
