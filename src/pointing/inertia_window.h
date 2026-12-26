/*
 * Copyright (c) 2026 The ZMK Contributors
 *
 * SPDX-License-Identifier: MIT
 */

#pragma once

#include <stdbool.h>
#include <stdint.h>

#define INERTIA_BUCKETS CONFIG_ZMK_RUNTIME_INPUT_PROCESSOR_INERTIA_BUCKETS
#define INERTIA_WINDOW_SLICES CONFIG_ZMK_RUNTIME_INPUT_PROCESSOR_INERTIA_WINDOW_SLICES
#define INERTIA_SPEED_FRACTION_BITS 16

/* Reports arrive in uptime order. Start with a zeroed window and clear it
 * whenever the window duration changes. Each slot covers bucket_ms of input. */
struct inertia_window {
    uint64_t bucket_q16[INERTIA_BUCKETS];
    int64_t last_report_ms;
    bool has_report;
};

static inline uint32_t inertia_bucket_ms(uint32_t window_ms) {
    return (window_ms + INERTIA_WINDOW_SLICES - 1) / INERTIA_WINDOW_SLICES;
}

void inertia_add_report(struct inertia_window *track, uint32_t amount, int64_t now,
                        uint32_t window_ms);
uint64_t inertia_window_total_q16(const struct inertia_window *track, int64_t now,
                                  uint32_t window_ms);
uint64_t inertia_latest_rate_q16(const struct inertia_window *track, int64_t now,
                                 uint32_t window_ms);
