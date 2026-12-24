import type { DateFormatModifiers } from "@perspective-dev/viewer";
/**
 * Generate an array of "nice" tick values spanning [min, max].
 * @param min - Domain minimum
 * @param max - Domain maximum
 * @param targetCount - Desired number of ticks (approximate)
 */
export declare function computeNiceTicks(min: number, max: number, targetCount: number): number[];
export declare function stepTickFormatter(isDate: boolean | undefined, ticks: number[] | null | undefined, modifiers?: DateFormatModifiers): (v: number) => string;
/**
 * Format a numeric tick value for display.
 * Uses K/M/B suffixes for large numbers, fixed decimals for small.
 *
 * Total over any input: label formatters run inside render passes, so a
 * non-finite value (or `undefined` smuggled in by an upstream
 * out-of-bounds read) must degrade to a placeholder, never throw the
 * frame away.
 */
export declare function formatTickValue(val: number): string;
/**
 * Format a timestamp (ms since epoch) as a date/time label whose precision
 * suits the tick spacing.
 */
export declare function formatDateTickValue(val: number, stepMs?: number, modifiers?: DateFormatModifiers): string;
/** {@link formatDateTickValue} over every one of `vals` in one call. */
export declare function formatDateTickValues(vals: number[], stepMs?: number, modifiers?: DateFormatModifiers): string[];
