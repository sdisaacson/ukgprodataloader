import { CellMetadata, CellMetadataBody, CellMetadataRowHeader } from "regular-table/dist/esm/types.js";
export interface CollectedCell {
    element: HTMLElement;
    metadata: CellMetadataRowHeader | CellMetadataBody;
    isHeader: boolean;
}
export interface CollectedHeaderRow {
    row: HTMLTableRowElement;
    cells: Array<{
        element: HTMLTableCellElement;
        metadata: CellMetadata | undefined;
    }>;
}
