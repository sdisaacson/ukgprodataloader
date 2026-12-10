import { RegularTableElement } from "regular-table";
import { type DatagridModel, type ResolvedColumnsConfig } from "../types.ts";
import { CollectedCell } from "./types.ts";
/**
 * Apply styles to all body cells in a single pass.
 */
export declare function applyBodyCellStyles(model: DatagridModel, cells: CollectedCell[], plugins: ResolvedColumnsConfig, isSettingsOpen: boolean, isSelectable: boolean, isEditable: boolean, regularTable: RegularTableElement): void;
