import { CellMetadataRowHeader } from "regular-table/dist/esm/types.js";
import type { DatagridModel } from "../../types.ts";
/**
 * Classify a `<th>` row-header cell as a tree label, leaf or indent spacer by
 * its position in the row's header path.
 */
export declare function cell_style_row_header(model: DatagridModel, td: HTMLElement, metadata: CellMetadataRowHeader): void;
