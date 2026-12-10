import type { ViewConfigUpdate, Filter } from "@perspective-dev/client";
/**
 * The `detail` of a `perspective-global-filter` event.
 */
export declare class PerspectiveSelectDetail {
    selected: boolean;
    row: Record<string, unknown>;
    column_names?: string[];
    removeConfigs: ViewConfigUpdate[];
    insertConfigs: ViewConfigUpdate[];
    panel?: string;
    constructor(selected: boolean, row: Record<string, unknown>, column_names: string[], removeConfigs: ViewConfigUpdate[], insertConfigs: ViewConfigUpdate[], panel?: string);
    get removeFilters(): Filter[];
    get insertFilters(): Filter[];
}
