"""FFmpeg 6.0.1, the player's reader: channels that send sound and picture as two playlists (Pluto's sports channels) stood still at an ad (AND-23).

FFmpeg reads the playlist with the lowest clock first. An ad has its own clock, often a lower one: whichever playlist reached the ad first was then read alone
until its clock had caught up with the other's, up to 30 s of picture without sound. Now a step back is remembered for each playlist and added in the
comparison. Clocks within a second of each other are compared as they are, so nothing adds up over many ads. Usage: patch_ffmpeg.py <libavformat/hls.c>
"""
import sys
from pathlib import Path


def patched(s):
    def r(old, new):
        nonlocal s
        if s.count(old) != 1:
            raise SystemExit('FFmpeg changed: %d times %r' % (s.count(old), old))
        s = s.replace(old, new)

    r("""    int64_t seek_timestamp;
    int seek_flags;
""", """    /* An ad inserted by the server has its own clock. What the clock of this
     * playlist stepped back so far, so that playlists can still be compared. */
    enum AVMediaType clock_type;
    int64_t clock_last; /* in mpegts tb */
    int64_t clock_shift; /* in mpegts tb */

    int64_t seek_timestamp;
    int seek_flags;
""")
    r("""    return av_compare_mod(scaled_ts_a, scaled_ts_b, 1LL << 33);
}
""", """    int64_t diff = av_compare_mod(scaled_ts_a, scaled_ts_b, 1LL << 33);

    if (pls_a->clock_shift != pls_b->clock_shift) {
        if (FFABS(diff) < 90000) /* both are on the same clock again */
            pls_a->clock_shift = pls_b->clock_shift = FFMAX(pls_a->clock_shift, pls_b->clock_shift);
        else
            diff = av_compare_mod(scaled_ts_a + pls_a->clock_shift,
                                  scaled_ts_b + pls_b->clock_shift, 1LL << 33);
    }
    return FFDIFFSIGN(diff, 0);
}

static void follow_clock(struct playlist *pls)
{
    enum AVMediaType type = pls->ctx->streams[pls->pkt->stream_index]->codecpar->codec_type;
    int64_t dts, back;

    if (pls->pkt->dts == AV_NOPTS_VALUE ||
        (type != AVMEDIA_TYPE_VIDEO && type != AVMEDIA_TYPE_AUDIO))
        return;
    if (pls->clock_last == AV_NOPTS_VALUE)
        pls->clock_type = type;
    if (type != pls->clock_type)
        return;

    dts = av_rescale_q(pls->pkt->dts, get_timebase(pls), MPEG_TIME_BASE_Q);
    if (pls->clock_last != AV_NOPTS_VALUE) {
        back = av_compare_mod(pls->clock_last, dts, 1LL << 33);
        if (back > 90000) {
            pls->clock_shift += back;
            av_log(pls->parent, AV_LOG_INFO, "Playlist %d: the clock steps back %.1f s\\n",
                   pls->index, back / 90000.0);
        }
    }
    pls->clock_last = dts;
}
""")
    r("""                        c->first_timestamp = av_rescale_q(pls->pkt->dts,
                            get_timebase(pls), AV_TIME_BASE_Q);
                }
""", """                        c->first_timestamp = av_rescale_q(pls->pkt->dts,
                            get_timebase(pls), AV_TIME_BASE_Q);
                    follow_clock(pls);
                }
""")
    r("""        pls->seek_flags = flags;

""", """        pls->seek_flags = flags;
        pls->clock_last = AV_NOPTS_VALUE;
        pls->clock_shift = 0;

""")
    r('    pls->is_id3_timestamped = -1;\n', '    pls->is_id3_timestamped = -1;\n    pls->clock_last = AV_NOPTS_VALUE;\n')
    return s


if __name__ == '__main__':
    path = Path(sys.argv[1])
    path.write_text(patched(path.read_text()))
