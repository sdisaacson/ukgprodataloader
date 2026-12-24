import type { DateFormatConfig, NumberFormatConfig } from "@perspective-dev/viewer";
/**
 * The chart plugin's default per-column formats, declared to the viewer in
 * `column_config_schema()` and applied by the render path under sparse or
 * absent configs.
 */
export declare const CHART_NUMBER_DEFAULTS: NumberFormatConfig;
export declare const CHART_DATETIME_DEFAULTS: DateFormatConfig;
export declare const CHART_DATE_DEFAULTS: DateFormatConfig;
