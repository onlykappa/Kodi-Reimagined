#include "kr_boxes.h"
#include <stdio.h>
#include <string.h>

typedef struct { char *p; size_t len, at; } sink;

static void put(sink *s, const char *fmt, ...) __attribute__((format(printf, 2, 3)));
static void put(sink *s, const char *fmt, ...) {
    if (s->at + 1 >= s->len) return;
    __builtin_va_list ap; __builtin_va_start(ap, fmt);
    int k = vsnprintf(s->p + s->at, s->len - s->at, fmt, ap);
    __builtin_va_end(ap);
    if (k > 0) s->at += (size_t)k < s->len - s->at ? (size_t)k : s->len - s->at - 1;
}

static uint32_t u32(const uint8_t *p) { return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 | (uint32_t)p[2] << 8 | p[3]; }
static unsigned u16(const uint8_t *p) { return (unsigned)p[0] << 8 | p[1]; }
static int is(const uint8_t *p, const char *t) { return !memcmp(p, t, 4); }

static int container(const uint8_t *t) {
    return is(t, "moov") || is(t, "trak") || is(t, "mdia") || is(t, "minf") || is(t, "stbl");
}
static int visual_entry(const uint8_t *t) {
    return is(t, "hvc1") || is(t, "hev1") || is(t, "avc1") || is(t, "avc3") || is(t, "dvh1") || is(t, "dvhe") || is(t, "dva1");
}

static void leaf(sink *s, const uint8_t *t, const uint8_t *b, size_t n) {
    if (is(t, "hvcC") && n >= 23) {
        unsigned depth_l = (b[17] & 7) + 8u, depth_c = (b[18] & 7) + 8u;   // bitDepthLumaMinus8, bitDepthChromaMinus8
        put(s, "(profile %u tier %u compat %08X level %u chroma %u luma_bits %u chroma_bits %u)", b[1] & 0x1f, (b[1] >> 5) & 1u,
            u32(b + 2), b[12], b[16] & 3u, depth_l, depth_c);
    } else if (is(t, "avcC") && n >= 4) {
        put(s, "(profile %u level %u)", b[1], b[3]);
    } else if (is(t, "colr") && n >= 11 && (is(b, "nclx") || is(b, "nclc"))) {
        put(s, "(%.4s primaries %u transfer %u matrix %u%s)", (const char *)b, u16(b + 4), u16(b + 6), u16(b + 8),
            is(b, "nclx") ? ((b[10] & 0x80) ? " full range" : " limited range") : "");
    } else if (is(t, "mdcv") && n >= 24) {
        put(s, "(max %.4f min %.4f cd/m2, white %u,%u)", u32(b + 16) / 10000.0, u32(b + 20) / 10000.0, u16(b + 14), u16(b + 12));
    } else if (is(t, "clli") && n >= 4) {
        put(s, "(max_cll %u max_fall %u)", u16(b), u16(b + 2));
    }
}

static void walk(sink *s, const uint8_t *d, size_t n, int depth) {
    size_t at = 0;
    while (at + 8 <= n && depth < 8) {
        uint64_t size = u32(d + at);
        const uint8_t *t = d + at + 4;
        size_t head = 8;
        if (size == 1) { if (at + 16 > n) break; size = (uint64_t)u32(d + at + 8) << 32 | u32(d + at + 12); head = 16; }
        else if (size == 0) size = n - at;
        if (size < head || size > n - at) size = n - at;
        const uint8_t *body = d + at + head;
        size_t blen = (size_t)size - head;
        put(s, "%s%.4s", at ? " " : "", (const char *)t);
        if (container(t) && blen) {
            put(s, "["); walk(s, body, blen, depth + 1); put(s, "]");
        } else if (is(t, "stsd") && blen >= 8) {
            put(s, "["); walk(s, body + 8, blen - 8, depth + 1); put(s, "]");
        } else if (visual_entry(t) && blen > 78) {
            put(s, "["); walk(s, body + 78, blen - 78, depth + 1); put(s, "]");
        } else {
            leaf(s, t, body, blen);
        }
        at += (size_t)size;
    }
}

int kr_boxes_describe(const uint8_t *d, size_t n, char *out, size_t len) {
    if (!out || len == 0) return 0;
    out[0] = 0;
    if (!d || n < 8) return 0;
    sink s = { out, len, 0 };
    walk(&s, d, n, 0);
    return (int)s.at;
}
