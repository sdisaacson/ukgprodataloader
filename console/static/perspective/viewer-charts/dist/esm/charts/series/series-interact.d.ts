import type { SeriesChart } from "./series.ts";
import type { ChartHit } from "../../event-detail.ts";
import { type SeriesChartRecord } from "./series-build.ts";
/**
 * Unified accessor for the currently hovered glyph. Returns either the
 * real {@link SeriesChartRecord} from `_bars` (bar / stacked-area hits) or the
 * synthetic one stored in `_hoveredSample` (line / scatter / non-stacked
 * area hits), or `null`.
 */
export declare function getHoveredBar(chart: SeriesChart): SeriesChartRecord | null;
/**
 * Handle mouse-move across all glyph types. Tests glyph runs in reverse
 * paint order so top glyphs win — paint order is the `columns`
 * declaration order (see `_glyphRuns` / `drawGlyphRuns`).
 * Updates `_hoveredBarIdx` or `_hoveredSample` and re-renders on change.
 *
 * Faceted frames first resolve the cell under the cursor: that cell's
 * layout supplies the pixel→data mapping and its index becomes the
 * `splitFilter` — records of other splits share the same band-slot
 * coordinates by construction, so an unfiltered hit-test would match
 * a bar from a different facet. Ridgeline frames test every ridge whose
 * strip contains the cursor, front ridge first.
 */
export declare function handleBarHover(chart: SeriesChart, mx: number, my: number): void;
/**
 * Handle a click on the legend area. Returns true when the click hit a
 * legend entry (the caller should then treat the event as consumed).
 *
 * An entry may own several series (facet-grid mode groups the legend
 * by aggregate): the toggle is all-or-nothing — any visible member
 * hides the whole group, a fully-hidden group shows every member.
 */
export declare function handleBarLegendClick(chart: SeriesChart, mx: number, my: number): boolean;
/**
 * Build the per-bar tooltip content lines.
 */
export declare function buildBarTooltipLines(chart: SeriesChart, b: SeriesChartRecord): string[][];
/**
 * Format the hierarchical path label for a given category index. Used by
 * the tooltip — the axis uses per-level text directly instead.
 */
export declare function formatBarCategoryPath(chart: SeriesChart, catIdx: number): string;
export declare function showBarPinnedTooltip(chart: SeriesChart, barIdx: number, hit?: ChartHit): void;
/**
 * Pin a tooltip against a synthetic BarRecord (scatter/line/area hit).
 */
export declare function showBarPinnedTooltipForSample(chart: SeriesChart, bar: SeriesChartRecord, hit?: ChartHit): void;
/** The build-independent identity of a record: its category values and its series' names. */
export interface PinnedRecordKey {
    category: (string | number | null)[];
    aggName: string;
    splitKey: string;
}
/**
 * The record `key` identifies in the current build, as a bar index when it
 * is a bar and a synthetic record when it is a line or scatter sample, or
 * `null` when the build no longer holds it.
 */
export declare function findPinnedRecord(chart: SeriesChart, key: PinnedRecordKey): {
    barIdx: number;
    rec: SeriesChartRecord;
} | null;
export declare function dismissBarPinnedTooltip(chart: SeriesChart): void;
