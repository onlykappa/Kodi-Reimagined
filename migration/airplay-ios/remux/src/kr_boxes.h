#ifndef KR_BOXES_H
#define KR_BOXES_H
#include <stddef.h>
#include <stdint.h>
// Describes a video init segment (ISO BMFF) for the log: its boxes down to the sample entry's children, with the fields
// that decide whether Apple's player and a TV accept a stream as HDR10 (hvcC profile, level and bit depths; colr
// primaries, transfer, matrix and range; mdcv; clli). Writes one short line; returns its length. Never reads past `n`.
int kr_boxes_describe(const uint8_t *d, size_t n, char *out, size_t len);
#endif
