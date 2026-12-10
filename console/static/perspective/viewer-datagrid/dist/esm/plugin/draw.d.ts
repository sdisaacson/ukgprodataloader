import type { View } from "@perspective-dev/client";
import type { DatagridPluginElement } from "../types.ts";
interface DatagridPluginWithActivate extends DatagridPluginElement {
    activate(view: View): Promise<void>;
}
export declare function draw(this: DatagridPluginWithActivate, view: View): Promise<void>;
export {};
