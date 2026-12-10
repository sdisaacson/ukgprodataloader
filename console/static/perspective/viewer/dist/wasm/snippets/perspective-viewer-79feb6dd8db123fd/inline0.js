
    export function split_column(text, ends) {
        const out = new Array(ends.length);
        let start = 0;
        for (let i = 0; i < ends.length; i++) {
            out[i] = text.substring(start, ends[i]);
            start = ends[i];
        }

        return out;
    }

    export function long_offset(format, epoch_ms) {
        try {
            for (const part of format.formatToParts(epoch_ms)) {
                if (part.type === "timeZoneName") {
                    return part.value;
                }
            }
        } catch {
            return undefined;
        }
    }

    export function temporal_offset(zone, epoch_ms, out) {
        try {
            const time = Temporal.Instant.fromEpochMilliseconds(epoch_ms).toZonedDateTimeISO(zone);
            const previous = time.add({ nanoseconds: 1 }).getTimeZoneTransition("previous");
            const next = time.getTimeZoneTransition("next");
            out[0] = time.offsetNanoseconds / 1e9;
            out[1] = previous === null ? -Infinity : previous.epochMilliseconds;
            out[2] = next === null ? Infinity : next.epochMilliseconds;
            return true;
        } catch {
            return false;
        }
    }
