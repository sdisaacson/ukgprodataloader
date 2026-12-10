import type * as wasm_module from "../../../dist/wasm/perspective-viewer.js";
export type { DateFormatConfig, DateFormatModifiers, FormattedColumn, Formatter, NumberFormatConfig, } from "../../../dist/wasm/perspective-viewer.js";
/**
 * The members of `plugin_utils` implemented in the viewer's WebAssembly,
 * which a `Worker` reaches as the exports of the viewer's wasm module.
 */
export type NativeUtils = Pick<typeof wasm_module, "formatter" | "source_column" | "parse_css_color" | "parse_css_gradient" | "parse_css_palette" | "css_gradient" | "css_palette" | "has_date_format_shape" | "date_format_modifiers">;
/** The members of {@link NativeUtils} in `module`, the viewer's wasm module. */
export declare function pick_native(module: NativeUtils): NativeUtils;
export declare function bind_native(native: NativeUtils): void;
export declare function native(): NativeUtils;
