import type { RegularTableElement } from "regular-table";
import type { DatagridModel, SortTerm } from "../types.ts";
import type { SortDir } from "@perspective-dev/client";
import type { HTMLPerspectiveViewerElement } from "@perspective-dev/viewer";
export declare function sortHandler(model: DatagridModel, regularTable: RegularTableElement, viewer: HTMLPerspectiveViewerElement, event: MouseEvent, target: HTMLElement): Promise<void>;
export declare function append_sort(model: DatagridModel, column_name: string, abs: boolean): SortTerm[];
export declare function override_sort(model: DatagridModel, column_name: string, abs: boolean): SortTerm[];
export declare function create_sort(model: DatagridModel, column_name: string, sort_dir: SortDir | undefined, _abs: boolean): SortTerm | undefined;
