import type { ColorRecord } from "../color.ts";
import type { CellFlashMeta, CellStyleModel } from "./types.ts";
export declare function style_cell_flash(model: CellStyleModel, metadata: CellFlashMeta, td: HTMLElement, [, , , , , pos_s, pos_e]: ColorRecord, [, , , , , neg_s, neg_e]: ColorRecord): void;
