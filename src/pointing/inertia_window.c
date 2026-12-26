/*
 * Copyright (c) 2026 The ZMK Contributors
 *
 * SPDX-License-Identifier: MIT
 */

#include <string.h>
#include <zephyr/sys/util.h>
#include "inertia_window.h"

BUILD_ASSERT(INERTIA_BUCKETS >= INERTIA_WINDOW_SLICES + 2,
             "Inertia bucket count must exceed window slices by at least two");

/* Each new slice takes the slot of a slice that has expired. Clearing all
 * intervening slots, including an empty slice at an exact report boundary,
 * lets us infer every slot's time from last_report_ms alone. */
static void advance_window(struct inertia_window *track, int64_t first, int64_t last) {
    if (last - first >= INERTIA_BUCKETS) {
        memset(track->bucket_q16, 0, sizeof(track->bucket_q16));
        return;
    }
    size_t slot = first % INERTIA_BUCKETS;
    while (first < last) {
        slot = (slot + 1) % INERTIA_BUCKETS;
        track->bucket_q16[slot] = 0;
        first++;
    }
}

void inertia_add_report(struct inertia_window *track, uint32_t amount, int64_t now,
                        uint32_t window_ms) {
    uint32_t bucket_ms = inertia_bucket_ms(window_ms);
    int64_t start = track->has_report ? track->last_report_ms : now;
    int64_t number = now / bucket_ms;
    advance_window(track, start / bucket_ms, number);

    uint64_t amount_q16 = (uint64_t)amount << INERTIA_SPEED_FRACTION_BITS;
    if (start == now) {
        track->bucket_q16[number % INERTIA_BUCKETS] += amount_q16;
    } else {
        /* Prorate over the complete interval even when a pause exceeds the window. */
        uint64_t duration = now - start;
        int64_t cursor = MAX(start, now - window_ms);
        while (cursor < now) {
            int64_t slice = cursor / bucket_ms;
            int64_t end = MIN(now, (slice + 1) * bucket_ms);
            track->bucket_q16[slice % INERTIA_BUCKETS] += amount_q16 * (end - cursor) / duration;
            cursor = end;
        }
    }
    track->last_report_ms = now;
    track->has_report = true;
}

uint64_t inertia_window_total_q16(const struct inertia_window *track, int64_t now,
                                  uint32_t window_ms) {
    if (!track->has_report) {
        return 0;
    }

    uint32_t bucket_ms = inertia_bucket_ms(window_ms);
    int64_t start = now - window_ms;
    int64_t last = MIN(track->last_report_ms, now) / bucket_ms;
    int64_t end = (last + 1) * bucket_ms;
    size_t slot = last % INERTIA_BUCKETS;
    uint64_t total = 0;
    while (end > start && end > 0) {
        uint64_t amount = track->bucket_q16[slot];
        if (end - bucket_ms < start) {
            total += amount * (end - start) / bucket_ms;
        } else {
            total += amount;
        }
        end -= bucket_ms;
        slot = slot == 0 ? INERTIA_BUCKETS - 1 : slot - 1;
    }
    return total;
}

uint64_t inertia_latest_rate_q16(const struct inertia_window *track, int64_t now,
                                 uint32_t window_ms) {
    uint32_t bucket_ms = inertia_bucket_ms(window_ms);
    if (!track->has_report || now - track->last_report_ms >= bucket_ms) {
        return 0;
    }

    int64_t last = track->last_report_ms / bucket_ms;
    uint64_t amount = track->bucket_q16[last % INERTIA_BUCKETS];
    /* Distributed reports ending on a boundary populate the previous slot. */
    if (last > 0 && amount == 0) {
        amount = track->bucket_q16[(last - 1) % INERTIA_BUCKETS];
    }
    return amount * window_ms / bucket_ms;
}
