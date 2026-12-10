import { type ResolvedColumnStyle } from "../column_style.ts";
import type { CellStyleMeta, CellStyleModel } from "./types.ts";
/** Apply a datetime column's foreground and background modes independently. */
export declare function cell_style_datetime(model: CellStyleModel, plugin: ResolvedColumnStyle | undefined, td: HTMLElement, metadata: CellStyleMeta): void;
