import { RegularTableElement } from "regular-table";
import type { DatagridModel } from "../types.ts";
import { CollectedHeaderRow } from "./types.ts";
export declare function corner_boundary_x(model: DatagridModel): number;
/**
 * Apply styles to group header rows. Border segments come from the pure
 * classification in `border_model.ts`; this handler only reads regular-table
 * metadata and toggles classes. Rows at and below the column-name row are
 * border-classified by `styleColumnHeaderRow` instead.
 */
export declare function applyGroupHeaderStyles(model: DatagridModel, headerRows: CollectedHeaderRow[], regularTable: RegularTableElement): void;
