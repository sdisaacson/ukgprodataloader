import { type ColorRecord, type GradientStopRgb } from "./color.ts";
/** The theme-derived colors the cell style handlers and settings schema read. */
export interface ThemeStyle {
    _theme: string;
    _plugin_background: number[];
    _color: ColorRecord;
    _pos_fg_color: ColorRecord;
    _neg_fg_color: ColorRecord;
    _pos_bg_color: ColorRecord;
    _neg_bg_color: ColorRecord;
    _default_bg_color_stops: GradientStopRgb[];
    _series_palette: string[];
}
/**
 * Read the theme-derived style values off `regular`'s computed style, the
 * single source for the color/theme fields cached on `DatagridModel`.
 */
export declare function readThemeStyle(regular: HTMLElement): ThemeStyle;
