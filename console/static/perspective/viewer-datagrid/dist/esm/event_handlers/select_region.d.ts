import { RegularTableElement } from "regular-table";
import type { DatagridPluginElement, SelectionArea } from "../types.ts";
export type OnSelectCallback = (area: SelectionArea, isDeselect: boolean) => void;
interface AddAreaMouseSelectionOptions {
    className?: string;
    selected?: SelectionArea[];
    onSelect?: OnSelectCallback;
}
export declare const addAreaMouseSelection: (datagrid: DatagridPluginElement, table: RegularTableElement, { className, selected, onSelect, }?: AddAreaMouseSelectionOptions) => RegularTableElement;
export declare const applyMouseAreaSelections: (datagrid: DatagridPluginElement, table: RegularTableElement, className: string, selected?: SelectionArea[]) => void;
export {};
