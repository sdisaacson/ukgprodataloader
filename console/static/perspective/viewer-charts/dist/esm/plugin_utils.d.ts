import type { NativeUtils } from "@perspective-dev/viewer";
/** Supply the viewer's wasm module as the shared plugin code where no `<perspective-viewer>` class exists, as in a `Worker`. */
export declare function bind_plugin_utils(utils: NativeUtils): void;
/** The part of the code `<perspective-viewer>` shares with its plugins that also runs in a `Worker`. */
export declare function plugin_utils(): NativeUtils;
