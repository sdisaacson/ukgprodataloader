import type { CandlestickChart } from "./candlestick.ts";
export declare function handleCandlestickHover(chart: CandlestickChart, mx: number, my: number): void;
export declare function showCandlestickPinnedTooltip(chart: CandlestickChart, idx: number): void;
export declare function dismissCandlestickPinnedTooltip(chart: CandlestickChart): void;
export declare function buildCandlestickTooltipLines(chart: CandlestickChart, idx: number): string[][];
export declare function candleCategoryText(chart: CandlestickChart, catIdx: number): string;
