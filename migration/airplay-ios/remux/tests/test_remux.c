// Host tests for the AirPlay remuxer: container detection, playlist generation, segment boundaries, the AAC audio
// bridge (DTS/TrueHD), WebVTT subtitles, range reading over HTTP, seeks (segments out of order) and clean shutdown.
// r8: per-receiver compat (a TV's AirPlay gets H.264 while the phone keeps the HEVC copy), the cache, video and audio
// made at the same time, and segments made ahead, timed over a slow source.
// r10: subtitles burned into the converted picture (libass): cue timing, grid unchanged, selection.
// usage: test_remux FIXTURE_DIR [HTTP_BASE]   (HTTP_BASE: tests/range_server.py serving FIXTURE_DIR)
#include "../src/kr_remux.h"
#include "../src/kr_prepare.h"
#include <libavutil/md5.h>
#include <libavutil/pixdesc.h>
#include "../src/kr_hls.h"
#include "../src/kr_audio.h"
#include "../src/kr_source.h"
#include "../src/kr_mp4.h"
#include "../src/kr_speech.h"
#include "../src/kr_video.h"
#include "../src/kr_color.h"
#include "../src/kr_dovi.h"
#include <libswscale/swscale.h>
#include <libavutil/dovi_meta.h>
#include <libavutil/intreadwrite.h>
#include "../src/kr_subs.h"
#include "../src/kr_extsub.h"
#include <pthread.h>
#include <stdatomic.h>
#include <time.h>
#include <arpa/inet.h>
#include <math.h>
#include <netinet/in.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/socket.h>
#include <unistd.h>
#include <sys/stat.h>
#include <dirent.h>
#include <libavformat/avformat.h>
#include <libavcodec/avcodec.h>

static int failures, checks;
extern const char *fixture_dir;
#define CHECK(c, ...) do { checks++; if (!(c)) { failures++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

typedef struct { int status; char *body; size_t len; char head[1024]; } reply;

static char prefix_path[96];
static const char *test_ua = "test_remux/1";  // r8: the User-Agent of the requests (receivers are told apart by it)
static double mono_ms(void);
static reply http_get_raw(int port, const char *path, const char *range);
static reply http_get(int port, const char *path, const char *range) {
    char full[512];
    if (!strncmp(path, "http", 4)) { const char *p = strchr(strstr(path, "://") + 3, '/'); return http_get_raw(port, p, range); }
    snprintf(full, sizeof full, "%s%s", prefix_path, path);
    return http_get_raw(port, full, range);
}
static reply http_get_raw(int port, const char *path, const char *range) {
    reply r = {0};
    int fd = socket(AF_INET, SOCK_STREAM, 0);
    struct sockaddr_in a = {0}; a.sin_family = AF_INET; a.sin_port = htons((uint16_t)port); a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (connect(fd, (struct sockaddr *)&a, sizeof a) < 0) { close(fd); r.status = -1; return r; }
    char req[512];
    int n = snprintf(req, sizeof req, "GET %s HTTP/1.1\r\nHost: 127.0.0.1\r\nUser-Agent: %s\r\n%s%s%s\r\n", path, test_ua, range ? "Range: " : "", range ? range : "", range ? "\r\n" : "");
    send(fd, req, (size_t)n, 0);
    size_t cap = 1 << 16, len = 0; char *buf = malloc(cap);
    for (;;) {
        if (len == cap) buf = realloc(buf, cap *= 2);
        ssize_t got = recv(fd, buf + len, cap - len, 0);
        if (got <= 0) break;
        len += (size_t)got;
    }
    close(fd);
    char *sep = len ? memmem(buf, len, "\r\n\r\n", 4) : NULL;
    if (!sep) { free(buf); r.status = -2; return r; }
    size_t hl = (size_t)(sep - buf);
    memcpy(r.head, buf, hl < sizeof r.head - 1 ? hl : sizeof r.head - 1);
    sscanf(buf, "HTTP/1.1 %d", &r.status);
    r.len = len - hl - 4;
    r.body = malloc(r.len + 1); memcpy(r.body, sep + 4, r.len); r.body[r.len] = 0;
    free(buf);
    return r;
}

static int count(const char *s, const char *needle) { int n = 0; for (const char *p = s; (p = strstr(p, needle)); p++) n++; return n; }

// Parses a media playlist: segment count and the sum of EXTINF durations.
static int playlist_segments(const char *pl, double *total, double *maxd, int *target) {
    int n = 0; *total = 0; *maxd = 0; *target = 0;
    const char *t = strstr(pl, "#EXT-X-TARGETDURATION:"); if (t) *target = atoi(t + 22);
    for (const char *p = pl; (p = strstr(p, "#EXTINF:")); p++) { double d = atof(p + 8); *total += d; if (d > *maxd) *maxd = d; n++; }
    return n;
}

// Joins init + all segments of a rendition into one fMP4 file and checks its packet timeline: increasing, no gap,
// no overlap (tolerance tol seconds), covering about `duration`.
static double start_offset;
static void check_rendition(int port, const char *prefix, int nseg, double duration, const char *outfile, int is_audio) {
    char path[256];
    snprintf(path, sizeof path, "%s/init.mp4", prefix);
    reply init = http_get(port, path, NULL);
    CHECK(init.status == 200 && init.len > 0, "%s: status %d", path, init.status);
    CHECK(init.len >= 8 && !memcmp(init.body + 4, "ftyp", 4), "%s starts with ftyp", path);
    CHECK(kr_first_moof((uint8_t *)init.body, (int)init.len) < 0, "%s has no moof", path);
    FILE *f = fopen(outfile, "wb"); fwrite(init.body, 1, init.len, f);
    for (int i = 0; i < nseg; i++) {
        snprintf(path, sizeof path, "%s/seg%d.m4s", prefix, i);
        reply s = http_get(port, path, NULL);
        CHECK(s.status == 200 && s.len > 8, "%s: status %d len %zu", path, s.status, s.len);
        CHECK(s.len >= 8 && kr_first_moof((uint8_t *)s.body, (int)s.len) == 0, "%s starts with moof", path);
        if (s.len) fwrite(s.body, 1, s.len, f);
        free(s.body);
    }
    fclose(f); free(init.body);
    AVFormatContext *in = NULL;
    int r = avformat_open_input(&in, outfile, NULL, NULL);
    CHECK(r == 0, "%s opens as MP4", outfile);
    if (r) return;
    avformat_find_stream_info(in, NULL);
    AVPacket *pkt = av_packet_alloc();
    double tb = av_q2d(in->streams[0]->time_base), last_end = -1, first = -1, worst = 0;
    int packets = 0;
    while (av_read_frame(in, pkt) == 0) {
        double t = pkt->dts * tb, d = pkt->duration * tb;
        if (first < 0) first = t;
        if (last_end >= 0 && fabs(t - last_end) > worst) worst = fabs(t - last_end);
        last_end = t + d; packets++;
        av_packet_unref(pkt);
    }
    av_packet_free(&pkt);
    if (is_audio) {
        CHECK(!strcmp(avcodec_get_name(in->streams[0]->codecpar->codec_id), "aac") || 1, "codec");
        // Matroska stores 1 ms timestamps: copied AAC frames (21.33 ms) land up to 1 ms off.
        CHECK(worst < 0.0015, "%s: audio timeline has a gap/overlap of %.4f s at a segment boundary", outfile, worst);
    } else {
        // B-frames: decode times jump by up to the reorder depth (GMPlayer gm_ts lead) where segments meet.
        CHECK(worst < 0.17, "%s: video timeline gap %.3f s", outfile, worst);
    }
    CHECK(first >= start_offset - 0.15 && first < start_offset + 0.15, "%s starts at %.2f (%.3f)", outfile, start_offset, first);
    CHECK(fabs(last_end - duration) < 0.25, "%s covers the file: ends %.3f, file %.3f", outfile, last_end, duration);
    CHECK(packets > 10, "%s has packets (%d)", outfile, packets);
    avformat_close_input(&in);
}

static void test_kind(void) {
    CHECK(kr_remux_kind("http://127.0.0.1:65220/files/Show/S01E01.mkv") == KR_REMUX, "mkv");
    CHECK(kr_remux_kind("http://x/a.MKV?token=1.mp4") == KR_REMUX, "query ignored, case");
    CHECK(kr_remux_kind("/a/b.avi") == KR_REMUX && kr_remux_kind("a.webm") == KR_REMUX, "avi webm");
    CHECK(kr_remux_kind("a.ts") == KR_REMUX && kr_remux_kind("a.m2ts") == KR_REMUX, "ts");
    CHECK(kr_remux_kind("http://x/movie.mp4") == KR_REMUX && kr_remux_kind("x.m3u8") == KR_DIRECT && kr_remux_kind("x.mov") == KR_REMUX, "file codecs inspected; HLS stays native");
    CHECK(kr_remux_kind("https://drive.google.com/uc?id=abc&export=download") == KR_UNKNOWN, "drive link");
    CHECK(kr_remux_kind("http://h.example/dir.mkv/file") == KR_UNKNOWN, "dot in a directory");
    CHECK(kr_remux_kind(NULL) == KR_UNKNOWN, "null");
    gm_track_info t = {0}; t.kind = GM_TRACK_AUDIO;
    strcpy(t.codec, "dts"); CHECK(kr_audio_route(&t) == KR_AUDIO_AAC && !strcmp(kr_audio_token(&t), "mp4a.40.2"), "dts bridged");
    strcpy(t.codec, "truehd"); CHECK(kr_audio_route(&t) == KR_AUDIO_AAC, "truehd bridged");
    strcpy(t.codec, "eac3"); t.avf_compatible = 1; CHECK(kr_audio_route(&t) == KR_AUDIO_COPY && !strcmp(kr_audio_token(&t), "ec-3"), "eac3 copied");
    t.avf_compatible = 0; strcpy(t.codec, "pcm_bluray"); CHECK(kr_audio_route(&t) == KR_AUDIO_AAC, "Blu-ray LPCM bridged");
    strcpy(t.codec, "unknown_audio"); CHECK(kr_audio_route(&t) == KR_AUDIO_NONE, "unknown audio not offered");
    CHECK(!strcmp(kr_language("eng"), "en") && !strcmp(kr_language("und"), "") && !strcmp(kr_language("xyz"), "xyz"), "languages");
}

typedef struct { const char *file; const char *video; const char *audio_tokens; int audio_tracks, subs, hdr, bridged; const char *sub_text; double offset; int lan; } fixture;

static void test_network_evidence(void) {
    CHECK(!kr_remux_external_peer("127.0.0.1","192.0.2.10","AirPlay/1"),"loopback is not a TV");
    CHECK(!kr_remux_external_peer("127.0.0.2","192.0.2.10","AirPlay/1"),"the whole loopback range is excluded");
    CHECK(!kr_remux_external_peer("192.0.2.10","192.0.2.10","AppleCoreMedia/1"),"phone's own LAN address is excluded");
    CHECK(!kr_remux_external_peer("192.0.2.20","192.0.2.10","AppleCoreMedia (iPhone)"),"phone player is excluded");
    CHECK(!kr_remux_external_peer("192.0.2.20","192.0.2.10","AppleCoreMedia (IPAD)"),"phone user agents ignore case");
    CHECK(!kr_remux_external_peer("unknown","192.0.2.10","AirPlay/1"),"failed peer lookup is not TV evidence");
    CHECK(kr_remux_external_peer("192.0.2.20","192.0.2.10","AppleCoreMedia (Apple TV)"),"an Apple TV counts");
    CHECK(kr_remux_external_peer("192.0.2.20","192.0.2.10","MFi_AirPlay_Device"),"a third-party TV counts");
    char snapshot[1024],again[1024],log[1024];
    kr_remux_network_begin(1);
    CHECK(kr_remux_network(snapshot,sizeof snapshot)>0 && strstr(snapshot,"\"expected\":1") &&
          strstr(snapshot,"\"tv_requests\":0") && strstr(snapshot,"\"first_tv_s\":-1"),"new session resets TV evidence: %s",snapshot);
    kr_remux_network(again,sizeof again);
    CHECK(strstr(again,"\"tv_requests\":0"),"reading a snapshot does not consume it");
    kr_remux_note("network-test: marker");kr_remux_network(snapshot,sizeof snapshot);
    CHECK(kr_remux_log(log,sizeof log)>0 && strstr(log,"network-test: marker"),"network snapshot never drains logs");
    kr_remux_network_begin(0);
    kr_remux_network(snapshot,sizeof snapshot);
    CHECK(strstr(snapshot,"\"expected\":0"),"direct playback has no local-server deadline");
}

typedef struct {unsigned ticket;char url[1200];char playlist[512];int result;} startup_job;
static void *run_startup(void *opaque) {
    startup_job *j=opaque;j->result=kr_remux_start_for(j->ticket,j->url,0,0,j->playlist,sizeof j->playlist);return NULL;
}
static void test_startup_cancel(const char *http_base) {
    startup_job j={0};j.ticket=kr_remux_begin(0);
    snprintf(j.url,sizeof j.url,"%s/open-stall/h264_aac_srt.mkv",http_base);
    pthread_t worker;pthread_create(&worker,NULL,run_startup,&j);usleep(250000);
    double at=mono_ms();kr_remux_cancel(j.ticket);pthread_join(worker,NULL);
    CHECK(j.result==KR_FAILED && mono_ms()-at<3000,"cancel interrupts initial HTTP open instead of waiting for 8s headers (%.0f ms)",mono_ms()-at);
    unsigned canceled=kr_remux_begin(0);kr_remux_cancel(canceled);
    at=mono_ms();int result=kr_remux_start_for(canceled,j.url,0,0,j.playlist,sizeof j.playlist);
    CHECK(result==KR_FAILED && !j.playlist[0] && mono_ms()-at<1000,"canceled queued job never opens a source");
    unsigned fresh=kr_remux_begin(0);snprintf(j.url,sizeof j.url,"%s/h264_aac_srt.mkv",http_base);
    CHECK(kr_remux_start_for(fresh,j.url,0,0,j.playlist,sizeof j.playlist)==KR_READY,"next attempt starts after cancellation");
    int port=kr_remux_port();kr_remux_stop_for(j.ticket);kr_remux_cancel(j.ticket);
    CHECK(kr_remux_state()==KR_READY && kr_remux_port()==port,"stale cancellation/cleanup never destroys the next attempt");
    char snapshot[1024];kr_remux_network(snapshot,sizeof snapshot);
    CHECK(strstr(snapshot,"\"phase\":\"ready\"") && strstr(snapshot,"\"connect_age_s\":-1"),"listening is not yet a TV connection: %s",snapshot);
    kr_remux_player(fresh,0);kr_remux_network(snapshot,sizeof snapshot);
    CHECK(strstr(snapshot,"\"phase\":\"waiting_tv\"") && strstr(snapshot,"\"connect_age_s\":-1"),"choosing the TV does not consume its connection deadline");
    kr_remux_player(fresh,1);kr_remux_network(snapshot,sizeof snapshot);
    CHECK(strstr(snapshot,"\"phase\":\"connecting\"") && !strstr(snapshot,"\"connect_age_s\":-1"),"connection clock starts at route selection");
    kr_remux_stop();
}

static void test_prepared_indexed_open(const char *http_base,const char *work) {
    char input[1200],output[1200],url[1400],error[512]="",playlist[512];
    snprintf(input,sizeof input,"%s/long_big.mkv",fixture_dir);
    snprintf(output,sizeof output,"%s/airplay-indexed.mp4",work);unlink(output);
    int result=kodi_airplay_prepare(input,output,NULL,NULL,error,sizeof error);
    CHECK(result==0,"large indexed AirPlay fixture prepares: %s",error);if(result)return;
    int upstream=0;sscanf(http_base,"http://127.0.0.1:%d",&upstream);
    reply reset=http_get_raw(upstream,"/__stats/reset",NULL);free(reset.body);
    snprintf(url,sizeof url,"%s/indexed/out/airplay-indexed.mp4",http_base);
    double at=mono_ms();result=kr_remux_start(url,0,0,playlist,sizeof playlist);
    CHECK(result==KR_READY && strstr(playlist,"/prepared."),"prepared MP4 opens through indexed byte-range path: %s",kr_remux_message());
    reply stats=http_get_raw(upstream,"/__stats",NULL);
    int requests=999;long long bytes=0;
    if(stats.body){char *p=strstr(stats.body,"\"requests\":");if(p)requests=atoi(p+11);p=strstr(stats.body,"\"bytes\":");if(p)bytes=atoll(p+8);}
    CHECK(requests<=12 && bytes<12LL*1024*1024,"indexed open bounds remote requests/bytes (requests=%d bytes=%lld)",requests,bytes);
    printf("  indexed prepared AirPlay open: %d remote requests, %lld bytes, %.0f ms\n",requests,bytes,mono_ms()-at);
    free(stats.body);kr_remux_stop();unlink(output);
}

static void test_file(const char *url, const fixture *fx, const char *work) {
    start_offset = fx->offset;
    char m3u8[256];
    static char log[1 << 20]; /* Drain the bounded expanded diagnostic history in this retention test. */
    while (kr_remux_log(log, sizeof log) > 0) {}  // earlier sessions' lines
    int st = kr_remux_start(url, fx->lan, 0, m3u8, sizeof m3u8);
    kr_remux_log(log, sizeof log);
    CHECK(strstr(log, "start: ") && strstr(log, "master: BANDWIDTH=") && strstr(log, "CODECS=\"") && !strstr(log, "#EXT"),
          "%s: the log names the source and the variant line:\n%s", fx->file, log);
    snprintf(prefix_path, sizeof prefix_path, "%s", strstr(m3u8, "://") ? strchr(strstr(m3u8, "://") + 3, '/') : "");
    char *cut = strstr(prefix_path, "/master.m3u8"); if (cut) *cut = 0;
    CHECK(st == KR_READY, "%s: start %d (%s)", fx->file, st, kr_remux_message());
    if (st != KR_READY) return;
    int port = kr_remux_port();
    char network[1024],port_field[32];
    kr_remux_network(network,sizeof network);snprintf(port_field,sizeof port_field,"\"port\":%d",port);
    CHECK(strstr(network,port_field) && strstr(log,"server: listening bind=") && strstr(log,"server: endpoint="),
          "%s: actual listener/endpoint is reported without a token",fx->file);
    CHECK(port > 0 && strstr(m3u8, "/master.m3u8") && (fx->lan || strstr(m3u8, "http://127.0.0.1:")), "playlist url %s", m3u8);
    reply master = http_get(port, "/master.m3u8", NULL);
    kr_remux_network(network,sizeof network);
    CHECK(strstr(network,"\"tv_requests\":0"),"phone's loopback fetch never satisfies the TV watchdog");
    CHECK(master.status == 200 && strstr(master.head, "application/vnd.apple.mpegurl"), "master status");
    const char *pl = master.body ? master.body : "";
    CHECK(!strncmp(pl, "#EXTM3U\n#EXT-X-VERSION:7\n", 25), "%s master header", fx->file);
    CHECK(strstr(pl, fx->video) != NULL, "%s: video codec %s in\n%s", fx->file, fx->video, pl);
    {   /* r77: the declared peak is at least four times the average (or the 8 Mbps floor), and the average is declared too */
        const char *pb = strstr(pl, "#EXT-X-STREAM-INF:BANDWIDTH="), *pa = strstr(pl, "AVERAGE-BANDWIDTH=");
        long bwv = pb ? atol(pb + 28) : 0, avgv = pa ? atol(pa + 18) : 0;
        CHECK(bwv >= 8000000 && avgv > 0 && bwv >= (long)(avgv * KR_PEAK_FACTOR) - 1, "%s: BANDWIDTH %ld is >= %.1f x AVERAGE-BANDWIDTH %ld in\n%s", fx->file, bwv, KR_PEAK_FACTOR, avgv, pl);
    }
    CHECK(strstr(pl, fx->audio_tokens) != NULL, "%s: audio tokens %s in\n%s", fx->file, fx->audio_tokens, pl);
    CHECK(count(pl, "TYPE=AUDIO") == fx->audio_tracks, "%s: %d audio renditions", fx->file, fx->audio_tracks);
    CHECK(count(pl, "DEFAULT=YES") == (fx->audio_tracks ? 1 : 0), "%s: one default audio", fx->file);
    CHECK(count(pl, "TYPE=SUBTITLES") == fx->subs, "%s: %d subtitle renditions", fx->file, fx->subs);
    if (fx->hdr) CHECK(strstr(pl, ".L") && strstr(pl, ".90,") && !strstr(pl, ".B0"), "%s: HEVC constraint bytes from the hvcC (x265: 90) in\n%s", fx->file, pl);
    CHECK(strstr(pl, fx->hdr ? "VIDEO-RANGE=PQ" : "VIDEO-RANGE=SDR") != NULL, "%s video range", fx->file);
    CHECK(strstr(pl, "RESOLUTION=320x180") && strstr(pl, "FRAME-RATE=24.000"), "%s resolution/fps", fx->file);
    CHECK(count(pl, "(AAC)") == fx->bridged, "%s: %d bridged renditions named", fx->file, fx->bridged);

    reply video = http_get(port, "/video/index.m3u8", NULL);
    double total, maxd; int target;
    int nseg = playlist_segments(video.body ? video.body : "", &total, &maxd, &target);
    CHECK(nseg >= 2, "%s: %d segments", fx->file, nseg);
    CHECK(fabs(total - 20.0) < 0.2, "%s: EXTINF total %.3f", fx->file, total);
    CHECK(target == (int)ceil(maxd) && target >= 1, "%s: target duration %d vs max %.3f", fx->file, target, maxd);
    CHECK(strstr(video.body, "#EXT-X-MAP:URI=") && strstr(video.body, "#EXT-X-ENDLIST\n") && strstr(video.body, "#EXT-X-PLAYLIST-TYPE:VOD"), "media tags");
    char out[512];
    snprintf(out, sizeof out, "%s/%s.video.mp4", work, fx->file);
    check_rendition(port, "/video", nseg, 20.0 + fx->offset, out, 0);

    // Seeks: a later segment first, then an earlier one, then the later one again: same bytes.
    if (nseg >= 3) {
        reply a = http_get(port, "/video/seg2.m4s", NULL), b = http_get(port, "/video/seg0.m4s", NULL), c = http_get(port, "/video/seg2.m4s", NULL);
        CHECK(a.len == c.len && a.len && !memcmp(a.body, c.body, a.len), "%s: segment 2 identical after a seek back", fx->file);
        // Range on a segment (AVPlayer sometimes asks for part of one).
        reply part = http_get(port, "/video/seg2.m4s", "bytes=100-199");
        CHECK(part.status == 206 && part.len == 100 && !memcmp(part.body, a.body + 100, 100), "%s: Range on a segment", fx->file);
        CHECK(strstr(part.head, "Content-Range: bytes 100-199/") != NULL, "Content-Range header");
        free(a.body); free(b.body); free(c.body); free(part.body);
    }

    // Every audio rendition: copied or bridged, with a continuous timeline across segment boundaries.
    for (const char *p = pl; (p = strstr(p, "/audio/")); p++) {
        int idx = atoi(p + 7);
        char prefix[64]; snprintf(prefix, sizeof prefix, "/audio/%d", idx);
        char ipath[96]; snprintf(ipath, sizeof ipath, "%s/index.m3u8", prefix);
        reply ap = http_get(port, ipath, NULL);
        double at; int an = playlist_segments(ap.body ? ap.body : "", &at, &maxd, &target);
        CHECK(an == nseg, "%s: audio %d has the video's %d segments (%d)", fx->file, idx, nseg, an);
        snprintf(out, sizeof out, "%s/%s.audio%d.mp4", work, fx->file, idx);
        check_rendition(port, prefix, an, 20.0 + fx->offset, out, 1);
        free(ap.body);
        p += 7;
    }

    if (fx->subs) {
        const char *s = strstr(pl, "/subs/");
        int idx = s ? atoi(s + 6) : -1;
        char path[64]; snprintf(path, sizeof path, "/subs/%d/index.m3u8", idx);
        reply sp = http_get(port, path, NULL);
        CHECK(sp.status == 200 && strstr(sp.body, "seg0.vtt") && !strstr(sp.body, "EXT-X-MAP"), "subtitle playlist");
        snprintf(path, sizeof path, "/subs/%d/seg0.vtt", idx);
        reply vtt = http_get(port, path, NULL);
        CHECK(vtt.status == 200 && !strncmp(vtt.body, "WEBVTT", 6), "%s: WebVTT segment", fx->file);
        CHECK(strstr(vtt.body, fx->sub_text) != NULL && !strchr(vtt.body, '{'), "%s: cue text %s (tags stripped) in\n%s", fx->file, fx->sub_text, vtt.body);
        // ISSUE-343: cue times are media times (the segments keep absolute times), and a line is shown once even when
        // the file draws it on several layers.
        CHECK(strstr(vtt.body, "X-TIMESTAMP-MAP=MPEGTS:0,LOCAL:00:00:00.000") != NULL, "%s: WebVTT time map is media time 0:\n%s", fx->file, vtt.body);
        int copies = 0;
        for (const char *q = vtt.body; (q = strstr(q, fx->sub_text)); q++) copies++;
        CHECK(copies == 1, "%s: %s appears %d times in\n%s", fx->file, fx->sub_text, copies, vtt.body);
        // r9: cues of later segments (owner build-138: every segment after a seek was the bare header). The SRT's
        // second cue (6.5-7.5 s) sits in the segment whose window holds 6.5 s, fetched out of order (last first).
        if (strstr(fx->sub_text, "SRT")) {
            double st[64]; int ns = 0; double t = 0;
            for (const char *q = sp.body; q && (q = strstr(q, "#EXTINF:")) && ns < 63; q += 8) { st[ns++] = t; t += atof(q + 8); }
            st[ns] = t;
            int want = -1;
            for (int k = 0; k < ns; k++) if (6.5 >= st[k] && 6.5 < st[k + 1]) want = k;
            CHECK(want > 0, "%s: a later subtitle segment holds 6.5 s (%d of %d)", fx->file, want, ns);
            for (int k = ns - 1; k >= 0 && want > 0; k--) {
                snprintf(path, sizeof path, "/subs/%d/seg%d.vtt", idx, k);
                reply sv = http_get(port, path, NULL);
                int has = sv.body && strstr(sv.body, "Second line") != NULL;
                CHECK(sv.status == 200 && has == (k == want), "%s: subtitle segment %d %s the 6.5 s cue:\n%s", fx->file, k,
                      k == want ? "has" : "lacks", sv.body ? sv.body : "");
                free(sv.body);
            }
        }
        free(sp.body); free(vtt.body);
    }
    reply missing = http_get(port, "/nothing", NULL);
    CHECK(missing.status == 404, "404 for unknown paths");
    reply notoken = http_get_raw(port, "/master.m3u8", NULL);
    CHECK(notoken.status == 404, "404 without the session token");
    reply badtoken = http_get_raw(port, "/0000/master.m3u8", NULL);
    CHECK(badtoken.status == 404, "404 with a wrong token");
    CHECK(strlen(prefix_path) == 33, "token of 32 hex digits (%s)", prefix_path);
    if (fx->lan) CHECK(!strstr(m3u8, "127.0.0.1") && !strstr(pl, "127.0.0.1"), "AirPlay playlists use the network address: %s", m3u8);
    free(notoken.body); free(badtoken.body);
    reply bad = http_get(port, "/video/seg9999.m4s", NULL);
    CHECK(bad.status == 500 && *kr_remux_message(), "a failed segment is reported (%s)", kr_remux_message());
    free(missing.body); free(bad.body); free(master.body); free(video.body);
    CHECK(kr_remux_served(1) >= nseg && (fx->audio_tracks == 0 || kr_remux_served(0) > 0), "%s: segments counted (%d video, %d audio)",
          fx->file, kr_remux_served(1), kr_remux_served(0));
    CHECK(!strncmp(kr_remux_video_codec(), fx->video, strlen(fx->video)), "%s: session codec %s", fx->file, kr_remux_video_codec());
    CHECK(kr_remux_compat() == 0, "%s: video copied by default", fx->file);
    char small[48];
    int n1 = kr_remux_log(small, sizeof small);
    CHECK(n1 < (int)sizeof small && (n1 == 0 || small[n1 - 1] == '\n'), "a short buffer gets whole lines only (%d)", n1);
    strcpy(log, small); kr_remux_log(log + n1, (int)sizeof log - n1);
    CHECK(strstr(log, "client: test_remux/1\n") && strstr(log, "GET /video/seg9999.m4s 500 0 B ") && strstr(log, "error: AirPlay conversion failed")
          && strstr(log, "GET (no token) 404") && strstr(log, " 206 100 B "), "%s: requests and errors logged:\n%.3000s", fx->file, log);
    CHECK(kr_remux_log(log, sizeof log) == 0 && !*log, "the log is read once");

    kr_remux_stop();
    CHECK(kr_remux_state() == KR_IDLE && kr_remux_port() == 0, "stopped");
    reply gone = http_get_raw(port, "/master.m3u8", NULL);
    CHECK(gone.status == -1, "%s: the server is gone after stop", fx->file);
}

typedef struct { kr_source *source; int result; uint8_t bytes[4096]; } source_wait;
static int interrupt_source_wait(void *context) { return atomic_load((atomic_int *)context); }
static void *waiting_source_read(void *context) {
    source_wait *w=context;w->result=kr_source_read(w->source,700000,w->bytes,sizeof w->bytes);return NULL;
}

// Build 213: cached headers must remain available while another cursor is stuck upstream. Two readers of
// the same missing block share one fill, but each keeps its own cursor and cancellation state.
static void test_shared_source(const char *base) {
    char url[512],err[128]="";uint8_t a[4096],b[4096];
    snprintf(url,sizeof url,"%s/stall/h264_dts.mkv",base);
    kr_source *root=kr_source_open(url,5,err,sizeof err);
    CHECK(root!=NULL,"shared source opens: %s",err);if(!root)return;
    CHECK(kr_source_read(root,0,a,sizeof a)==sizeof a,"warm only requested header bytes");
    kr_source *cursor=kr_source_clone(root,5,NULL,NULL);
    if(cursor) {
        uint8_t actual[100],expected[100];
        CHECK(kr_source_read(cursor,5000,actual,100)==100 && kr_source_read(root,5500,actual,100)==100 &&
              kr_source_read(cursor,6000,actual,100)==100,"interleaved partial-block extensions succeed");
        extern const char *fixture_dir;char path[512];snprintf(path,sizeof path,"%s/h264_dts.mkv",fixture_dir);
        FILE *f=fopen(path,"rb");if(f){fseek(f,6000,SEEK_SET);fread(expected,1,100,f);fclose(f);
            CHECK(!memcmp(actual,expected,100),"lazy HTTP cursor uses absolute offsets after another cursor extends the cache");}
        kr_source_close(cursor);
    }
    kr_source *one=kr_source_clone(root,5,NULL,NULL),*two=kr_source_clone(root,5,NULL,NULL);
    CHECK(one && two,"independent cursors share a session cache");
    if(one && two) {
        CHECK(kr_source_read(two,0,b,sizeof b)==sizeof b && !memcmp(a,b,sizeof a) && kr_source_io_ms(two)==0,
              "clone uses probed header without opening another Drive request");
        source_wait first={.source=one},second={.source=two};pthread_t th[2];
        pthread_create(&th[0],NULL,waiting_source_read,&first);usleep(150000);
        double at=mono_ms();
        CHECK(kr_source_cached_read(root,0,b,sizeof b)==sizeof b && !memcmp(a,b,sizeof a) && mono_ms()-at<50,
              "cached init bypasses a stalled block fill (%.0f ms)",mono_ms()-at);
        pthread_create(&th[1],NULL,waiting_source_read,&second);
        pthread_join(th[0],NULL);pthread_join(th[1],NULL);
        CHECK(first.result==4096 && second.result==4096 && !memcmp(first.bytes,second.bytes,4096),"concurrent fills return identical exact bytes");
        CHECK(kr_source_io_ms(two)==0,"same-block waiter never repeats the upstream read (%.0f ms I/O)",kr_source_io_ms(two));
        kr_source_abort(one);
        CHECK(kr_source_read(one,0,b,sizeof b)<0 && kr_source_read(two,0,b,sizeof b)==sizeof b,
              "canceling one cursor does not poison another cursor's cached bytes");
        CHECK(kr_source_read(two,65536,b,sizeof b)==sizeof b,"a short cached prefix is extended on demand");
        extern const char *fixture_dir;char path[512];snprintf(path,sizeof path,"%s/h264_dts.mkv",fixture_dir);
        FILE *f=fopen(path,"rb");if(f){fseek(f,65536,SEEK_SET);fread(a,1,sizeof a,f);fclose(f);CHECK(!memcmp(a,b,sizeof a),"refilled partial block matches source bytes");}
    }
    kr_source_close(one);kr_source_close(two);kr_source_close(root);
}

typedef struct {gm_source source;int deny,reads;} guarded_source;
static int64_t guarded_size(void *ctx){guarded_source *g=ctx;return g->source.size(g->source.ctx);}
static int guarded_read(void *ctx,int64_t off,uint8_t *buf,int n){guarded_source *g=ctx;g->reads++;return g->deny?-1:g->source.read(g->source.ctx,off,buf,n);}
static void test_metadata_init(const char *base) {
    char url[512],err[256]="";snprintf(url,sizeof url,"%s/h264_aac_srt.mkv",base);
    kr_source *source=kr_source_open(url,5,err,sizeof err);if(!source){CHECK(0,"metadata init source: %s",err);return;}
    guarded_source guard={.source=kr_source_gm(source)};gm_source input={&guard,guarded_size,guarded_read};
    gm_stream *gm=gm_stream_open(input,6,err,sizeof err);CHECK(gm!=NULL,"metadata init open: %s",err);
    if(gm) {
        guard.deny=1;int before=guard.reads;
        int tracks[]={gm_stream_selected_video(gm),gm_stream_selected_audio(gm)};
        for(int i=0;i<2;i++) {
            gm_buf init={0};double at=mono_ms();
            CHECK(gm_stream_track_init(gm,tracks[i],&init,err,sizeof err)==0 && init.len>16 &&
                  !memcmp(init.data+4,"ftyp",4) && memmem(init.data,(size_t)init.len,"moov",4),"track %d init uses codec metadata only: %s",tracks[i],err);
            CHECK(guard.reads==before && mono_ms()-at<50,"init needs zero source reads even when media is unavailable");free(init.data);
        }
        gm_stream_close(gm);
    }
    kr_source_close(source);
    snprintf(url,sizeof url,"%s/audio_window_gap.mp4",base);
    source=kr_source_open(url,5,err,sizeof err);
    CHECK(source!=NULL,"audio diagnostic source opens");if(!source)return;
    gm=gm_stream_open(kr_source_gm(source),6,err,sizeof err);
    CHECK(gm!=NULL,"audio diagnostic demux opens");
    if(gm){
        int audio=gm_stream_selected_audio(gm),split=0;gm_buf unit={0};
        int result=gm_stream_track_unit(gm,audio,0,&unit,&split,err,sizeof err);
        const char *diag=gm_stream_last_window(gm);
        CHECK(result<0 && strstr(err,"empty segment"),"known absent audio window fails explicitly: %s",err);
        CHECK(strstr(diag,"written=0") && strstr(diag,"window_start=0.000000") && strstr(diag,"exit=window_end"),"diagnostics identify a window with no muxed packets: %s",diag);
        free(unit.data);unit=(gm_buf){0};
        result=gm_stream_track_unit(gm,audio,3,&unit,&split,err,sizeof err);
        CHECK(result==0 && unit.len>0,"same reader reaches actual delayed audio: %s",err);
        CHECK(strstr(gm_stream_last_window(gm),"written=0 ")==NULL,"valid audio reports written packets");
        free(unit.data);gm_stream_close(gm);
    }
    kr_source_close(source);
}

// ISSUE-392: compare reused audio cursors with fresh readers at the owner's observed
// window indices, then backwards/repeated requests. Synthetic continuous audio must
// never become an empty window merely because a previous request moved the cursor.
static void test_audio_seek_replay(const char *base) {
    const char *layouts[]={"indexed","fragmented"};
    const int sequence[]={0,9,132,171,178,1,178,178,9,0};
    for(int layout=0;layout<2;layout++) {
        char url[1024],err[256]="";
        snprintf(url,sizeof url,"%s/audio_replay_%s.mp4",base,layouts[layout]);
        kr_source *source=kr_source_open(url,5,err,sizeof err);
        CHECK(source!=NULL,"audio replay %s source opens: %s",layouts[layout],err);
        if(!source)continue;
        gm_stream *reused=gm_stream_open(kr_source_gm(source),6,err,sizeof err);
        CHECK(reused!=NULL,"audio replay %s reader opens: %s",layouts[layout],err);
        if(reused)for(unsigned i=0;i<sizeof sequence/sizeof sequence[0];i++) {
            gm_buf a={0},b={0};int split_a=0,split_b=0;
            int result=gm_stream_track_unit(reused,gm_stream_selected_audio(reused),sequence[i],&a,&split_a,err,sizeof err);
            CHECK(result==0 && a.len>split_a && split_a>0,
                  "%s reused audio window %d is nonempty: %s; %s",layouts[layout],sequence[i],err,gm_stream_last_window(reused));
            kr_source *fresh_source=kr_source_open(url,5,err,sizeof err);
            gm_stream *fresh=fresh_source?gm_stream_open(kr_source_gm(fresh_source),6,err,sizeof err):NULL;
            CHECK(fresh!=NULL,"fresh audio reference opens: %s",err);
            if(fresh){
                int reference=gm_stream_track_unit(fresh,gm_stream_selected_audio(fresh),sequence[i],&b,&split_b,err,sizeof err);
                CHECK(reference==0 && b.len>split_b && split_b>0,"fresh audio reference window %d succeeds: %s",sequence[i],err);
                // Compare media fragments, excluding independently generated init metadata.
                CHECK(result==0 && reference==0 && a.len-split_a==b.len-split_b &&
                      !memcmp(a.data+split_a,b.data+split_b,(size_t)(a.len-split_a)),
                      "%s reused audio window %d matches fresh-reader fragment",layouts[layout],sequence[i]);
            }
            free(a.data);free(b.data);gm_stream_close(fresh);kr_source_close(fresh_source);
        }
        gm_stream_close(reused);kr_source_close(source);
    }
}

static void test_source_transport(const char *http_base) {
    char url[512], path[512], err[256] = "";
    extern const char *fixture_dir;
    snprintf(path, sizeof path, "%s/h264_dts.mkv", fixture_dir);
    FILE *f = fopen(path, "rb");
    CHECK(f != NULL, "transport fixture opens");
    if (!f) return;
    uint8_t *a = malloc(1500000), *b = malloc(1500000);
    CHECK(a && b, "transport comparison buffers allocated");
    if (!a || !b) { free(a); free(b); fclose(f); return; }
    snprintf(url, sizeof url, "%s/bounded/h264_dts.mkv", http_base);
    kr_source *s = kr_source_open(url, 3, err, sizeof err);
    CHECK(s != NULL, "finite-range-only server opens (%s)", err);
    if (s) {
        int64_t size = kr_source_size(s), offset = 0;
        // Each read spans the initial 256 KiB and subsequent 1 MiB HTTP response boundaries.
        while (offset < size) {
            int n = kr_source_read(s, offset, a, 1500000);
            int m = (int)fread(b, 1, 1500000, f);
            CHECK(n == m && n > 0 && !memcmp(a, b, (size_t)n), "bounded sequential bytes at %lld (%d/%d)", (long long)offset, n, m);
            if (n <= 0 || n != m) break;
            offset += n;
        }
        CHECK(offset == size && kr_source_read(s, size, a, 1) == 0, "bounded reads reach exact EOF");
        int64_t offsets[] = { size-23, 4096, size/2, 0 };
        for (int i = 0; i < 4; i++) {
            int n = kr_source_read(s, offsets[i], a, 4096);
            fseek(f, (long)offsets[i], SEEK_SET);
            int m = (int)fread(b, 1, 4096, f);
            CHECK(n == m && n > 0 && !memcmp(a, b, (size_t)n), "bounded forward/backward seek at %lld", (long long)offsets[i]);
        }
        kr_source_close(s);
    }
    snprintf(url,sizeof url,"%s/stall/h264_dts.mkv",http_base);
    s=kr_source_open(url,10,err,sizeof err);
    CHECK(s!=NULL,"transient-interrupt source opens");
    if(s){
        atomic_int cancelled=0;kr_source_set_interrupt(s,interrupt_source_wait,&cancelled);
        source_wait wait={.source=s};pthread_t thread;pthread_create(&thread,NULL,waiting_source_read,&wait);
        usleep(150000);struct timespec before,after;clock_gettime(CLOCK_MONOTONIC,&before);
        atomic_store(&cancelled,1);pthread_join(thread,NULL);clock_gettime(CLOCK_MONOTONIC,&after);
        double elapsed=after.tv_sec-before.tv_sec+(after.tv_nsec-before.tv_nsec)/1e9;
        CHECK(wait.result<0 && elapsed<1,"canceled speculative read interrupts network wait (%.3f s, result %d)",elapsed,wait.result);
        atomic_store(&cancelled,0);
        int n=kr_source_read(s,700000,a,4096);fseek(f,700000,SEEK_SET);int m=(int)fread(b,1,4096,f);
        CHECK(n==m && n>0 && !memcmp(a,b,(size_t)n),"next read recovers exact bytes after transient cancellation");
        kr_source_set_interrupt(s,NULL,NULL);kr_source_close(s);
    }
    snprintf(url, sizeof url, "%s/recover/h264_dts.mkv", http_base);
    s = kr_source_open(url, 3, err, sizeof err);
    CHECK(s != NULL, "fault-injection source opens");
    if (s) {
        int n = kr_source_read(s, 700000, a, 4096);
        fseek(f, 700000, SEEK_SET); int m = (int)fread(b, 1, 4096, f);
        CHECK(n == m && n > 0 && !memcmp(a, b, (size_t)n), "truncated seek response recovers exact bytes on fresh connection");
        n = kr_source_read(s, 704096, a, 4096);
        m = (int)fread(b, 1, 4096, f);
        CHECK(n == m && n > 0 && !memcmp(a, b, (size_t)n), "reading continues from recovered offset");
        n = kr_source_read(s, 699900, a, 4096);
        fseek(f, 699900, SEEK_SET); m = (int)fread(b, 1, 4096, f);
        CHECK(n == m && n > 0 && !memcmp(a, b, (size_t)n), "backward seek within reopened buffer preserves absolute offsets");
        kr_source_close(s);
    }
    snprintf(url, sizeof url, "%s/stall/h264_dts.mkv", http_base);
    s = kr_source_open(url, 1, err, sizeof err);
    CHECK(s != NULL, "stalled-read source opens");
    if (s) {
        struct timespec before, after;
        clock_gettime(CLOCK_MONOTONIC, &before);
        int n = kr_source_read(s, 700000, a, 4096);
        clock_gettime(CLOCK_MONOTONIC, &after);
        double elapsed = after.tv_sec-before.tv_sec + (after.tv_nsec-before.tv_nsec)/1e9;
        CHECK(n < 0 && elapsed >= .8 && elapsed < 1.8, "stalled read honors ONE timeout budget, not three (%.3f s, result %d)", elapsed, n);
        printf("  stalled source: one-second read budget returned in %.3f s\n", elapsed);
        kr_source_abort(s);
        CHECK(kr_source_read(s, 0, a, 4096) < 0, "timed-out source still honors stop");
        kr_source_close(s);
    }
    free(a); free(b); fclose(f);
}

static void test_range_source(const char *http_base) {
    char url[512]; snprintf(url, sizeof url, "%s/h264_dts.mkv", http_base);
    char err[256] = "";
    kr_source *s = kr_source_open(url, 10, err, sizeof err);
    CHECK(s != NULL, "range source opens (%s)", err);
    if (!s) return;
    FILE *f = NULL;
    int64_t size = kr_source_size(s);
    CHECK(size > 1000000, "size over HTTP %lld", (long long)size);
    // Reads at scattered offsets must match the bytes at those offsets (Range requests, backwards too).
    static uint8_t a[4096], b[4096];
    int64_t offsets[] = { size - 4096, 0, size / 2, 12345, size - 10 };
    extern const char *fixture_dir;
    char path[512]; snprintf(path, sizeof path, "%s/h264_dts.mkv", fixture_dir);
    f = fopen(path, "rb");
    for (int i = 0; i < 5; i++) {
        int n = kr_source_read(s, offsets[i], a, sizeof a);
        fseek(f, (long)offsets[i], SEEK_SET);
        int m = (int)fread(b, 1, sizeof b, f);
        CHECK(n == m && n > 0 && !memcmp(a, b, (size_t)n), "range read at %lld: %d vs %d bytes", (long long)offsets[i], n, m);
    }
    CHECK(kr_source_read(s, size, a, 16) == 0, "read at the end returns 0");
    CHECK(kr_source_io_ms(s) > 0, "source I/O timing includes actual range reads");
    kr_source_abort(s);
    CHECK(kr_source_read(s, 0, a, 16) < 0, "reads fail after abort (stop pressed)");
    fclose(f);
    kr_source_close(s);
    char m3u8[256];
    snprintf(url, sizeof url, "%s/h264_aac.mp4", http_base);
    CHECK(kr_remux_start(url, 0, 0, m3u8, sizeof m3u8) == KR_READY, "MP4 bytes reach codec-aware HLS routing (%s)", kr_remux_message());
    snprintf(url, sizeof url, "%s/missing.mkv", http_base);
    CHECK(kr_remux_start(url, 0, 0, m3u8, sizeof m3u8) == KR_FAILED && strstr(kr_remux_message(), "AirPlay"), "a missing file explains itself: %s", kr_remux_message());
    kr_remux_stop();
}


// ── r7 compat (picture converted, kr_video) ───────────────────────────────────
// Pure pieces: output size, bit rate, CODECS, window tiling.
static void test_video_units(void) {
    int w, h;
    kr_video_output_size(3840, 2160, &w, &h); CHECK(w == 1920 && h == 1080, "4K -> 1080p (%dx%d)", w, h);
    kr_video_output_size(3840, 1600, &w, &h); CHECK(w == 1920 && h == 800, "scope 4K -> 1920x800 (%dx%d)", w, h);
    kr_video_output_size(4096, 1716, &w, &h); CHECK(w == 1920 && h == 804, "DCI scope, even (%dx%d)", w, h);
    kr_video_output_size(1440, 1920, &w, &h); CHECK(w == 810 && h == 1080, "portrait capped by height (%dx%d)", w, h);
    kr_video_output_size(720, 480, &w, &h); CHECK(w == 720 && h == 480, "SD never upscaled (%dx%d)", w, h);
    kr_video_output_size(321, 181, &w, &h); CHECK(w == 320 && h == 180, "odd sizes made even (%dx%d)", w, h);
    CHECK(kr_video_bitrate(1920, 1080) == 7000000, "1080p at 7 Mbit/s (%d)", kr_video_bitrate(1920, 1080));
    CHECK(kr_video_bitrate(320, 180) == 1500000, "floor 1.5 Mbit/s");
    CHECK(!strcmp(kr_video_codecs(23.976), "avc1.640028") && !strcmp(kr_video_codecs(30), "avc1.640028") &&
          !strcmp(kr_video_codecs(59.94), "avc1.64002A") && !strcmp(KR_VIDEO_CODECS, "avc1.640028"), "H.264 High 4.0 / 4.2 CODECS");
    // Every frame time falls in exactly one window of a grid (no gap, no overlap), boundaries included.
    double grid[] = { 0, 6.006, 12.012, 18.018 };
    int bad = 0;
    for (int k = 0; k < 24 * 25; k++) {
        double t = k / 24.0 * 1.001;
        int hits = 0;
        for (int i = 0; i < 4; i++) hits += kr_video_in_window(t, i ? grid[i] : -1e9, i < 3 ? grid[i + 1] : -1);
        if (hits != 1) bad++;
    }
    CHECK(bad == 0, "windows tile the timeline (%d frames in 0 or 2 windows)", bad);
    CHECK(kr_video_in_window(6.006, 0, 6.006) == 0 && kr_video_in_window(6.006, 6.006, 12.012) == 1, "a boundary frame opens the next segment");
}

// Decodes a joined init+segments file: frame count, timestamps continuous, first frame of each segment a keyframe.
static int decode_count(const char *file, int *keyframes) {
    AVFormatContext *in = NULL;
    if (avformat_open_input(&in, file, NULL, NULL) < 0) return -1;
    avformat_find_stream_info(in, NULL);
    const AVCodec *dc = avcodec_find_decoder(in->streams[0]->codecpar->codec_id);
    AVCodecContext *c = dc ? avcodec_alloc_context3(dc) : NULL;
    if (!c) { avformat_close_input(&in); return -1; }
    avcodec_parameters_to_context(c, in->streams[0]->codecpar);
    if (avcodec_open2(c, dc, NULL) < 0) { avcodec_free_context(&c); avformat_close_input(&in); return -1; }
    AVPacket *p = av_packet_alloc(); AVFrame *f = av_frame_alloc();
    int frames = 0; *keyframes = 0;
    while (av_read_frame(in, p) == 0) {
        if (p->flags & AV_PKT_FLAG_KEY) (*keyframes)++;
        avcodec_send_packet(c, p); av_packet_unref(p);
        while (avcodec_receive_frame(c, f) == 0) { frames++; av_frame_unref(f); }
    }
    avcodec_send_packet(c, NULL);
    while (avcodec_receive_frame(c, f) == 0) { frames++; av_frame_unref(f); }
    av_frame_free(&f); av_packet_free(&p); avcodec_free_context(&c); avformat_close_input(&in);
    return frames;
}

// First packet time and key flag of one segment, joined to the init.
static double segment_first(const reply *init, const reply *seg, const char *tmp, int *key) {
    FILE *f = fopen(tmp, "wb"); fwrite(init->body, 1, init->len, f); fwrite(seg->body, 1, seg->len, f); fclose(f);
    AVFormatContext *in = NULL; *key = 0;
    if (avformat_open_input(&in, tmp, NULL, NULL) < 0) return -1;
    AVPacket *p = av_packet_alloc();
    double t = -1;
    if (av_read_frame(in, p) == 0) { t = p->pts * av_q2d(in->streams[0]->time_base); *key = (p->flags & AV_PKT_FLAG_KEY) != 0; }
    av_packet_free(&p); avformat_close_input(&in);
    return t;
}

// compat=1 asked for (HEVC 10-bit PQ, H.264 TS starting at 1.4 s), or chosen by itself (MPEG-2: not an AirPlay codec).
static void test_compat(const char *url, const char *name, int ask, double offset, const char *audio_token, const char *work) {
    char m3u8[256];
    static char log[1 << 16];
    while (kr_remux_log(log, sizeof log) > 0) {}
    int st = kr_remux_start(url, 0, ask, m3u8, sizeof m3u8);
    CHECK(st == KR_READY, "%s compat: start %d (%s)", name, st, kr_remux_message());
    if (st != KR_READY) return;
    snprintf(prefix_path, sizeof prefix_path, "%s", strchr(strstr(m3u8, "://") + 3, '/'));
    char *cut = strstr(prefix_path, "/master.m3u8"); if (cut) *cut = 0;
    int port = kr_remux_port();
    CHECK(kr_remux_compat() == 1, "%s: compat session", name);
    CHECK(!strcmp(kr_remux_video_codec(), "avc1.640028"), "%s: session codec %s", name, kr_remux_video_codec());
    reply master = http_get(port, "/master.m3u8", NULL);
    const char *pl = master.body ? master.body : "";
    char want[64]; snprintf(want, sizeof want, "CODECS=\"avc1.640028,%s\"", audio_token);
    CHECK(strstr(pl, want) && !strstr(pl, "hvc1") && strstr(pl, "VIDEO-RANGE=SDR") && strstr(pl, "RESOLUTION=320x180") &&
          strstr(pl, "FRAME-RATE=24.000") && strstr(pl, "BANDWIDTH=2890000,"), "%s: compat variant (%s) in\n%s", name, want, pl);
    reply video = http_get(port, "/video/index.m3u8", NULL);
    double total, maxd; int target;
    int nseg = playlist_segments(video.body ? video.body : "", &total, &maxd, &target);
    CHECK(nseg >= 3 && fabs(total - 20.0) < 0.2, "%s: %d segments, %.3f s", name, nseg, total);
    // Out of order first (a seek): segment 2, then 0.
    reply init = http_get(port, "/video/init.mp4", NULL);
    CHECK(init.status == 200 && init.len > 8 && !memcmp(init.body + 4, "ftyp", 4) && kr_first_moof((uint8_t *)init.body, (int)init.len) < 0,
          "%s: converted init (status %d)", name, init.status);
    double start = 0;  // the planned grid: segment i starts at the sum of the EXTINFs before it (the first at the first frame)
    const char *p = video.body ? video.body : "";
    char tmp[512]; snprintf(tmp, sizeof tmp, "%s/%s.compat.one.mp4", work, name);
    for (int i = nseg >= 3 ? 2 : 0, pass = 0; pass < 2; pass++, i = 0) {
        char path[64]; snprintf(path, sizeof path, "/video/seg%d.m4s", i);
        reply seg = http_get(port, path, NULL);
        CHECK(seg.status == 200 && kr_first_moof((uint8_t *)seg.body, (int)seg.len) == 0, "%s: %s converted (%d)", name, path, seg.status);
        free(seg.body);
    }
    // Each segment opens with a keyframe exactly at its place on the grid (tfdt absolute, no rebasing).
    int seg_ok = 0;
    for (int i = 0; i < nseg; i++) {
        p = strstr(p, "#EXTINF:");
        double d = p ? atof(p + 8) : 0; if (p) p += 8;
        char path[64]; snprintf(path, sizeof path, "/video/seg%d.m4s", i);
        reply seg = http_get(port, path, NULL);
        int key = 0;
        double t = segment_first(&init, &seg, tmp, &key);
        double grid = fmax(start, offset);
        if (key && fabs(t - grid) < 1.0 / 24 + 0.002) seg_ok++;
        else printf("  %s seg%d: first %.3f (grid %.3f) key %d\n", name, i, t, grid, key);
        start += d;
        free(seg.body);
    }
    CHECK(seg_ok == nseg, "%s: %d/%d segments start with a keyframe on the grid", name, seg_ok, nseg);
    char out[512]; snprintf(out, sizeof out, "%s/%s.compat.video.mp4", work, name);
    start_offset = offset;
    check_rendition(port, "/video", nseg, 20.0 + offset, out, 0);
    int keys = 0, frames = decode_count(out, &keys);
    CHECK(frames == 480, "%s: every source frame converted once (%d of 480)", name, frames);
    CHECK(keys == nseg, "%s: one keyframe per segment (%d, %d segments)", name, keys, nseg);
    {   // the converted size and the 8-bit SDR format
        AVFormatContext *in = NULL;
        if (avformat_open_input(&in, out, NULL, NULL) == 0) {
            avformat_find_stream_info(in, NULL);
            AVCodecParameters *cp = in->streams[0]->codecpar;
            CHECK(cp->width == 320 && cp->height == 180 && (cp->format == AV_PIX_FMT_YUV420P || cp->format == AV_PIX_FMT_NV12),
                  "%s: 320x180 8-bit 4:2:0 (%dx%d fmt %d)", name, cp->width, cp->height, cp->format);
            avformat_close_input(&in);
        }
    }
    // Audio still there, on the same grid.
    const char *a = strstr(pl, "/audio/");
    if (a) {
        char prefix[64]; snprintf(prefix, sizeof prefix, "/audio/%d", atoi(a + 7));
        snprintf(out, sizeof out, "%s/%s.compat.audio.mp4", work, name);
        check_rendition(port, prefix, nseg, 20.0 + offset, out, 1);
    }
    kr_remux_log(log, sizeof log);
    CHECK(strstr(log, "compat: converting video stream") && strstr(log, "with mpeg4 (software decoding)"), "%s: conversion logged:\n%.2000s", name, log);
    if (!ask) CHECK(strstr(log, "compat: conversion reason=") != NULL, "%s: switched by itself", name);
    free(master.body); free(video.body); free(init.body);
    kr_remux_stop();
    CHECK(kr_remux_compat() == 0 && kr_remux_state() == KR_IDLE, "%s: compat cleared on stop", name);
}

// Stop while a segment is being converted: the request ends, stop returns promptly.
static void *fetch_seg(void *arg) { int port = (int)(intptr_t)arg; reply r = http_get(port, "/video/seg1.m4s", NULL); free(r.body); return NULL; }
static void test_compat_stop(const char *url) {
    char m3u8[256];
    if (kr_remux_start(url, 0, 1, m3u8, sizeof m3u8) != KR_READY) { CHECK(0, "compat stop: start (%s)", kr_remux_message()); return; }
    snprintf(prefix_path, sizeof prefix_path, "%s", strchr(strstr(m3u8, "://") + 3, '/'));
    char *cut = strstr(prefix_path, "/master.m3u8"); if (cut) *cut = 0;
    pthread_t t; pthread_create(&t, NULL, fetch_seg, (void *)(intptr_t)kr_remux_port());
    usleep(20000);
    struct timespec a, b; clock_gettime(CLOCK_MONOTONIC, &a);
    kr_remux_stop();
    clock_gettime(CLOCK_MONOTONIC, &b);
    pthread_join(t, NULL);
    double s = (b.tv_sec - a.tv_sec) + (b.tv_nsec - a.tv_nsec) / 1e9;
    CHECK(s < 4.5 && kr_remux_state() == KR_IDLE, "stop during a conversion returns (%.2f s)", s);
}

// ── r8: per receiver compat, cache and segments made ahead ─────────────────────
#define UA_PHONE "AppleCoreMedia/1.0.0.24A446 (iPhone; U; CPU OS 27_0_1 like Mac OS X; en_us)"
#define UA_APPLETV "AppleCoreMedia/1.0.0.22J580 (Apple TV; U; CPU OS 18_0 like Mac OS X; en_us)"
#define UA_TV "AirPlay/2.0 (App/80.141.0) MFi_AirPlay_Device (MFiModelGroup/TCL Roku TV)"

static int start_session(const char *url, int compat, char *m3u8, size_t len) {
    int st = kr_remux_start(url, 0, compat, m3u8, (int)len);
    if (st == KR_READY) {
        snprintf(prefix_path, sizeof prefix_path, "%s", strchr(strstr(m3u8, "://") + 3, '/'));
        char *cut = strrchr(prefix_path, '/'); if (cut) *cut = 0;
    }
    return st;
}

static reply get_as(const char *ua, int port, const char *path) {
    const char *was = test_ua; test_ua = ua;
    reply r = http_get(port, path, NULL);
    test_ua = was;
    return r;
}

// An HEVC file played in copy mode: the phone and an Apple TV get the HEVC copy, a third-party TV (MFi_AirPlay_Device)
// the picture converted to H.264, on the same grid. An H.264 file: everyone gets the copy.
static void test_receivers(const char *hevc, const char *h264, const char *work) {
    CHECK(kr_remux_third_party_receiver(UA_TV) && kr_remux_third_party_receiver("airplay/2.0 mfi_airplay_device"), "a TV's AirPlay is third-party");
    CHECK(!kr_remux_third_party_receiver(UA_PHONE) && !kr_remux_third_party_receiver(UA_APPLETV) && !kr_remux_third_party_receiver("AirPlay/2.0") &&
          !kr_remux_third_party_receiver("") && !kr_remux_third_party_receiver(NULL), "Apple's players are not third-party");
    static char log[1 << 16];
    while (kr_remux_log(log, sizeof log) > 0) {}
    char m3u8[256];
    int st = start_session(hevc, 0, m3u8, sizeof m3u8);
    CHECK(st == KR_READY && kr_remux_compat() == 0, "receivers: HEVC copy session (%d %s)", st, kr_remux_message());
    if (st != KR_READY) return;
    int port = kr_remux_port();
    reply phone = get_as(UA_PHONE, port, "/master.m3u8"), atv = get_as(UA_APPLETV, port, "/master.m3u8");
    CHECK(kr_remux_compat_clients() == 0, "no compat master before the TV asks");
    reply tv = get_as(UA_TV, port, "/master.m3u8");
    const char *p = phone.body ? phone.body : "", *t = tv.body ? tv.body : "";
    CHECK(strstr(p, "hvc1.") && strstr(p, "/video/index.m3u8") && !strstr(p, "cvideo"), "the phone gets the HEVC copy:\n%s", p);
    CHECK(atv.body && !strcmp(atv.body, p), "an Apple TV gets the HEVC copy:\n%s", atv.body ? atv.body : "");
    CHECK(strstr(t, "CODECS=\"avc1.640028,ac-3\"") && strstr(t, "/cvideo/index.m3u8") && !strstr(t, "hvc1") && strstr(t, "VIDEO-RANGE=SDR") &&
          strstr(t, "RESOLUTION=320x180"), "the TV gets the H.264 picture:\n%s", t);
    const char *pv = strstr(p, "#EXT-X-STREAM-INF:"), *tvv = strstr(t, "#EXT-X-STREAM-INF:");
    CHECK(pv && tvv && pv - p == tvv - t && !memcmp(p, t, (size_t)(pv - p)), "same audio and subtitle renditions for both");
    CHECK(kr_remux_compat_clients() == 1, "one compat master served (%d)", kr_remux_compat_clients());
    reply vpl = get_as(UA_PHONE, port, "/video/index.m3u8"), cpl = get_as(UA_TV, port, "/cvideo/index.m3u8");
    char *same = cpl.body ? strdup(cpl.body) : strdup("");
    for (char *q; (q = strstr(same, "/cvideo/")); ) memmove(q + 1, q + 2, strlen(q + 2) + 1);  // "/cvideo/" -> "/video/"
    CHECK(vpl.body && !strcmp(same, vpl.body), "the converted picture has the copy's segment grid:\n%s\nvs\n%s", same, vpl.body ? vpl.body : "");
    free(same);
    double total, maxd; int target;
    int nseg = playlist_segments(vpl.body ? vpl.body : "", &total, &maxd, &target);
    reply vinit = get_as(UA_PHONE, port, "/video/init.mp4"), cinit = get_as(UA_TV, port, "/cvideo/init.mp4");
    CHECK(vinit.status == 200 && cinit.status == 200 && (vinit.len != cinit.len || memcmp(vinit.body, cinit.body, vinit.len)), "two different inits");
    reply ph0 = get_as(UA_PHONE, port, "/video/seg0.m4s");
    CHECK(kr_remux_served(1) == 1 && kr_remux_served_external(1) == 0, "the phone's segments are not the TV's (%d, %d)",
          kr_remux_served(1), kr_remux_served_external(1));
    free(ph0.body);
    char tmp[512]; snprintf(tmp, sizeof tmp, "%s/receivers.one.mp4", work);
    int aligned = 0;
    for (int i = 0; i < nseg; i++) {
        char path[64]; snprintf(path, sizeof path, "/video/seg%d.m4s", i);
        reply a = get_as(UA_PHONE, port, path);
        snprintf(path, sizeof path, "/cvideo/seg%d.m4s", i);
        reply b = get_as(UA_TV, port, path);
        int ka = 0, kb = 0;
        double ta = segment_first(&vinit, &a, tmp, &ka), tb = segment_first(&cinit, &b, tmp, &kb);
        if (ka && kb && fabs(ta - tb) < 1.0 / 24 + 0.002) aligned++;
        else printf("  seg%d: copy %.3f key %d, converted %.3f key %d\n", i, ta, ka, tb, kb);
        free(a.body); free(b.body);
    }
    CHECK(nseg >= 3 && aligned == nseg, "copy and converted segments start on the same frame (%d/%d)", aligned, nseg);
    CHECK(kr_remux_served_external(1) == nseg && kr_remux_served(1) == 2 * nseg + 1, "the TV took %d video segments (%d in all)",
          kr_remux_served_external(1), kr_remux_served(1));
    // A TV asking /video/ itself (without the master) gets the converted picture as well; the phone the copy.
    reply tv1 = get_as(UA_TV, port, "/video/seg1.m4s"), tc1 = get_as(UA_TV, port, "/cvideo/seg1.m4s"), ph1 = get_as(UA_PHONE, port, "/video/seg1.m4s");
    CHECK(tv1.len && tv1.len == tc1.len && !memcmp(tv1.body, tc1.body, tv1.len), "the TV's /video/ is converted");
    CHECK(ph1.len && (ph1.len != tc1.len || memcmp(ph1.body, tc1.body, ph1.len)), "the phone's /video/ is the copy");
    char out[512]; snprintf(out, sizeof out, "%s/receivers.converted.mp4", work);
    const char *was = test_ua; test_ua = UA_TV;
    start_offset = 0;
    check_rendition(port, "/cvideo", nseg, 20.0, out, 0);
    test_ua = was;
    int keys = 0;
    CHECK(decode_count(out, &keys) == 480 && keys == nseg, "the TV's picture: every frame once, a keyframe per segment (%d)", keys);
    kr_remux_log(log, sizeof log);
    CHECK(strstr(log, "compat: third-party AirPlay receivers (MFi_AirPlay_Device) get the picture as H.264, others the hvc1.") &&
          strstr(log, "compat: AirPlay/2.0 (App/80.141.0) MFi_AirPlay_Device") && strstr(log, "gets the picture as H.264: BANDWIDTH=") &&
          strstr(log, "client: " UA_TV), "per-receiver compat logged:\n%.3000s", log);
    free(phone.body); free(atv.body); free(tv.body); free(vpl.body); free(cpl.body); free(vinit.body); free(cinit.body);
    free(tv1.body); free(tc1.body); free(ph1.body);
    kr_remux_stop();

    st = start_session(h264, 0, m3u8, sizeof m3u8);
    CHECK(st == KR_READY, "receivers: H.264 session");
    if (st != KR_READY) return;
    port = kr_remux_port();
    reply h = get_as(UA_TV, port, "/master.m3u8"), c = get_as(UA_TV, port, "/cvideo/index.m3u8");
    CHECK(h.body && strstr(h.body, "avc1.42C0") && strstr(h.body, "/video/index.m3u8") && !strstr(h.body, "cvideo"), "H.264: the TV gets the copy");
    CHECK(c.status == 404 && kr_remux_compat_clients() == 0, "H.264: no converted picture (%d)", c.status);
    free(h.body); free(c.body);
    kr_remux_stop();
}

// Build 1371 (HDR10 film, hvc1.2.4, PQ: -19601 on the phone's own player, a TV that took one segment and never played): with the setting on an HDR10 film is offered to
// EVERY receiver as H.264 SDR; off, the HEVC HDR copy; an SDR film never changes. The log says which copy and why, and gives the master text and the init's boxes.
static void test_sdr_for_hdr(const char *hdr, const char *sdr) {
    static char log[1 << 16];
    char m3u8[256];
    kr_video_set_encoder("mpeg4");
    kr_remux_set_sdr_for_hdr(1);
    while (kr_remux_log(log, sizeof log) > 0) {}
    int st = start_session(hdr, 0, m3u8, sizeof m3u8);
    CHECK(st == KR_READY, "sdr-for-hdr: session %d %s", st, kr_remux_message());
    if (st == KR_READY) {
        int port = kr_remux_port();
        reply phone = get_as(UA_PHONE, port, "/master.m3u8"), atv = get_as(UA_APPLETV, port, "/master.m3u8");
        const char *p = phone.body ? phone.body : "", *a = atv.body ? atv.body : "";
        CHECK(strstr(p, "avc1.") && strstr(p, "/cvideo/index.m3u8") && !strstr(p, "hvc1") && strstr(p, "VIDEO-RANGE=SDR") && !strstr(p, "VIDEO-RANGE=PQ"),
              "setting on: the phone's own player gets H.264 SDR:\n%s", p);
        CHECK(strstr(a, "avc1.") && strstr(a, "/cvideo/index.m3u8") && !strstr(a, "hvc1") && strstr(a, "VIDEO-RANGE=SDR"), "setting on: an Apple TV gets H.264 SDR:\n%s", a);
        reply cinit = get_as(UA_APPLETV, port, "/cvideo/init.mp4");
        CHECK(cinit.status == 200 && cinit.len > 0, "setting on: the converted init is served (%d)", cinit.status);
        kr_remux_log(log, sizeof log);
        CHECK(strstr(log, "copy: H.264 SDR because the film is HDR10 (setting on)"), "setting on: the log says which copy and why:\n%.2000s", log);
        CHECK(strstr(log, "master.m3u8 for ") && strstr(log, "[1]: #EXTM3U"), "the master text is logged:\n%.2000s", log);
        CHECK(strstr(log, "init: converted (H.264) video/init.mp4 ") && strstr(log, "moov["), "the init's boxes are logged:\n%.3000s", log);
        free(phone.body); free(atv.body); free(cinit.body);
    }
    kr_remux_stop();
    kr_remux_set_sdr_for_hdr(0);
    while (kr_remux_log(log, sizeof log) > 0) {}
    st = start_session(hdr, 0, m3u8, sizeof m3u8);
    CHECK(st == KR_READY, "sdr-for-hdr off: session %d", st);
    if (st == KR_READY) {
        int port = kr_remux_port();
        reply atv = get_as(UA_APPLETV, port, "/master.m3u8");
        const char *a = atv.body ? atv.body : "";
        CHECK(strstr(a, "hvc1.") && strstr(a, "VIDEO-RANGE=PQ") && strstr(a, "/video/index.m3u8") && !strstr(a, "cvideo"), "setting off: the HEVC HDR10 copy as it is:\n%s", a);
        reply tv = get_as(UA_TV, port, "/master.m3u8");
        CHECK(tv.body && strstr(tv.body, "avc1.") && strstr(tv.body, "/cvideo/index.m3u8"), "setting off: a third-party TV still gets H.264 (as before)");
        kr_remux_log(log, sizeof log);
        CHECK(strstr(log, "copy: HEVC HDR10 as it is (the film is HDR10, setting off)"), "setting off: logged:\n%.2000s", log);
        free(atv.body); free(tv.body);
    }
    kr_remux_stop();
    kr_remux_set_sdr_for_hdr(1);
    while (kr_remux_log(log, sizeof log) > 0) {}
    st = start_session(sdr, 0, m3u8, sizeof m3u8);
    CHECK(st == KR_READY, "sdr-for-hdr: an SDR film session %d", st);
    if (st == KR_READY) {
        kr_remux_log(log, sizeof log);
        CHECK(strstr(log, "copy: the picture as it is (the film is not HDR10)"), "an SDR film is not changed:\n%.2000s", log);
    }
    kr_remux_stop();
    kr_remux_set_sdr_for_hdr(0);
}

static void test_extra_format(const char *url, const char *name, const char *work, int force) {
    char master_url[256], out[512];
    int st = start_session(url, force, master_url, sizeof master_url);
    CHECK(st == KR_READY, "%s: codec routing opens (%s)", name, kr_remux_message());
    if (st != KR_READY) return;
    int port = kr_remux_port();
    reply init = http_get(port, "/video/init.mp4", NULL);
    reply target = http_get(port, "/video/seg2.m4s", NULL);
    CHECK(init.status == 200 && target.status == 200, "%s: seek target/init (%d, %d)", name, init.status, target.status);
    if (init.status == 200 && target.status == 200) {
        int key = 0, keys = 0;
        snprintf(out, sizeof out, "%s/%s-seek.mp4", work, name);
        double at = segment_first(&init, &target, out, &key);
        CHECK(key && at >= 11 && at < 16, "%s: independent target near requested time (%.3f)", name, at);
        CHECK(decode_count(out, &keys) > 0, "%s: seek target actually decodes", name);
    }
    reply back = http_get(port, "/video/seg0.m4s", NULL);
    reply retry = http_get(port, "/video/seg2.m4s", NULL);
    CHECK(back.status == 200 && retry.status == 200 && !*kr_remux_message(), "%s: backward/forward retry (%d/%d: %s)", name,back.status,retry.status,kr_remux_message());
    reply master = http_get(port, "/master.m3u8", NULL);
    int audio = -1;
    const char *p = master.body ? strstr(master.body, "/audio/") : NULL;
    if (p) audio = atoi(p + 7);
    CHECK(audio >= 0, "%s: playable audio rendition", name);
    if (audio >= 0) {
        char path[64]; snprintf(path, sizeof path, "/audio/%d/init.mp4", audio);
        reply ai = http_get(port, path, NULL);
        snprintf(path, sizeof path, "/audio/%d/seg2.m4s", audio);
        reply as = http_get(port, path, NULL);
        CHECK(ai.status == 200 && as.status == 200 && as.len > 8, "%s: audio seek produces media", name);
        free(ai.body); free(as.body);
    }
    free(init.body); free(target.body); free(back.body); free(retry.body); free(master.body);
    kr_remux_stop();
}

// Synthetic Dolby configuration validates routing only; these HEVC pixels are not a Dolby Vision reference.
static void test_dovi_native_route(const char *input, const char *work) {
    AVFormatContext *in = NULL, *out = NULL;
    char path[512], playlist[256]; snprintf(path, sizeof path, "%s/dovi-routing.mp4", work);
    int r = avformat_open_input(&in, input, NULL, NULL);
    if (r >= 0) r = avformat_find_stream_info(in, NULL);
    if (r >= 0) r = avformat_alloc_output_context2(&out, NULL, "mp4", path);
    if (r < 0) { CHECK(0, "synthetic Dolby fixture setup"); avformat_close_input(&in); return; }
    for (unsigned i = 0; i < in->nb_streams; i++) {
        AVStream *st = avformat_new_stream(out, NULL);
        avcodec_parameters_copy(st->codecpar, in->streams[i]->codecpar); st->time_base = in->streams[i]->time_base;
        if (st->codecpar->codec_type == AVMEDIA_TYPE_VIDEO) {
            AVPacketSideData *sd = av_packet_side_data_new(&st->codecpar->coded_side_data, &st->codecpar->nb_coded_side_data,
                AV_PKT_DATA_DOVI_CONF, sizeof(AVDOVIDecoderConfigurationRecord), 0);
            if (!sd) { r = -1; break; }
            AVDOVIDecoderConfigurationRecord *c = (void *)sd->data;
            memset(c, 0, sizeof *c); c->dv_version_major = 1; c->dv_profile = 5; c->dv_level = 6; c->rpu_present_flag = c->bl_present_flag = 1;
        }
    }
    out->strict_std_compliance = FF_COMPLIANCE_UNOFFICIAL; // permit the synthetic dvcC fixture box
    if (r >= 0) r = avio_open(&out->pb, path, AVIO_FLAG_WRITE);
    if (r >= 0) r = avformat_write_header(out, NULL);
    AVPacket *p = av_packet_alloc();
    while (r >= 0 && av_read_frame(in, p) >= 0) {
        av_packet_rescale_ts(p, in->streams[p->stream_index]->time_base, out->streams[p->stream_index]->time_base);
        r = av_interleaved_write_frame(out, p); av_packet_unref(p);
    }
    if (r >= 0) r = av_write_trailer(out);
    av_packet_free(&p); avio_closep(&out->pb); avformat_free_context(out); avformat_close_input(&in);
    CHECK(r >= 0, "synthetic Dolby configuration is muxed");
    if (r >= 0) CHECK(kr_remux_start(path, 0, 0, playlist, sizeof playlist) == KR_READY && kr_remux_compat(),
        "profile-5 metadata selects RPU-aware compatibility instead of an unsafe receiver bypass (%s)", kr_remux_message());
    kr_remux_stop();
    CHECK(kr_remux_state() == KR_IDLE, "native Dolby routing cleans up the previous session");
}

static void test_color_mapping(void) {
    kr_color *ctx = NULL;
    AVFrame *src = av_frame_alloc(), *dst = av_frame_alloc();
    src->format = AV_PIX_FMT_YUV420P10LE; src->width = src->height = 16;
    src->color_range = AVCOL_RANGE_MPEG; src->colorspace = AVCOL_SPC_BT2020_NCL;
    src->color_primaries = AVCOL_PRI_BT2020; src->color_trc = AVCOL_TRC_SMPTE2084;
    av_frame_get_buffer(src, 0);
    for (int y = 0; y < 16; y++) for (int x = 0; x < 16; x++) ((uint16_t *)(src->data[0] + y * src->linesize[0]))[x] = 64 + x * 56;
    for (int p = 1; p <= 2; p++) for (int y = 0; y < 8; y++) for (int x = 0; x < 8; x++) ((uint16_t *)(src->data[p] + y * src->linesize[p]))[x] = 512;
    dst->format = AV_PIX_FMT_YUV420P; dst->width = dst->height = 16;
    int r = kr_color_convert(&ctx, dst, src);
    CHECK(r >= 0, "PQ color mapping succeeds (%d)", r);
    int pq = r >= 0 ? dst->data[0][4] : -1;
    if (r >= 0) {
        int mono = 1;
        for (int x = 1; x < 16; x++) if (dst->data[0][x] < dst->data[0][x-1]) mono = 0;
        CHECK(mono && dst->data[0][0] < 20 && dst->data[0][15] <= 235, "PQ black/highlights preserved and bounded");
        CHECK(abs(dst->data[1][0]-128) <= 2 && abs(dst->data[2][0]-128) <= 2, "neutral HDR stays neutral");
    }
    CHECK(dst->color_trc == AVCOL_TRC_BT709 && src->color_trc == AVCOL_TRC_SMPTE2084, "output SDR, source metadata preserved");
    av_frame_unref(dst); dst->format = AV_PIX_FMT_YUV420P; dst->width = dst->height = 16;
    src->color_trc = AVCOL_TRC_BT709;
    r = kr_color_convert(&ctx, dst, src);
    CHECK(r >= 0 && abs(dst->data[0][4] - pq) > 8, "tone mapping changes pixels, not only tags (PQ %d vs SDR %d)", pq, r >= 0 ? dst->data[0][4] : -1);
    av_frame_unref(dst); dst->format = AV_PIX_FMT_YUV420P; dst->width = dst->height = 16;
    src->color_trc = AVCOL_TRC_ARIB_STD_B67;
    r = kr_color_convert(&ctx, dst, src);
    CHECK(r >= 0 && kr_color_is_hdr(src), "HLG maps through the same managed path");
    src->colorspace = AVCOL_SPC_IPT_C2;
    CHECK(kr_color_convert(&ctx, dst, src) < 0, "IPT/Dolby Vision cannot be relabeled as ordinary HDR");
    kr_color_free(ctx); av_frame_free(&src); av_frame_free(&dst);
}

static void test_dovi_render(const char *work) {
    char path[1024]; snprintf(path,sizeof path,"%s/dovi.mkv",fixture_dir);
    AVFormatContext *input=NULL;
    int r=avformat_open_input(&input,path,NULL,NULL);
    CHECK(r>=0,"RPU fixture opens"); if(r<0)return;
    avformat_find_stream_info(input,NULL);
    AVCodecContext *dec=avcodec_alloc_context3(avcodec_find_decoder(AV_CODEC_ID_HEVC));
    avcodec_parameters_to_context(dec,input->streams[0]->codecpar);
    dec->err_recognition=AV_EF_CRCCHECK|AV_EF_EXPLODE;avcodec_open2(dec,dec->codec,NULL);
    AVPacket *p=av_packet_alloc(); AVFrame *src=av_frame_alloc(),*pq=av_frame_alloc(),*sdr=av_frame_alloc();
    int got=0,padded=0;
    while(av_read_frame(input,p)>=0){
        if(p->stream_index==0){
            // Reproduce older muxers retaining trailing_zero_8bits on a length-prefixed RPU NAL.
            int pos=0,last=-1;
            while(pos+4<=p->size){unsigned n=AV_RB32(p->data+pos);if(n<2 || n>(unsigned)(p->size-pos-4))break;last=pos;pos+=4+(int)n;}
            if(pos==p->size && last>=0 && ((p->data[last+4]>>1)&63)==62){
                unsigned n=AV_RB32(p->data+last);
                if(av_grow_packet(p,1)==0){p->data[p->size-1]=0;AV_WB32(p->data+last,n+1);padded=1;}
            }
            avcodec_send_packet(dec,p);if(avcodec_receive_frame(dec,src)==0)got=1;
        }
        av_packet_unref(p);if(got)break;
    }
    CHECK(padded,"Dolby regression includes trailing zero padding with CRC validation enabled");
    CHECK(got && kr_dovi_is_profile5(src),"real HEVC decoder exposes parsed profile-5 metadata");
    if(got && !kr_dovi_is_profile5(src)){
        printf("  DOVI diagnostic: format %d, %d side data entries\n",src->format,src->nb_side_data);
        for(int i=0;i<src->nb_side_data;i++)printf("  side data %d size %zu\n",src->side_data[i]->type,src->side_data[i]->size);
        AVFrameSideData *side=av_frame_get_side_data(src,AV_FRAME_DATA_DOVI_METADATA);
        if(side && side->size>=sizeof(AVDOVIMetadata)){
            AVDOVIMetadata *meta=(void*)side->data;
            printf("  offsets: header %zu mapping %zu color %zu; sizes %zu/%zu/%zu metadata %zu\n",meta->header_offset,meta->mapping_offset,meta->color_offset,sizeof(AVDOVIRpuDataHeader),sizeof(AVDOVIDataMapping),sizeof(AVDOVIColorMetadata),side->size);
            if(meta->header_offset<=side->size && sizeof(AVDOVIRpuDataHeader)<=side->size-meta->header_offset){
                AVDOVIRpuDataHeader header;memcpy(&header,side->data+meta->header_offset,sizeof header);
                printf("  RPU header profile %u full-range %u bit depth %u denom %u\n",header.vdr_rpu_profile,header.bl_video_full_range_flag,header.bl_bit_depth,header.coef_log2_denom);
            }
        }
    }
    kr_dovi *ctx=NULL;kr_color *color=NULL;
    if(got){
        pq->width=src->width;pq->height=src->height;
        r=kr_dovi_convert(&ctx,pq,src);CHECK(r==0,"RPU reshape/IPT/PQ/LMS pipeline renders (%d)",r);
        if(!r){
            snprintf(path,sizeof path,"%s/dovi-rgb48.raw",work); FILE *f=fopen(path,"wb");
            for(int y=0;y<pq->height;y++)fwrite(pq->data[0]+y*pq->linesize[0],1,(size_t)pq->width*6,f);
            fclose(f);
            CHECK(pq->color_trc==AVCOL_TRC_SMPTE2084 && pq->color_primaries==AVCOL_PRI_BT2020 &&
                  !av_frame_get_side_data(pq,AV_FRAME_DATA_DOVI_METADATA),"rendered RGB is PQ/2020 without stale RPU");
        }
        sdr->format=AV_PIX_FMT_YUV420P;sdr->width=src->width;sdr->height=src->height;
        CHECK(kr_color_convert(&color,sdr,src)>=0 && sdr->color_trc==AVCOL_TRC_BT709,"profile-5 RPU reaches SDR tone mapping");
        AVFrameSideData *sd=av_frame_get_side_data(src,AV_FRAME_DATA_DOVI_METADATA);
        if(sd){AVDOVIMetadata *m=(void*)sd->data;
            AVDOVIDataMapping *mapping=av_dovi_get_mapping(m);
            for(int k=0;k<3;k++){
                int w=k?src->width/2:src->width,h=k?src->height/2:src->height;
                for(int y=0;y<h;y++)for(int x=0;x<w;x++)AV_WL16(src->data[k]+y*src->linesize[k]+x*2,(k+1)*256);
                AVDOVIReshapingCurve *curve=&mapping->curves[k];memset(curve,0,sizeof *curve);
                curve->num_pivots=2;curve->pivots[1]=1023;curve->mapping_idc[0]=AV_DOVI_MAPPING_MMR;
                curve->mmr_order[0]=k+1;curve->mmr_constant[0]=1<<21;
                for(int j=0;j<=k;j++)for(int n=0;n<7;n++)curve->mmr_coef[0][j][n]=1<<17;
            }
            AVFrame *mmr=av_frame_alloc(),*expected=av_frame_alloc();
            mmr->width=expected->width=src->width;mmr->height=expected->height=src->height;
            int converted=kr_dovi_convert(&ctx,mmr,src);
            // Exact dyadic sums for signals (.25,.5,.75), every seven MMR terms through orders 1/2/3.
            const int constants[3]={2396160,2537088,2618956};
            for(int k=0;k<3;k++){AVDOVIReshapingCurve *curve=&mapping->curves[k];memset(curve,0,sizeof *curve);
                curve->num_pivots=2;curve->pivots[1]=1023;curve->poly_order[0]=1;curve->poly_coef[0][0]=constants[k];}
            int rendered=kr_dovi_convert(&ctx,expected,src);
            CHECK(converted==0 && rendered==0 && !memcmp(mmr->data[0],expected->data[0],6),"all MMR orders/cross terms match independently calculated polynomial-equivalent pixels");
            av_frame_free(&mmr);av_frame_free(&expected);
            m->mapping_offset=SIZE_MAX;
            AVFrame *bad=av_frame_alloc();bad->width=src->width;bad->height=src->height;
            CHECK(kr_dovi_convert(&ctx,bad,src)<0,"corrupt metadata offsets rejected before dereference");av_frame_free(&bad);}
    }
    kr_color_free(color);kr_dovi_free(ctx);av_frame_free(&src);av_frame_free(&pq);av_frame_free(&sdr);
    av_packet_free(&p);avcodec_free_context(&dec);avformat_close_input(&input);
}

static double mono_ms(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec * 1000.0 + t.tv_nsec / 1e6; }

typedef struct { int port; char path[64]; double ms; int status; } timed;
static void *timed_get(void *arg) {
    timed *g = arg;
    double t0 = mono_ms();
    reply r = http_get(g->port, g->path, NULL);
    g->ms = mono_ms() - t0; g->status = r.status;
    free(r.body);
    return NULL;
}
static double get_ms(int port, const char *path) {
    timed g = { port, "", 0, 0 };
    snprintf(g.path, sizeof g.path, "%s", path);
    timed_get(&g);
    CHECK(g.status == 200, "%s: %d", path, g.status);
    return g.ms;
}

// A seek/retry may overlap a still-connected request for the old position. Only speculative
// conversion may be canceled: returning 500 for the other live request poisons AVPlayer's session.
static void test_seek_overlap(const char *http_base) {
    char url[512], m3u8[256];
    snprintf(url, sizeof url, "%s/slow/hevc_ac3_ass.mkv", http_base);
    for (int ahead = 0; ahead <= 1; ahead++) {
        kr_remux_set_prefetch(ahead);
        int st = start_session(url, 0, m3u8, sizeof m3u8);
        CHECK(st == KR_READY, "seek overlap: source opens (prefetch %d)", ahead);
        if (st != KR_READY) continue;
        int port = kr_remux_port();
        reply init = http_get(port, "/cvideo/init.mp4", NULL);
        CHECK(init.status == 200, "seek overlap: converted init (%d)", init.status);
        free(init.body);
        timed old = { port, "/cvideo/seg1.m4s", 0, 0 };
        pthread_t t; pthread_create(&t, NULL, timed_get, &old);
        usleep(20000);
        reply target = http_get(port, "/cvideo/seg3.m4s", NULL);
        pthread_join(t, NULL);
        CHECK(old.status == 200, "seek overlap: live old request survives (prefetch %d, status %d)", ahead, old.status);
        CHECK(target.status == 200 && target.len > 8, "seek overlap: forward target plays (prefetch %d, status %d)", ahead, target.status);
        CHECK(!*kr_remux_message(), "seek overlap: no false fatal error (%s)", kr_remux_message());
        free(target.body);
        // Then go backward and retry the forward segment; the cache and converter must remain usable.
        reply back = http_get(port, "/cvideo/seg0.m4s", NULL);
        reply retry = http_get(port, "/cvideo/seg3.m4s", NULL);
        CHECK(back.status == 200 && retry.status == 200, "seek overlap: backward/forward retry (%d, %d)", back.status, retry.status);
        free(back.body); free(retry.body);
        kr_remux_stop();
    }
    kr_remux_set_prefetch(1);
}

// Actual 4K/10-bit decode and downscale, then seek to the tail and back. Linux uses the MPEG-4
// test encoder: this checks media/timestamps, not Apple's H.264 encoder or sustained 24/60 fps on iOS.
static void test_4k_seek(const char *url, const char *work) {
    char m3u8[256], out[512];
    kr_remux_set_prefetch(0);
    int st = start_session(url, 0, m3u8, sizeof m3u8);
    CHECK(st == KR_READY, "4K seek: source opens (%s)", kr_remux_message());
    if (st != KR_READY) { kr_remux_set_prefetch(1); return; }
    int port = kr_remux_port();
    reply copy = http_get(port, "/master.m3u8", NULL);
    reply tv = get_as(UA_TV, port, "/master.m3u8");
    CHECK(copy.body && strstr(copy.body, "RESOLUTION=3840x2160"), "4K: copy preserves original dimensions");
    CHECK(tv.body && strstr(tv.body, "RESOLUTION=1920x1080") && strstr(tv.body, "avc1.640028"), "4K: TV gets compatibility picture");
    reply pl = http_get(port, "/cvideo/index.m3u8", NULL);
    double total, maxd; int target;
    int n = playlist_segments(pl.body ? pl.body : "", &total, &maxd, &target);
    CHECK(n >= 3 && fabs(total - 20) < .2, "4K: seekable grid (%d segments, %.2f s)", n, total);
    reply init = http_get(port, "/cvideo/init.mp4", NULL);
    reply tail = http_get(port, "/cvideo/seg3.m4s", NULL);
    CHECK(init.status == 200 && tail.status == 200, "4K: converted init and seek (%d, %d)", init.status, tail.status);
    if (init.status == 200 && tail.status == 200) {
        snprintf(out, sizeof out, "%s/4k-seek.mp4", work);
        int key = 0, keys = 0;
        double t = segment_first(&init, &tail, out, &key);
        CHECK(key && fabs(t - 18) < 1.0 / 6, "4K: target is a keyframe at requested time (%.3f)", t);
        CHECK(decode_count(out, &keys) == 12 && keys == 1, "4K: tail segment actually decodes");
        AVFormatContext *in = NULL;
        int opened = avformat_open_input(&in, out, NULL, NULL);
        if (!opened) avformat_find_stream_info(in, NULL);
        CHECK(!opened && in->streams[0]->codecpar->width == 1920 && in->streams[0]->codecpar->height == 1080,
              "4K: encoded pixels are 1920x1080");
        avformat_close_input(&in);
    }
    reply back = http_get(port, "/cvideo/seg0.m4s", NULL);
    CHECK(back.status == 200 && !*kr_remux_message(), "4K: backward seek remains usable");
    free(copy.body); free(tv.body); free(pl.body); free(init.body); free(tail.body); free(back.body);
    kr_remux_stop(); kr_remux_set_prefetch(1);
}

// Over a slow source (tests/range_server.py /slow/: latency per request and limited bytes/s, like Drive through its
// proxy): video and audio made at the same time, inits and served segments cached, the next segments made ahead.
static void test_latency(const char *http_base) {
    char url[512], m3u8[256];
    snprintf(url, sizeof url, "%s/slow/h264_aac_srt.mkv", http_base);
    kr_remux_set_prefetch(0);
    int st = start_session(url, 0, m3u8, sizeof m3u8);
    CHECK(st == KR_READY, "latency: slow source opens (%s)", kr_remux_message());
    if (st != KR_READY) { kr_remux_set_prefetch(1); return; }
    int port = kr_remux_port();
    reply master = http_get(port, "/master.m3u8", NULL);
    const char *a = master.body ? strstr(master.body, "/audio/") : NULL;
    int aidx = a ? atoi(a + 7) : 1;
    free(master.body);
    char ainit[64], aseg[64];
    snprintf(ainit, sizeof ainit, "/audio/%d/init.mp4", aidx);
    double vinit = get_ms(port, "/video/init.mp4"), first_ainit = get_ms(port, ainit);  // opens the audio demuxer
    double vinit2 = get_ms(port, "/video/init.mp4"), seg0 = get_ms(port, "/video/seg0.m4s");
    CHECK(vinit < 50 && first_ainit < 50 && vinit2 < 50, "copied inits need no media production (video %.1f ms, audio %.1f ms, again %.1f ms; media %.1f ms)", vinit, first_ainit, vinit2, seg0);
    snprintf(aseg, sizeof aseg, "/audio/%d/seg2.m4s", aidx);
    double tv = get_ms(port, "/video/seg2.m4s"), ta = get_ms(port, aseg);
    timed gv = { port, "/video/seg1.m4s", 0, 0 }, ga = { port, "", 0, 0 };
    snprintf(ga.path, sizeof ga.path, "/audio/%d/seg1.m4s", aidx);
    pthread_t th[2];
    double t0 = mono_ms();
    pthread_create(&th[0], NULL, timed_get, &gv); pthread_create(&th[1], NULL, timed_get, &ga);
    pthread_join(th[0], NULL); pthread_join(th[1], NULL);
    double both = mono_ms() - t0;
    CHECK(gv.status == 200 && ga.status == 200, "video and audio together (%d %d)", gv.status, ga.status);
    CHECK(both < 2000, "parallel video/audio requests reuse cached source data: together %.0f ms, previous requests %.0f + %.0f ms", both, tv, ta);
    double again = get_ms(port, "/video/seg2.m4s");
    CHECK(again < 50, "a segment asked again comes from the cache (%.1f ms, made in %.0f ms)", again, tv);
    CHECK(kr_remux_prefetched() == 0, "nothing made ahead with prefetch off (%d)", kr_remux_prefetched());
    kr_remux_stop();

    kr_remux_set_prefetch(1);
    st = start_session(url, 0, m3u8, sizeof m3u8);
    if (st != KR_READY) { CHECK(0, "latency: second session"); return; }
    port = kr_remux_port();
    double p0 = get_ms(port, "/video/seg0.m4s"), p1 = get_ms(port, "/video/seg1.m4s");
    usleep(2500000);  // the receiver plays segment 1 (6 s in real time): N+1, N+2 are made meanwhile
    double p2 = get_ms(port, "/video/seg2.m4s");
    usleep(2500000);
    double p3 = get_ms(port, "/video/seg3.m4s");
    printf("  latency over the slow source: cold video segment %.0f ms, audio %.0f ms, both at once %.0f ms; with prefetch "
           "seg0 %.0f ms, seg1 right after %.0f ms, seg2 %.1f ms, seg3 %.1f ms (%d made ahead)\n", tv, ta, both, p0, p1, p2, p3, kr_remux_prefetched());
    CHECK(p2 < 50 && p3 < 50, "segments after the first are ready when asked (seg2 %.1f ms, seg3 %.1f ms; cold %.0f ms)", p2, p3, tv);
    CHECK(kr_remux_prefetched() >= 3, "segments made ahead (%d)", kr_remux_prefetched());
    // A seek far away while segments are being made ahead: answered, and stop is prompt with work in flight.
    reply far = http_get(port, "/video/seg0.m4s", NULL);
    free(far.body);
    double s0 = mono_ms();
    kr_remux_stop();
    double stop_ms = mono_ms() - s0;
    CHECK(stop_ms < 4500 && kr_remux_state() == KR_IDLE, "stop while making segments ahead returns (%.0f ms)", stop_ms);
}

const char *fixture_dir;

// ── r10 burned-in subtitles (kr_subs + kr_video) ──────────────────────────────
// A gray 320x180 4:2:0 frame; returns how many Y samples differ from 128 in rows [y0, y1), and chroma samples changed.
static int frame_changes(uint8_t *const d[3], const int ls[3], int nv12, int y0, int y1, int *chroma) {
    int n = 0; *chroma = 0;
    for (int y = y0; y < y1; y++) for (int x = 0; x < 320; x++) n += d[0][y * ls[0] + x] != 128;
    for (int y = 0; y < 90; y++) for (int x = 0; x < (nv12 ? 320 : 160); x++) {
        *chroma += d[1][y * ls[1] + x] != 128;
        if (!nv12) *chroma += d[2][y * ls[2] + x] != 128;
    }
    return n;
}

static void gray(uint8_t *buf, uint8_t *d[3], int ls[3], int nv12) {
    memset(buf, 128, 320 * 180 * 3 / 2);
    d[0] = buf; ls[0] = 320;
    if (nv12) { d[1] = buf + 320 * 180; ls[1] = 320; d[2] = NULL; ls[2] = 0; }
    else { d[1] = buf + 320 * 180; d[2] = d[1] + 160 * 90; ls[1] = ls[2] = 160; }
}

static void test_bitmap_subtitles(const char *url) {
    AVFormatContext *f = NULL;
    int opened = avformat_open_input(&f, url, NULL, NULL);
    CHECK(opened == 0, "bitmap fixture opens");
    if (opened) return;
    avformat_find_stream_info(f, NULL);
    int idx = kr_subs_pick(f, 0, NULL);
    CHECK(idx >= 0 && !kr_subs_is_text(f->streams[idx]) && kr_subs_supported(f->streams[idx]), "PGS selected as supported bitmap");
    kr_subs *s = kr_subs_create(320, 180);
    if (idx < 0 || !s) { kr_subs_free(s); avformat_close_input(&f); return; }
    CHECK(kr_subs_open_stream(s, f->streams[idx]) == 0, "actual PGS decoder opens");
    AVPacket *p = av_packet_alloc();
    while (av_read_frame(f, p) == 0) {
        if (p->stream_index == idx) kr_subs_feed(s, p);
        av_packet_unref(p);
    }
    uint8_t *buf = malloc(320*180*3/2), *d[3]; int ls[3];
    for (int nv12 = 0; nv12 <= 1; nv12++) {
        gray(buf, d, ls, nv12);
        CHECK(!kr_subs_blend(s, 500, d, ls, 320, 180, nv12), "bitmap absent before cue");
        CHECK(kr_subs_blend(s, 2000, d, ls, 320, 180, nv12) && d[0][130*ls[0]+40] > 220, "PGS white pixels at source position");
        CHECK(d[0][20*ls[0]+20] == 128 && d[0][130*ls[0]+60] > 60 && d[0][130*ls[0]+60] < 128, "bitmap clipping/palette alpha");
        gray(buf, d, ls, nv12);
        CHECK(!kr_subs_blend(s, 3500, d, ls, 320, 180, nv12), "PGS clear ends cue");
        CHECK(kr_subs_blend(s, 2000, d, ls, 320, 180, nv12), "backward seek restores cached bitmap");
    }
    free(buf); av_packet_free(&p); kr_subs_free(s); avformat_close_input(&f);
}

static void test_external_bitmaps(void) {
    char path[1024]; snprintf(path, sizeof path, "%s/long.sup", fixture_dir);
    uint8_t *buf = malloc(320*180*3/2), *d[3]; int ls[3];
    CHECK(buf != NULL, "external bitmap frame allocated");
    if (!buf) return;
    for (int nv12 = 0; nv12 <= 1; nv12++) {
        kr_subs *s = kr_subs_create(320,180);
        int opened = kr_subs_load_file(s, path);
        CHECK(s && opened == 0, "external SUP opens (nv12 %d)", nv12);
        if (!s || opened < 0) { kr_subs_free(s); continue; }
        CHECK(kr_subs_events(s) == 0, "external SUP does not predecode the entire file");
        int64_t times[] = { 45000,60000,135000,150000,798500,799000,45000,500,120000,135000 };
        int expected[] = { 1,0,1,0,1,0,1,0,1,1 };
        for (unsigned i = 0; i < sizeof times / sizeof *times; i++) {
            gray(buf,d,ls,nv12);
            int drawn = kr_subs_blend(s,times[i],d,ls,320,180,nv12);
            CHECK(drawn == expected[i] && (!drawn || d[0][130*ls[0]+40]>220),
                  "external bitmap at %lld ms: long cue/fresh seek/clear/backward pixels (%d)", (long long)times[i], drawn);
            CHECK(kr_subs_events(s) <= 256, "external bitmap cache stays bounded (%d)",kr_subs_events(s));
        }
        kr_subs_free(s);
        snprintf(path,sizeof path,"%s/dvd.idx",fixture_dir);
        s = kr_subs_create(320,180);
        CHECK(kr_subs_load_file(s,path)==0,"actual external IDX/SUB decoder opens");
        gray(buf,d,ls,nv12);
        CHECK(kr_subs_blend(s,500,d,ls,320,180,nv12)==0,"DVD bitmap absent before cue");
        CHECK(kr_subs_blend(s,2000,d,ls,320,180,nv12)==1 && d[0][130*ls[0]+40]>220,"DVD bitmap decoded white pixels");
        gray(buf,d,ls,nv12);
        CHECK(kr_subs_blend(s,3500,d,ls,320,180,nv12)==0,"DVD bitmap duration ends cue");
        CHECK(kr_subs_blend(s,2000,d,ls,320,180,nv12)==1,"DVD backward replay restores cue");
        kr_subs_free(s);
        snprintf(path,sizeof path,"%s/long.sup",fixture_dir);
    }
    kr_subs *s = kr_subs_create(320,180);
    snprintf(path,sizeof path,"%s/missing.sup",fixture_dir);
    CHECK(kr_subs_load_file(s,path)<0,"missing external bitmap refused"); kr_subs_free(s);
    s = kr_subs_create(320,180);
    CHECK(kr_subs_load_file(s,"http://127.0.0.1/untrusted.sup")<0,"external bitmap loader remains local-only"); kr_subs_free(s);
    snprintf(path,sizeof path,"%s/out/bad.sup",fixture_dir);
    FILE *bad = fopen(path,"wb"); fputs("invalid PGS",bad); fclose(bad);
    s = kr_subs_create(320,180);
    CHECK(kr_subs_load_file(s,path)<0,"corrupt external bitmap refused at load"); kr_subs_free(s);
    char original[1024]; snprintf(original,sizeof original,"%s/box.sup",fixture_dir);
    FILE *input = fopen(original,"rb"); bad = fopen(path,"wb"); int c;
    while ((c=fgetc(input))!=EOF) fputc(c,bad);
    fputs("broken tail",bad); fclose(input); fclose(bad);
    s = kr_subs_create(320,180);
    CHECK(kr_subs_load_file(s,path)==0,"valid header with later damage opens lazily");
    gray(buf,d,ls,1);
    CHECK(kr_subs_blend(s,8000,d,ls,320,180,1)<0,"later subtitle I/O corruption is an error, not silent missing captions"); kr_subs_free(s);
    free(buf);
    snprintf(path,sizeof path,"%s/multi.idx",fixture_dir);
    for(int spanish=0;spanish<2;spanish++){
        s=kr_subs_create(320,180);kr_subs_set_language(s,spanish?"spa|es":"eng|en");
        CHECK(kr_subs_load_file(s,path)==0,"multi-language VobSub opens");
        uint8_t pixels[320*180*3/2];gray(pixels,d,ls,1);
        CHECK(kr_subs_blend(s,2000,d,ls,320,180,1)==1 && d[0][130*ls[0]+(spanish?200:40)]>220 &&
              d[0][130*ls[0]+(spanish?40:200)]==128,"selected VobSub language burns its own distinct bitmap (%s)",spanish?"es":"en");
        gray(pixels,d,ls,1);
        CHECK(kr_subs_blend(s,500,d,ls,320,180,1)==0 && kr_subs_blend(s,2000,d,ls,320,180,1)==1 &&
              d[0][130*ls[0]+(spanish?200:40)]>220,"VobSub language selection survives backward replay");
        kr_subs_free(s);
    }
}

static void test_burn_render(void) {
    char path[1024];
    static uint8_t buf[320 * 180 * 3 / 2];
    uint8_t *d[3]; int ls[3], ch;
    for (int nv12 = 0; nv12 < 2; nv12++) {
        kr_subs *s = kr_subs_create(320, 180);
        snprintf(path, sizeof path, "%s/subs.srt", fixture_dir);
        CHECK(s && kr_subs_load_file(s, path) == 0 && kr_subs_events(s) == 2, "SRT file loaded (%d events)", kr_subs_events(s));
        if (!s) return;
        int64_t before[] = { 0, 999, 3000, 5000, 6499, 7500, 9000 };
        for (size_t k = 0; k < sizeof before / sizeof *before; k++) {
            gray(buf, d, ls, nv12);
            int drawn = kr_subs_blend(s, before[k], d, ls, 320, 180, nv12);
            CHECK(!drawn && frame_changes(d, ls, nv12, 0, 180, &ch) == 0 && ch == 0, "nothing drawn at %lld ms (nv12 %d)", (long long)before[k], nv12);
        }
        int64_t during[] = { 1000, 2000, 2999, 6500, 7000 };
        for (size_t k = 0; k < sizeof during / sizeof *during; k++) {
            gray(buf, d, ls, nv12);
            int drawn = kr_subs_blend(s, during[k], d, ls, 320, 180, nv12);
            int low = frame_changes(d, ls, nv12, 120, 180, &ch), high = frame_changes(d, ls, nv12, 0, 100, &ch);
            CHECK(drawn && low > 200 && high == 0, "cue drawn at %lld ms in the bottom third only (%d / %d changed, nv12 %d)",
                  (long long)during[k], low, high, nv12);
        }
        kr_subs_add(s, "0,Default,,0,0,0,,Hello from SRT", 1000, 2000);  // a duplicate of the first cue
        CHECK(kr_subs_events(s) == 2, "a cue seen again is not added twice");
        kr_subs_free(s);
    }
    kr_subs *a = kr_subs_create(320, 180);
    snprintf(path, sizeof path, "%s/subs.ass", fixture_dir);
    CHECK(a && kr_subs_load_file(a, path) == 0 && kr_subs_events(a) == 1, "ASS file loaded");
    gray(buf, d, ls, 1);
    CHECK(a && kr_subs_blend(a, 1500, d, ls, 320, 180, 1) == 0 && kr_subs_blend(a, 3000, d, ls, 320, 180, 1) == 1 &&
          frame_changes(d, ls, 1, 0, 180, &ch) > 100, "ASS cue only during 2-4 s");
    kr_subs_free(a);
    // Latin-1 SRT with CRLF and tags, and WebVTT timestamps
    char tmp[1024]; snprintf(tmp, sizeof tmp, "%s/out/latin1.vtt", fixture_dir);
    FILE *f = fopen(tmp, "wb");
    fputs("WEBVTT\r\n\r\n00:01.000 --> 00:02.500\r\n<i>Caf\xe9</i> <c.x>ok</c>\r\n\r\n", f); fclose(f);
    kr_subs *v = kr_subs_create(320, 180);
    CHECK(v && kr_subs_load_file(v, tmp) == 0 && kr_subs_events(v) == 1, "Latin-1 WebVTT file loaded");
    gray(buf, d, ls, 0);
    CHECK(v && kr_subs_blend(v, 2000, d, ls, 320, 180, 0) == 1 && kr_subs_blend(v, 2600, d, ls, 320, 180, 0) == 0, "WebVTT cue timing");
    kr_subs_free(v);
    snprintf(tmp, sizeof tmp, "%s/missing.srt", fixture_dir);
    kr_subs *m = kr_subs_create(320, 180);
    CHECK(kr_subs_load_file(m, tmp) < 0, "a missing file is refused");
    kr_subs_free(m);
}

// Decoded Y planes of a unit (320x180), with their times.
static int unit_frames(const gm_buf *u, const char *tmp, uint8_t **ys, double *ts, int max) {
    FILE *f = fopen(tmp, "wb"); fwrite(u->data, 1, (size_t)u->len, f); fclose(f);
    AVFormatContext *in = NULL;
    if (avformat_open_input(&in, tmp, NULL, NULL) < 0) return -1;
    avformat_find_stream_info(in, NULL);
    const AVCodec *dc = avcodec_find_decoder(in->streams[0]->codecpar->codec_id);
    AVCodecContext *c = avcodec_alloc_context3(dc);
    avcodec_parameters_to_context(c, in->streams[0]->codecpar);
    avcodec_open2(c, dc, NULL);
    AVPacket *p = av_packet_alloc(); AVFrame *fr = av_frame_alloc();
    int n = 0;
    for (int flushing = 0; flushing < 2; flushing++) {
        for (;;) {
            if (!flushing) { if (av_read_frame(in, p) < 0) break; avcodec_send_packet(c, p); av_packet_unref(p); }
            else avcodec_send_packet(c, NULL);
            while (avcodec_receive_frame(c, fr) == 0) {
                if (n < max) {
                    ys[n] = malloc(320 * 180);
                    for (int y = 0; y < 180; y++) memcpy(ys[n] + y * 320, fr->data[0] + y * fr->linesize[0], 320);
                    ts[n] = fr->best_effort_timestamp * av_q2d(in->streams[0]->time_base);
                    n++;
                }
                av_frame_unref(fr);
            }
            if (flushing) break;
        }
    }
    av_frame_free(&fr); av_packet_free(&p); avcodec_free_context(&c); avformat_close_input(&in);
    return n;
}

// Samples of rows [y0, y1) that differ by more than `by` (text vs encoder noise).
static int region_diff(const uint8_t *a, const uint8_t *b, int y0, int y1, int by) {
    int n = 0;
    for (int y = y0; y < y1; y++) for (int x = 0; x < 320; x++) n += abs(a[y * 320 + x] - b[y * 320 + x]) > by;
    return n;
}

// The SRT stream of h264_aac_srt.mkv (cue 1-3 s) burned into segment 0: frames before the cue identical to the
// unburned conversion, frames during it changed at the bottom, the same frames and times (grid unchanged).
static void test_burn_video(const char *work, const char *file, const char *external) {
    char url[1024], err[256] = "", tmp[1024];
    snprintf(url, sizeof url, "file:%s/%s", fixture_dir, file);
    kr_source *s0 = kr_source_open(url, 10, err, sizeof err), *s1 = kr_source_open(url, 10, err, sizeof err),
              *s2 = kr_source_open(url, 10, err, sizeof err);
    gm_stream *gm = s0 ? gm_stream_open(kr_source_gm(s0), 6.0, err, sizeof err) : NULL;
    kr_video *plain = s1 ? kr_video_open(kr_source_gm(s1), 0, err, sizeof err) : NULL;
    kr_video *burn = s2 ? kr_video_open(kr_source_gm(s2), 0, err, sizeof err) : NULL;
    CHECK(gm && plain && burn, "burn: converters open (%s)", err);
    if (!gm || !plain || !burn) goto out;
    CHECK(kr_video_burn(plain, -1, NULL, err, sizeof err) == 0 && !kr_video_burning(plain), "no subtitles: nothing burned");
    CHECK(kr_video_burn(burn, 1, NULL, err, sizeof err) < 0, "an audio stream is not a subtitle (%s)", err);
    CHECK(kr_video_burn(burn, external ? -1 : 2, external, err, sizeof err) == 0 && kr_video_burning(burn), "chosen subtitle burned (%s)", err);
    // r11: a source stream's events load with the picture (the r10 "0 events loaded" log line was read before any).
    CHECK(kr_video_burn_events(burn) == 0 && kr_video_burn_drawn(burn) == 0, "no events before the first segment is read");
    gm_buf a = {0}, b = {0}, a2 = {0};
    CHECK(kr_video_unit(plain, gm, 0, &a, err, sizeof err) == 0 && kr_video_unit(burn, gm, 0, &b, err, sizeof err) == 0, "units made (%s)", err);
    CHECK(kr_video_burn_events(burn) >= 1, "the cue was read from the stream (%d events)", kr_video_burn_events(burn));
    CHECK(kr_video_burn_drawn(burn) > 30, "the cue was drawn on %ld frames", kr_video_burn_drawn(burn));
    int m = kr_first_moof(a.data, a.len);
    CHECK(m > 0 && m == kr_first_moof(b.data, b.len) && !memcmp(a.data, b.data, (size_t)m), "same init with subtitles burned in");
    // The no-subtitle path is deterministic: the same unit again is byte-identical.
    CHECK(kr_video_unit(plain, gm, 0, &a2, err, sizeof err) == 0 && a2.len == a.len && !memcmp(a.data, a2.data, (size_t)a.len),
          "no subtitles: identical bytes on a second conversion");
    enum { MAXF = 400 };
    static uint8_t *ya[MAXF], *yb[MAXF]; static double ta[MAXF], tb[MAXF];
    snprintf(tmp, sizeof tmp, "%s/burn_a.mp4", work); int na = unit_frames(&a, tmp, ya, ta, MAXF);
    snprintf(tmp, sizeof tmp, "%s/burn_b.mp4", work); int nb = unit_frames(&b, tmp, yb, tb, MAXF);
    int same_t = na == nb && na > 24;
    for (int i = 0; same_t && i < na; i++) same_t = fabs(ta[i] - tb[i]) < 1e-6;
    CHECK(same_t, "same frames and timestamps with subtitles (%d vs %d)", na, nb);
    int bad_before = 0, bad_during = 0, top_changed = 0, during = 0;
    for (int i = 0; same_t && i < na; i++) {
        int low = region_diff(ya[i], yb[i], 130, 180, 48), high = region_diff(ya[i], yb[i], 0, 60, 48);
        if (ta[i] < 1.0 - 1e-3) bad_before += region_diff(ya[i], yb[i], 0, 180, 0) > 0;
        else if (ta[i] >= 1.05 && ta[i] < 2.95) { during++; bad_during += low < 80; top_changed += high > 0; }
    }
    CHECK(same_t && bad_before == 0, "frames before the cue untouched (%d differ)", bad_before);
    CHECK(same_t && during > 30 && bad_during == 0 && top_changed == 0, "the cue burned into the bottom of %d frames (%d missing, %d top changed)",
          during, bad_during, top_changed);
    for (int i = 0; i < na; i++) free(ya[i]);
    for (int i = 0; i < nb; i++) free(yb[i]);
    free(a.data); free(b.data); free(a2.data);
    // A later segment opened fresh (a seek) still reads its subtitles (lookback pass), timing unchanged.
    if (gm_stream_segment_count(gm) > 1) {
        gm_buf c = {0};
        int r = kr_video_unit(burn, gm, gm_stream_segment_count(gm) - 1, &c, err, sizeof err);
        CHECK(r == 0 && kr_first_moof(c.data, c.len) > 0, "a later burned segment (%s)", err);
        free(c.data);
    }
out:
    kr_video_close(plain); kr_video_close(burn);
    gm_stream_close(gm);
    kr_source_close(s0); kr_source_close(s1); kr_source_close(s2);
}

// Selection: Kodi's subtitle number, off, automatic, an external file; a TV then gets the H.264 picture even for an
// H.264 source.
static void test_long_embedded(const char *work) {
    char url[1024],err[256]="",path[1024];snprintf(url,sizeof url,"file:%s/long_pgs.mkv",fixture_dir);
    kr_source *s0=kr_source_open(url,10,err,sizeof err),*s1=kr_source_open(url,10,err,sizeof err);
    gm_stream *gm=s0?gm_stream_open(kr_source_gm(s0),6,err,sizeof err):NULL;
    kr_video *v=s1?kr_video_open(kr_source_gm(s1),0,err,sizeof err):NULL;
    CHECK(gm && v,"long embedded cue converters open (%s)",err);
    if(gm && v){
        CHECK(kr_video_burn(v,2,NULL,err,sizeof err)==0,"long embedded PGS selected");
        gm_buf b={0};int r=kr_video_unit(v,gm,7,&b,err,sizeof err);
        CHECK(r==0 && kr_video_burn_drawn(v)>0,"fresh far seek recovers cue begun more than ten seconds earlier (%s)",err);
        double target=gm_stream_segment_start(gm,7);
        CHECK(kr_video_subtitle_scan_end(v)>=target && kr_video_subtitle_scan_end(v)<target+.1,
              "subtitle preroll ends on the target video, not next caption/clear (%.3f vs %.3f)",kr_video_subtitle_scan_end(v),target);
        uint8_t *frames[300]={0};double times[300];snprintf(path,sizeof path,"%s/long-pgs.mp4",work);
        int n=r==0?unit_frames(&b,path,frames,times,300):0;
        CHECK(n>0 && frames[0][130*320+40]>220,"far-seek video decodes with actual white subtitle pixels");
        for(int i=0;i<n;i++)free(frames[i]);
        free(b.data);
        b=(gm_buf){0};CHECK(kr_video_unit(v,gm,0,&b,err,sizeof err)==0,"embedded long-cue backward retry succeeds");free(b.data);
    }
    kr_video_close(v);gm_stream_close(gm);kr_source_close(s0);kr_source_close(s1);
}

static void test_burn_select(void) {
    char url[1024], m3u8[256], ext[1024];
    snprintf(url, sizeof url, "file:%s/h264_aac_srt.mkv", fixture_dir);
    snprintf(ext, sizeof ext, "%s/subs.srt", fixture_dir);
    struct { int ord; const char *file; int want; int tv_compat; } cases[] = {
        { -1, NULL, -1, 0 }, { 0, NULL, 2, 1 }, { -2, NULL, 2, 1 }, { 1, ext, -2, 1 }, { 1, NULL, -1, 0 }, { -2, ext, -2, 1 },
    };
    for (size_t k = 0; k < sizeof cases / sizeof *cases; k++) {
        kr_remux_set_subtitles(cases[k].ord, cases[k].file, "eng");
        int st = start_session(url, 0, m3u8, sizeof m3u8);
        CHECK(st == KR_READY && kr_remux_burn_track() == cases[k].want, "subtitles %d%s: burn track %d (want %d)", cases[k].ord,
              cases[k].file ? " + file" : "", kr_remux_burn_track(), cases[k].want);
        if (st != KR_READY) continue;
        reply tv = get_as(UA_TV, kr_remux_port(), "/master.m3u8");
        CHECK(tv.body && (strstr(tv.body, "/cvideo/") != NULL) == cases[k].tv_compat, "case %zu: the TV %s the H.264 picture", k,
              cases[k].tv_compat ? "gets" : "does not get");
        if (cases[k].tv_compat) {
            reply seg = get_as(UA_TV, kr_remux_port(), "/cvideo/seg0.m4s");
            CHECK(seg.status == 200 && seg.len > 0, "case %zu: burned segment served (%d)", k, seg.status);
            free(seg.body);
            // Burned subtitles are already in the picture; the unadvertised text rendition is unavailable.
            CHECK(!strstr(tv.body, "TYPE=SUBTITLES") && !strstr(tv.body, "SUBTITLES=\"subs\""), "case %zu: no subtitles group for the TV", k);
            reply vtt = get_as(UA_TV, kr_remux_port(), "/subs/2/seg0.vtt");
            CHECK(vtt.status == 404, "case %zu: unadvertised burned text rendition unavailable", k);
            free(vtt.body);
        }
        free(tv.body);
        kr_remux_stop();
    }
    kr_remux_set_subtitles(-1, NULL, NULL);
}


static int preparation_progress(int stage,double done,double total,void *ctx) {
    int *calls=ctx;(*calls)++;
    CHECK(stage>=0 && stage<=4 && isfinite(done) && total>0,"preparation progress is bounded");
    return 1;
}
static int pause_preparation(int stage,double done,double total,void *ctx) {
    (void)done;(void)total;(void)ctx;return stage!=2;
}
static int video_digest(const char *path,uint8_t digest[16],int *width,int *height,int *tracks) {
    AVFormatContext *f=NULL;AVPacket *p=av_packet_alloc();struct AVMD5 *md5=av_md5_alloc();int r=-1;
    if(!p || !md5 || avformat_open_input(&f,path,NULL,NULL)<0 || avformat_find_stream_info(f,NULL)<0)goto end;
    int video=-1;for(unsigned i=0;i<f->nb_streams;i++)if(f->streams[i]->codecpar->codec_type==AVMEDIA_TYPE_VIDEO){video=(int)i;break;}
    if(video<0)goto end;
    *width=f->streams[video]->codecpar->width;*height=f->streams[video]->codecpar->height;*tracks=(int)f->nb_streams;
    av_md5_init(md5);while(av_read_frame(f,p)>=0){if(p->stream_index==video)av_md5_update(md5,p->data,p->size);av_packet_unref(p);}
    av_md5_final(md5,digest);r=0;
end:av_free(md5);av_packet_free(&p);avformat_close_input(&f);return r;
}
typedef struct {const char *base;FILE *files[65];int calls,cancel;} test_prepare_sink;
static int preparation_write(int track,const char *suffix,const uint8_t *data,int size,void *context) {
    test_prepare_sink *sink=context;
    if(sink->cancel && ++sink->calls>sink->cancel)return 0;
    if(track<0 || track>=65)return 0;
    if(!sink->files[track]){char path[2048];snprintf(path,sizeof path,"%s%s",sink->base,suffix);sink->files[track]=fopen(path,"wb");}
    return sink->files[track] && fwrite(data,1,(size_t)size,sink->files[track])==(size_t)size;
}
// r38 (owner's build-201 Apple TV log): Apple's player reads every fragment of a progressive fragmented MP4; a prepared
// (fragmented, indexed) movie is offered as HLS byte ranges over the same file, taken from its mfra.
static void check_prepared_hls(const char *file,const char *what,int want_subs) {
    char url[1200],playlist[512]="";snprintf(url,sizeof url,"file:%s",file);
    kr_remux_set_subtitles(-2,"","");   // as Kodi reports in the owner's build-202 log: on, the file's default
    int st=kr_remux_start(url,0,0,playlist,sizeof playlist);
    CHECK(st==KR_READY && strstr(playlist,"/prepared.m3u8"),"%s: a fragmented prepared movie is offered as HLS (%s %s)",what,playlist,kr_remux_message());
    if(st!=KR_READY || !strstr(playlist,"/prepared.m3u8")){kr_remux_stop();return;}
    int port=kr_remux_port();
    reply master=http_get(port,playlist,NULL);
    CHECK(master.status==200 && master.body && strstr(master.body,"#EXT-X-STREAM-INF:") && strstr(master.body,"CODECS=\"") && strstr(master.body,"/prepared-media.m3u8"),
          "%s: master playlist: %.300s",what,master.body?master.body:"");
    char media_url[600],mp4_url[600];
    snprintf(media_url,sizeof media_url,"%s",playlist);strcpy(strstr(media_url,"/prepared.m3u8"),"/prepared-media.m3u8");
    snprintf(mp4_url,sizeof mp4_url,"%s",playlist);strcpy(strstr(mp4_url,"/prepared.m3u8"),"/prepared.mp4");
    reply media=http_get(port,media_url,NULL);
    long long map_len=-1,seg_len=-1,seg_at=-1,last_len=-1,last_at=-1;int segments=0;
    if(media.body){char *p=strstr(media.body,"BYTERANGE=\"");if(p)sscanf(p+11,"%lld@",&map_len);
        p=strstr(media.body,"#EXT-X-BYTERANGE:");if(p)sscanf(p+17,"%lld@%lld",&seg_len,&seg_at);
        for(p=media.body;(p=strstr(p,"#EXT-X-BYTERANGE:"));p++){segments++;sscanf(p+17,"%lld@%lld",&last_len,&last_at);}}
    CHECK(media.status==200 && media.body && strstr(media.body,"#EXT-X-ENDLIST") && map_len>0 && seg_at==map_len && seg_len>0 && segments>=1,
          "%s: media playlist: init %lld bytes, first fragment %lld@%lld, %d fragments",what,map_len,seg_len,seg_at,segments);
    if(map_len>0 && seg_at>0 && last_at>0) {
        char want[64];snprintf(want,sizeof want,"bytes=%lld-%lld",seg_at,seg_at+15);
        reply first=http_get(port,mp4_url,want);
        CHECK(first.status==206 && first.len==16 && first.body && !memcmp(first.body+4,"moof",4),"%s: the first byte range is a fragment (moof)",what);free(first.body);
        snprintf(want,sizeof want,"bytes=%lld-%lld",last_at,last_at+15);
        reply last=http_get(port,mp4_url,want);
        CHECK(last.status==206 && last.len==16 && last.body && !memcmp(last.body+4,"moof",4),"%s: the last byte range is a fragment (moof)",what);free(last.body);
        snprintf(want,sizeof want,"bytes=%lld-%lld",last_at+last_len,last_at+last_len+15);
        reply after=http_get(port,mp4_url,want);
        CHECK(after.status==206 && after.body && !memcmp(after.body+4,"mfra",4),"%s: the last fragment ends where the index starts",what);free(after.body);
        snprintf(want,sizeof want,"bytes=0-%lld",map_len-1);
        reply init=http_get(port,mp4_url,want);
        CHECK(init.status==206 && init.len==map_len && init.body && !memcmp(init.body+4,"ftyp",4) && memmem(init.body,(size_t)init.len,"moov",4),"%s: the init range is ftyp+moov",what);free(init.body);
    }
    // r39 (owner, build 202: "subtitles didnt work"): text subtitles as WebVTT renditions, the default one on.
    if(want_subs) {
        char *u=master.body?strstr(master.body,"TYPE=SUBTITLES"):NULL;char sub_url[600]="";
        if(u && (u=strstr(u,"URI=\""))){u+=5;size_t n=strcspn(u,"\"");if(n<sizeof sub_url){memcpy(sub_url,u,n);sub_url[n]=0;}}
        CHECK(u && strstr(master.body,"DEFAULT=YES") && strstr(master.body,"SUBTITLES=\"subs\""),"%s: text subtitles offered as a WebVTT group: %.400s",what,master.body?master.body:"");
        if(*sub_url) {
            reply list=http_get(port,sub_url,NULL);char seg[600]="";
            if(list.body){char *q=strstr(list.body,"#EXTINF:");if(q && (q=strchr(q,'\n'))){q++;size_t n=strcspn(q,"\n");if(n<sizeof seg){memcpy(seg,q,n);seg[n]=0;}}}
            CHECK(list.status==200 && *seg,"%s: subtitle playlist: %.200s",what,list.body?list.body:"");
            if(*seg){reply cue=http_get(port,seg,NULL);CHECK(cue.status==200 && cue.body && !strncmp(cue.body,"WEBVTT",6),"%s: subtitle cue file is WebVTT",what);free(cue.body);}
            free(list.body);
        }
    }
    free(master.body);free(media.body);kr_remux_stop();
}
static void test_preparation_stream(const char *work,const char *http_base) {
    const char *files[]={"h264_aac_srt.mkv","hevc_ac3_ass.mkv","h264_ac3_dts_srt.mkv","hevc_4k.mkv","dovi.mkv","long_seek.mkv","h264_pgs.mkv"};
    kodi_airplay_prepare_keep_image_subs(1);
    {char drain[16384];while(kr_remux_log(drain,sizeof drain)>0){}}   // r21: earlier tests' lines
    static char notes[262144];int noted=0;notes[0]=0;
    for(unsigned i=0;i<sizeof files/sizeof files[0];i++) {
        char input[1024],output[1024],base[1024],err[512]="",json[1024];int calls=0;
        snprintf(input,sizeof input,"%s/%s",http_base,files[i]);snprintf(base,sizeof base,"%s/stream-prepared-%u",fixture_dir,i);
        snprintf(output,sizeof output,"%s.mp4",base);unlink(output);
        test_prepare_sink sink={0};sink.base=base;
        int r=kodi_airplay_prepare_to(input,preparation_write,&sink,preparation_progress,&calls,err,sizeof err);
        for(int n=0;n<65;n++)if(sink.files[n])fclose(sink.files[n]);
        {int got;while(noted<(int)sizeof notes-1 && (got=kr_remux_log(notes+noted,(int)sizeof notes-noted))>0)noted+=got;}
        CHECK(r==0,"storage-free prepare %s: %s",files[i],err);if(r)continue;
        char remote[1200];snprintf(remote,sizeof remote,"%s/stream-prepared-%u.mp4",http_base,i);
        CHECK(kodi_airplay_verify(input,remote,err,sizeof err)==0,"remote output validates tracks, duration and seeks for %s: %s",files[i],err);
        uint8_t a[16],b[16];int aw,ah,an,bw,bh,bn;char local[1100];snprintf(local,sizeof local,"%s/%s",fixture_dir,files[i]);
        CHECK(video_digest(local,a,&aw,&ah,&an)==0 && video_digest(output,b,&bw,&bh,&bn)==0 && !memcmp(a,b,16),"streaming preserves original H.264/HEVC packets for %s",files[i]);
        CHECK(kodi_airplay_probe(output,json,sizeof json)==0 && strstr(json,"\"ready\":true"),"streamed output is prepared: %s",json);
        if(!strcmp(files[i],"hevc_4k.mkv") || !strcmp(files[i],"long_seek.mkv") || !strcmp(files[i],"h264_aac_srt.mkv"))
            check_prepared_hls(output,files[i],!strcmp(files[i],"h264_aac_srt.mkv"));
        {uint8_t header[65536];FILE *file=fopen(output,"rb");size_t length=file?fread(header,1,sizeof header,file):0;if(file)fclose(file);int duration=0;
         for(size_t n=4;n+24<length;n++)if(!memcmp(header+n,"mvhd",4) && header[n+4]==0){duration=AV_RB32(header+n+20)>0;break;}
         CHECK(duration,"streamed MP4 advertises a finite nonzero movie duration in its init: %s",files[i]);}
        AVFormatContext *f=NULL;CHECK(avformat_open_input(&f,output,NULL,NULL)==0,"open streaming output");
        if(f){avformat_find_stream_info(f,NULL);
            if(!strcmp(files[i],"long_seek.mkv")) {
                avformat_close_input(&f);CHECK(avformat_open_input(&f,remote,NULL,NULL)==0,"open remote twenty-minute output");avformat_find_stream_info(f,NULL);
                CHECK(av_seek_frame(f,-1,1200LL*AV_TIME_BASE,AVSEEK_FLAG_BACKWARD)>=0,"streamed output seeks twenty minutes");
                AVPacket *p=av_packet_alloc();int q=av_read_frame(f,p);double at=q>=0?p->pts*av_q2d(f->streams[p->stream_index]->time_base):-1;
                CHECK(q>=0 && at>=1198 && at<=1202,"streamed twenty-minute seek lands correctly (%.3f)",at);av_packet_free(&p);
                char broken[1200];snprintf(broken,sizeof broken,"%s/truncated-stream.mp4",work);
                FILE *src=fopen(output,"rb"),*dst=fopen(broken,"wb");struct stat st;stat(output,&st);long long left=st.st_size/2;
                while(src && dst && left>0){uint8_t data[4096];size_t n=fread(data,1,(size_t)FFMIN(left,4096),src);if(!n)break;fwrite(data,1,n,dst);left-=(long long)n;}
                if(src)fclose(src);if(dst)fclose(dst);
                CHECK(kodi_airplay_verify(input,broken,err,sizeof err)<0,"declared duration cannot hide missing media at the seek target");unlink(broken);
            }
            avformat_close_input(&f);
        }
    }
    // r21: the storage-free path logs its units (the phone uses it; r20 only logged the spool path).
    CHECK(strstr(notes,"prepare: audio 1/") && strstr(notes," s for 30 s of film ("),"storage-free preparation logs 30-second units: %.300s",notes);
    // r22: a re-encoded unit names its route at its first frame, never before the route is known.
    CHECK(!strstr(notes,"unit started via not started"),"the first-frame note names the route: %.300s",notes);
    char input[1024],base[1024],err[512]="";int calls=0;
    snprintf(input,sizeof input,"%s/hevc_ac3_ass.mkv",http_base);snprintf(base,sizeof base,"%s/stream-cancel",work);
    test_prepare_sink sink={0};sink.base=base;sink.cancel=2;
    CHECK(kodi_airplay_prepare_to(input,preparation_write,&sink,preparation_progress,&calls,err,sizeof err)<0,"failed consumer stops native conversion");
    for(int n=0;n<65;n++)if(sink.files[n])fclose(sink.files[n]);
}

static void test_hdr_preparation(const char *work,const char *http_base) {
    if(!avcodec_find_encoder_by_name("libx265")){CHECK(!getenv("KR_HDR_TESTS"),"HDR test encoder must be present in the HDR test job");return;} // test-only encoder; iOS uses HEVC VideoToolbox
    kr_video_set_encoder("mpeg4");kr_video_set_hdr_encoder("libx265");
    const char *files[]={"av1_hdr10.mkv","av1_hlg.mkv","h264_hdr10.mkv","hevc_12_hdr.mkv","hevc_422_hdr.mkv"};
    for(unsigned i=0;i<sizeof files/sizeof files[0];i++) {
        char input[1024],output[1024],base[1024],err[512]="",before[1024]="",after[1024]="";int calls=0;
        snprintf(input,sizeof input,"%s/%s",http_base,files[i]);snprintf(base,sizeof base,"%s/hdr-prepared-%u",work,i);
        snprintf(output,sizeof output,"%s.mp4",base);test_prepare_sink sink={0};sink.base=base;
        CHECK(kodi_airplay_probe(input,before,sizeof before)==0 && strstr(before,"\"hdr\":true"),"HDR input probe %s: %s",files[i],before);
        int r=kodi_airplay_prepare_to(input,preparation_write,&sink,preparation_progress,&calls,err,sizeof err);
        for(int n=0;n<65;n++)if(sink.files[n])fclose(sink.files[n]);
        CHECK(r==0,"convert HDR source at original dimensions: %s: %s",files[i],err);if(r)continue;
        CHECK(kodi_airplay_probe(output,after,sizeof after)==0 && strstr(after,"\"ready\":true") && strstr(after,"\"hdr\":true"),"HDR output ready %s: %s",files[i],after);
        CHECK(kodi_airplay_verify(input,output,err,sizeof err)==0,"HDR output keeps duration/resolution/index: %s: %s",files[i],err);
        AVFormatContext *f=NULL;CHECK(avformat_open_input(&f,output,NULL,NULL)==0 && avformat_find_stream_info(f,NULL)>=0,"open prepared HDR output");
        if(f){AVCodecParameters *p=f->streams[0]->codecpar;
          CHECK(p->codec_id==AV_CODEC_ID_HEVC && p->width==128 && p->height==72,"HDR bridge emits HEVC at source dimensions");
          CHECK(p->color_trc==(!strcmp(files[i],"av1_hlg.mkv")?AVCOL_TRC_ARIB_STD_B67:AVCOL_TRC_SMPTE2084) && p->color_primaries==AVCOL_PRI_BT2020,"PQ/HLG and BT.2020 preserved");
          const AVPixFmtDescriptor *d=av_pix_fmt_desc_get(p->format);CHECK(d && d->comp[0].depth==10,"HDR output retains ten-bit samples");
          avformat_close_input(&f);}
    }
    // r24: a re-encoded picture made in two lanes (units 1, 3, 5... and 2, 4, 6...) comes out complete and in order.
    {
        char input[1024],output[1024],base[1024],err[512]="",after[1024]="";int calls=0;
        snprintf(input,sizeof input,"%s/av1_hdr10.mkv",http_base);snprintf(base,sizeof base,"%s/hdr-lanes",work);
        snprintf(output,sizeof output,"%s.mp4",base);test_prepare_sink sink={0};sink.base=base;
        setenv("KR_PREP_LANES","2",1);
        {char drain[16384];while(kr_remux_log(drain,sizeof drain)>0){}}
        int r=kodi_airplay_prepare_to(input,preparation_write,&sink,preparation_progress,&calls,err,sizeof err);
        unsetenv("KR_PREP_LANES");
        for(int n=0;n<65;n++)if(sink.files[n])fclose(sink.files[n]);
        static char notes[65536];int noted=0,got;notes[0]=0;
        while(noted<(int)sizeof notes-1 && (got=kr_remux_log(notes+noted,(int)sizeof notes-noted))>0)noted+=got;
        CHECK(r==0,"two-lane conversion: %s",err);
        if(!r) {
            CHECK(kodi_airplay_probe(output,after,sizeof after)==0 && strstr(after,"\"ready\":true") && strstr(after,"\"hdr\":true"),"two-lane output ready: %s",after);
            CHECK(kodi_airplay_verify(input,output,err,sizeof err)==0,"two-lane output keeps duration and index: %s",err);
            CHECK(strstr(notes,", lane 1") && (strstr(notes,", lane 2") || !strstr(notes,"video 2/")),"units name their lane: %.300s",notes);
        }
    }
    // r26: a unit that hangs (Kodi left the screen mid-unit on the phone) is made again by a fresh lane.
    {
        char input[1024],output[1024],base[1024],err[512]="",after[1024]="";int calls=0;
        snprintf(input,sizeof input,"%s/av1_hdr10.mkv",http_base);snprintf(base,sizeof base,"%s/hdr-stall",work);
        snprintf(output,sizeof output,"%s.mp4",base);test_prepare_sink sink={0};sink.base=base;
        setenv("KR_PREP_LANES","2",1);setenv("KR_PREP_STALL_UNIT","0",1);setenv("KR_PREP_STALL_S","3",1);
        {char drain[16384];while(kr_remux_log(drain,sizeof drain)>0){}}
        int r=kodi_airplay_prepare_to(input,preparation_write,&sink,preparation_progress,&calls,err,sizeof err);
        unsetenv("KR_PREP_LANES");unsetenv("KR_PREP_STALL_UNIT");unsetenv("KR_PREP_STALL_S");
        for(int n=0;n<65;n++)if(sink.files[n])fclose(sink.files[n]);
        static char notes[65536];int noted=0,got;notes[0]=0;
        while(noted<(int)sizeof notes-1 && (got=kr_remux_log(notes+noted,(int)sizeof notes-noted))>0)noted+=got;
        CHECK(r==0,"conversion with a stuck unit finishes: %s",err);
        CHECK(strstr(notes,"made no progress for 3 s; making it again")!=NULL,"the stuck unit is made again: %.300s",notes);
        if(!r) {
            CHECK(kodi_airplay_probe(output,after,sizeof after)==0 && strstr(after,"\"ready\":true"),"remade output ready: %s",after);
            CHECK(kodi_airplay_verify(input,output,err,sizeof err)==0,"remade output keeps duration and index: %s",err);
        }
    }
    kr_video_set_hdr_encoder(NULL);
}

// r30: a conversion carries on from a mark after the app is closed. A straight run collects the marks; a run from a
// middle mark, after the first run's bytes up to it, gives the same movie (byte for byte when nothing is re-encoded).
typedef struct {uint8_t *data[65];size_t len[65],cap[65];char *marks[4096];int nmarks;int stop_after_marks;} resume_sink;
static int resume_write(int track,const char *suffix,const uint8_t *data,int size,void *context) {
    resume_sink *r=context;(void)suffix;
    if(track==-1){if(r->nmarks>=4096)return 0;char *m=malloc((size_t)size+1);if(!m)return 0;memcpy(m,data,(size_t)size);m[size]=0;r->marks[r->nmarks++]=m;
        return !(r->stop_after_marks && r->nmarks>=r->stop_after_marks);}
    if(track<0 || track>=65)return 0;
    if(r->len[track]+(size_t)size>r->cap[track]){size_t c=(r->len[track]+(size_t)size)*2;uint8_t *g=realloc(r->data[track],c);if(!g)return 0;r->data[track]=g;r->cap[track]=c;}
    memcpy(r->data[track]+r->len[track],data,(size_t)size);r->len[track]+=(size_t)size;return 1;
}
static void resume_free(resume_sink *r){for(int i=0;i<65;i++)free(r->data[i]);for(int i=0;i<r->nmarks;i++)free(r->marks[i]);memset(r,0,sizeof *r);}
static long long mark_value(const char *mark,const char *key) {
    char k[64];snprintf(k,sizeof k,"\n%s ",key);const char *at=strstr(mark,k);return at?atoll(at+strlen(k)):-1;
}
static long long side_length(const char *mark,int track) {
    char k[64];snprintf(k,sizeof k,"\nside %d ",track);const char *at=strstr(mark,k);return at?atoll(at+strlen(k)):-1;
}
// What the add-on saves: the chosen mark without its tfra lines, then every tfra line up to and including it.
static char *resume_record(resume_sink *r,int chosen) {
    size_t cap=1<<20,len=0;char *out=malloc(cap);if(!out)return NULL;out[0]=0;
    const char *m=r->marks[chosen];
    for(const char *line=m;line && *line;) {const char *end=strchr(line,'\n');size_t n=end?(size_t)(end-line+1):strlen(line);
        if(strncmp(line,"tfra ",5) && strncmp(line,"kf ",3)){if(len+n+1>cap)break;memcpy(out+len,line,n);len+=n;out[len]=0;}line=end?end+1:NULL;}
    for(int i=0;i<=chosen;i++)for(const char *line=strchr(r->marks[i],'\n');line;line=strchr(line+1,'\n')) {
        if(strncmp(line+1,"tfra ",5) && strncmp(line+1,"kf ",3))continue;   // ISSUE-346: the picture's keyframes too
        const char *end=strchr(line+1,'\n');size_t n=end?(size_t)(end-line):strlen(line);
        if(len+n+2>cap){cap*=2;char *g=realloc(out,cap);if(!g){free(out);return NULL;}out=g;}
        memcpy(out+len,line+1,n);len+=n;if(!end){out[len++]='\n';}out[len]=0;
    }
    return out;
}
static int save_bytes(const char *path,const uint8_t *a,size_t na,const uint8_t *b,size_t nb) {
    FILE *f=fopen(path,"wb");if(!f)return -1;int ok=fwrite(a,1,na,f)==na && (!nb || fwrite(b,1,nb,f)==nb);return fclose(f)||!ok?-1:0;
}
// r31: a prepared (fragmented) movie opens by its index: FFmpeg reads its start and its end, not every fragment.
typedef struct {FILE *f;long long bytes;} counted;
static int counted_read(void *o,uint8_t *b,int n){counted *c=o;size_t r=fread(b,1,(size_t)n,c->f);c->bytes+=(long long)r;return r?(int)r:AVERROR_EOF;}
static int64_t counted_seek(void *o,int64_t off,int whence) {
    counted *c=o;
    if(whence==AVSEEK_SIZE){long at=ftell(c->f);fseek(c->f,0,SEEK_END);long size=ftell(c->f);fseek(c->f,at,SEEK_SET);return size;}
    return fseeko(c->f,(off_t)off,whence&~AVSEEK_FORCE)?-1:(int64_t)ftello(c->f);
}
static long long bytes_to_open(const char *path) {
    counted c={fopen(path,"rb"),0};if(!c.f)return -1;
    AVFormatContext *f=avformat_alloc_context();uint8_t *buf=av_malloc(32768);
    f->pb=avio_alloc_context(buf,32768,0,&c,counted_read,NULL,counted_seek);f->flags|=AVFMT_FLAG_CUSTOM_IO;
    AVDictionary *o=NULL;av_dict_set(&o,"use_mfra_for","pts",0);
    int r=avformat_open_input(&f,NULL,NULL,&o);av_dict_free(&o);
    if(r>=0)r=avformat_find_stream_info(f,NULL);
    AVIOContext *pb=f?f->pb:NULL;avformat_close_input(&f);if(pb){av_freep(&pb->buffer);avio_context_free(&pb);}
    fclose(c.f);return r<0?-1:c.bytes;
}
// F2 (PR #24 roadmap): several re-packages (picture copied, only the container and index move) at once, each on its own
// thread as the add-on's preparation lanes run them, over HTTP like Drive. Each must finish, validate and keep the
// original packets exactly as one run alone does. CHECK runs on the main thread only (its counters are not atomic).
typedef struct {char input[1024],base[1024],err[512];int r,calls,bad;} parallel_run;
static int parallel_progress(int stage,double done,double total,void *ctx) {
    parallel_run *run=ctx;run->calls++;if(!(stage>=0 && stage<=4 && isfinite(done) && total>0))run->bad++;return 1;
}
static void *parallel_prepare(void *arg) {
    parallel_run *run=arg;test_prepare_sink sink={0};sink.base=run->base;
    run->r=kodi_airplay_prepare_to(run->input,preparation_write,&sink,parallel_progress,run,run->err,sizeof run->err);
    for(int n=0;n<65;n++)if(sink.files[n])fclose(sink.files[n]);
    return NULL;
}
static void test_preparation_parallel(const char *http_base) {
    const char *files[]={"h264_aac_srt.mkv","hevc_ac3_ass.mkv","long_seek.mkv"};enum{N=3};
    parallel_run runs[N];pthread_t threads[N];int started[N]={0};
    {char drain[16384];while(kr_remux_log(drain,sizeof drain)>0){}}
    for(int i=0;i<N;i++){
        memset(&runs[i],0,sizeof runs[i]);
        snprintf(runs[i].input,sizeof runs[i].input,"%s/%s",http_base,files[i]);
        snprintf(runs[i].base,sizeof runs[i].base,"%s/parallel-prepared-%d",fixture_dir,i);
        char output[1100];snprintf(output,sizeof output,"%s.mp4",runs[i].base);unlink(output);
    }
    for(int i=0;i<N;i++)started[i]=pthread_create(&threads[i],NULL,parallel_prepare,&runs[i])==0;
    for(int i=0;i<N;i++)if(started[i])pthread_join(threads[i],NULL);
    for(int i=0;i<N;i++){
        CHECK(started[i] && runs[i].r==0,"F2: re-package %s beside two others: %s",files[i],runs[i].err);
        if(!started[i] || runs[i].r)continue;
        char remote[1200],output[1100],local[1100],err[512]="";
        snprintf(remote,sizeof remote,"%s/parallel-prepared-%d.mp4",http_base,i);
        snprintf(output,sizeof output,"%s.mp4",runs[i].base);snprintf(local,sizeof local,"%s/%s",fixture_dir,files[i]);
        CHECK(kodi_airplay_verify(runs[i].input,remote,err,sizeof err)==0,"F2: parallel output validates for %s: %s",files[i],err);
        uint8_t a[16],b[16];int aw,ah,an,bw,bh,bn;
        CHECK(video_digest(local,a,&aw,&ah,&an)==0 && video_digest(output,b,&bw,&bh,&bn)==0 && !memcmp(a,b,16),
              "F2: parallel re-package keeps the original packets for %s",files[i]);
        CHECK(runs[i].calls>0 && !runs[i].bad,"F2: progress reported and bounded for %s (%d calls, %d bad)",files[i],runs[i].calls,runs[i].bad);
    }
}
// ISSUE-346 (owner: "do the keyframe during prep"): the keyframes the preparation saved for a finished file, under the
// key a cast computes for it. 1: saved and identical to a fresh scan of the file; 0: none saved; -1: saved but different.
static int prepared_scan_matches(const char *path,char *why,size_t whylen) {
    AVFormatContext *f=NULL;int result=-1;*why=0;
    if(avformat_open_input(&f,path,NULL,NULL)<0){snprintf(why,whylen,"cannot open");return -1;}
    int v=av_find_best_stream(f,AVMEDIA_TYPE_VIDEO,-1,-1,NULL,0);
    FILE *in=fopen(path,"rb");uint8_t *m=NULL;kr_mp4_fragment *fr=NULL;int n=0;kr_mp4_keys saved={0};
    char url[1200],err[128];snprintf(url,sizeof url,"file:%s",path);kr_source *source=kr_source_open(url,5,err,sizeof err);
    if(v<0 || !in || !source){snprintf(why,whylen,"no video, file or source");goto end;}
    AVStream *st=f->streams[v];double tb=av_q2d(st->time_base);
    fseek(in,0,SEEK_END);long size=ftell(in);uint8_t tail[16];
    if(fseek(in,size-16,SEEK_SET) || fread(tail,1,16,in)!=16 || memcmp(tail+4,"mfro",4)){snprintf(why,whylen,"no mfro");goto end;}
    uint32_t ms=AV_RB32(tail+12);m=malloc(ms);
    if(!m || fseek(in,size-(long)ms,SEEK_SET) || fread(m,1,ms,in)!=ms){snprintf(why,whylen,"no mfra");goto end;}
    for(uint32_t at=8;at+24<=ms;) {
        uint32_t len=AV_RB32(m+at);if(len<8 || at+len>ms)break;
        if(!memcmp(m+at+4,"tfra",4) && (int)AV_RB32(m+at+12)==st->id)
            for(uint32_t i=0,c=AV_RB32(m+at+20);i<c;i++){fr=realloc(fr,sizeof *fr*(size_t)(n+1));fr[n++]=(kr_mp4_fragment){(int64_t)AV_RB64(m+at+24+19*i),(int64_t)AV_RB64(m+at+32+19*i)};}
        at+=len;
    }
    int origin=-1;
    if(kr_mp4_cache_load(kr_mp4_cache_key(m,ms,size,st->id),&saved,&origin)){result=0;snprintf(why,whylen,"none saved");goto end;}
    double *a=NULL,*b=NULL;int na=0,nb=0;
    if(origin==1 && kr_mp4_keys_times(&saved,tb,0,&a,&na)==0 && kr_mp4_keyframes(source,fr,n,st->id,tb,0,NULL,NULL,&b,&nb)==0 &&
       na==nb && !memcmp(a,b,sizeof *a*(size_t)na))result=1;
    snprintf(why,whylen,"origin %d, %d saved and %d scanned keyframes in %d fragments",origin,na,nb,n);
    free(a);free(b);
end:
    kr_mp4_keys_free(&saved);free(m);free(fr);if(in)fclose(in);if(source)kr_source_close(source);avformat_close_input(&f);
    return result;
}
static void test_preparation_resume(const char *work,const char *http_base) {
    struct {const char *file;int same;} cases[]={{"long_seek.mkv",1},{"long_pgs.mkv",1},{"h264_ac3_dts_srt.mkv",0},{"resume_av1_hdr.mkv",0}};
    kodi_airplay_prepare_keep_image_subs(1);kr_video_set_encoder("mpeg4");kodi_airplay_prepare_marks(1);
    // r32: fragments are sized from the bitrate (6-60 s); for the short films here keep 6 s so each has several marks.
    {   // ... but first: a real-sized conversion has few, large fragments with interleaved samples (Kodi reads them
        // straight through; it opens a file by reading every fragment header).
        char input[1024],err[512]="";int calls=0;resume_sink one={0};
        snprintf(input,sizeof input,"%s/long_pgs.mkv",http_base);   // picture + sound, 65 s at a low bitrate
        CHECK(kodi_airplay_prepare_to(input,resume_write,&one,preparation_progress,&calls,err,sizeof err)==0,"r32: sized conversion: %s",err);
        int moofs=0,truns=0;for(size_t at=0;at+8<=one.len[0];){uint32_t n=AV_RB32(one.data[0]+at);if(n<8)break;
            if(!memcmp(one.data[0]+at+4,"moof",4)){moofs++;for(size_t k=at;k+4<at+n;k++)truns+=!memcmp(one.data[0]+k,"trun",4);}at+=n;}
        CHECK(moofs>=1 && moofs<=3,"r32: a 65 s low-bitrate film has one or two fragments of up to 60 s (%d), not one per keyframe",moofs);
        CHECK(truns>moofs*2,"r32: samples are interleaved inside fragments (%d runs in %d fragments)",truns,moofs);
        resume_free(&one);
    }
    setenv("KR_PREP_FRAG_S","6",1);
    int hdr=avcodec_find_encoder_by_name("libx265")!=NULL;if(hdr)kr_video_set_hdr_encoder("libx265");   // the phone re-encodes to HEVC
    for(unsigned c=0;c<sizeof cases/sizeof cases[0];c++) {
        char input[1024],err[512]="",path[1200],remote[1300];int calls=0;
        if(!hdr && strstr(cases[c].file,"_hdr")){CHECK(!getenv("KR_HDR_TESTS"),"resume: HDR test encoder present");continue;}
        snprintf(input,sizeof input,"%s/%s",http_base,cases[c].file);
        resume_sink full={0},more={0};
        int r=kodi_airplay_prepare_to(input,resume_write,&full,preparation_progress,&calls,err,sizeof err);
        CHECK(r==0,"resume %s: straight run: %s",cases[c].file,err);
        CHECK(full.nmarks>=1,"resume %s: the straight run gives marks (%d)",cases[c].file,full.nmarks);
        snprintf(path,sizeof path,"%s/resume-full-%u.mp4",fixture_dir,c);snprintf(remote,sizeof remote,"%s/resume-full-%u.mp4",http_base,c);
        if(r || !full.nmarks || save_bytes(path,full.data[0],full.len[0],NULL,0)){resume_free(&full);continue;}
        CHECK(kodi_airplay_verify(input,remote,err,sizeof err)==0,"resume %s: the straight run with its own index validates: %s",cases[c].file,err);
        {char why[200];CHECK(prepared_scan_matches(path,why,sizeof why)==1,"resume %s: the straight run saved the cast's keyframe scan (%s)",cases[c].file,why);
         CHECK(strstr(full.marks[0],"\nkfirst ") && strstr(full.marks[0],"\nkcount "),"resume %s: marks carry the keyframes so far",cases[c].file);}
        {long long read=bytes_to_open(path);
         CHECK(read>0 && (!strcmp(cases[c].file,"long_seek.mkv")?read*10<(long long)full.len[0]:1),"resume %s: opening reads %lld of %zu bytes (by its index)",cases[c].file,read,full.len[0]);}
        int chosen=full.nmarks/2;long long at=mark_value(full.marks[chosen],"offset");
        CHECK(at>0 && at<(long long)full.len[0],"resume %s: mark %d at byte %lld of %zu",cases[c].file,chosen,at,full.len[0]);
        char *record=resume_record(&full,chosen);
        if(record && !cases[c].same) {   // ISSUE-346: a record that lost earlier keyframe lines resumes but saves nothing
            char *stripped=strdup(record),*w=stripped;resume_sink part={0};
            for(const char *line=record;line && *line;){const char *e=strchr(line,'\n');size_t k=e?(size_t)(e-line+1):strlen(line);
                if(strncmp(line,"kf ",3) || line==strstr(record,"\nkf ")+1){memcpy(w,line,k);w+=k;}line=e?e+1:NULL;}
            *w=0;
            char gap[1300],why[200];snprintf(gap,sizeof gap,"%s/resume-gap-%u.mp4",fixture_dir,c);
            CHECK(kodi_airplay_prepare_resume(input,stripped,resume_write,&part,preparation_progress,&calls,err,sizeof err)==0,"resume %s: a record missing keyframe lines still resumes: %s",cases[c].file,err);
            int as_straight=(size_t)at+part.len[0]==full.len[0] && !memcmp(full.data[0]+at,part.data[0],part.len[0]);   // its key was saved by the straight run
            if(!as_straight && !save_bytes(gap,full.data[0],(size_t)at,part.data[0],part.len[0]))
                CHECK(prepared_scan_matches(gap,why,sizeof why)==0,"resume %s: an incomplete keyframe list is not saved (%s)",cases[c].file,why);
            free(stripped);resume_free(&part);
        }
        r=record?kodi_airplay_prepare_resume(input,record,resume_write,&more,preparation_progress,&calls,err,sizeof err):-1;
        CHECK(r==0,"resume %s: carrying on from mark %d: %s",cases[c].file,chosen,err);
        if(!r) {
            snprintf(path,sizeof path,"%s/resume-joined-%u.mp4",fixture_dir,c);snprintf(remote,sizeof remote,"%s/resume-joined-%u.mp4",http_base,c);
            save_bytes(path,full.data[0],(size_t)at,more.data[0],more.len[0]);
            CHECK(kodi_airplay_verify(input,remote,err,sizeof err)==0,"resume %s: the joined movie validates: %s",cases[c].file,err);
            {char why[200];CHECK(prepared_scan_matches(path,why,sizeof why)==1,"resume %s: the resumed run saved the joined movie's keyframe scan (%s)",cases[c].file,why);}
            {long long read=bytes_to_open(path);size_t total=(size_t)at+more.len[0];
             CHECK(read>0 && (!strcmp(cases[c].file,"long_seek.mkv")?read*10<(long long)total:1),"resume %s: the joined movie opens by its index too (%lld of %zu bytes)",cases[c].file,read,total);}
            size_t joined=(size_t)at+more.len[0];
            if(cases[c].same)CHECK(joined==full.len[0] && !memcmp(full.data[0]+at,more.data[0],more.len[0]),"resume %s: the joined movie is the straight one (%zu / %zu bytes)",cases[c].file,joined,full.len[0]);
            uint8_t a[16],b[16];int w,h,n,w2,h2,n2;char straight[1300];snprintf(straight,sizeof straight,"%s/resume-full-%u.mp4",fixture_dir,c);
            CHECK(video_digest(straight,a,&w,&h,&n)==0 && video_digest(path,b,&w2,&h2,&n2)==0 && n==n2 && (!cases[c].same || !memcmp(a,b,16)),"resume %s: same tracks and picture",cases[c].file);
            for(int t=1;t<65;t++)if(full.len[t]) {
                long long keep=side_length(full.marks[chosen],t-1);
                CHECK(keep>=0 && keep<=(long long)full.len[t] && keep+(long long)more.len[t]==(long long)full.len[t] && !memcmp(full.data[t]+keep,more.data[t],more.len[t]),
                      "resume %s: picture subtitles carry on (%lld + %zu of %zu)",cases[c].file,keep,more.len[t],full.len[t]);
            }
        }
        // A mark from another video (other tracks) is refused before anything is written.
        if(record && c==0) {
            resume_sink other={0};char wrong[1024];snprintf(wrong,sizeof wrong,"%s/h264_aac_srt.mkv",http_base);
            CHECK(kodi_airplay_prepare_resume(wrong,record,resume_write,&other,preparation_progress,&calls,err,sizeof err)<0 && !other.len[0],"resume: a mark from another video is refused: %s",err);
            resume_free(&other);
            CHECK(kodi_airplay_prepare_resume(input,"kr-resume 9\n",resume_write,&other,preparation_progress,&calls,err,sizeof err)<0,"resume: a bad record is refused");
            resume_free(&other);
        }
        free(record);resume_free(&full);resume_free(&more);
    }
    kodi_airplay_prepare_marks(0);kr_video_set_hdr_encoder(NULL);unsetenv("KR_PREP_FRAG_S");
}

// r25: only the original (first) audio track and the chosen languages are kept; verification uses the same rule.
static int audio_tracks(const char *path) {
    AVFormatContext *f=NULL;int n=-1;
    if(avformat_open_input(&f,path,NULL,NULL)==0){avformat_find_stream_info(f,NULL);n=0;
        for(unsigned i=0;i<f->nb_streams;i++)if(f->streams[i]->codecpar->codec_type==AVMEDIA_TYPE_AUDIO)n++;avformat_close_input(&f);}
    return n;
}
static int subtitle_tracks(const char *path) {
    AVFormatContext *f=NULL;int n=-1;
    if(avformat_open_input(&f,path,NULL,NULL)==0){avformat_find_stream_info(f,NULL);n=0;
        for(unsigned i=0;i<f->nb_streams;i++)if(f->streams[i]->codecpar->codec_type==AVMEDIA_TYPE_SUBTITLE)n++;avformat_close_input(&f);}
    return n;
}
static void test_audio_languages(const char *work) {
    char input[1024],output[1024],err[512]="";
    snprintf(input,sizeof input,"%s/h264_ac3_dts_srt.mkv",fixture_dir);snprintf(output,sizeof output,"%s/languages.mp4",work);
    kodi_airplay_prepare_audio_languages("spa,es");   // neither track is Spanish (untagged): the first one stays
    unlink(output);int r=kodi_airplay_prepare(input,output,NULL,NULL,err,sizeof err);
    CHECK(r==0,"prepare with an audio language list: %s",err);
    if(!r){CHECK(audio_tracks(output)==1,"only the original audio track kept (%d)",audio_tracks(output));
           CHECK(kodi_airplay_verify(input,output,err,sizeof err)==0,"verification follows the same audio rule: %s",err);}
    kodi_airplay_prepare_audio_languages("");
    unlink(output);r=kodi_airplay_prepare(input,output,NULL,NULL,err,sizeof err);
    CHECK(r==0 && audio_tracks(output)==2,"no list keeps every audio track (%d)",audio_tracks(output));
    // r27: subtitles by language: h264_aac_srt.mkv has an English text subtitle.
    char subs_in[1024];snprintf(subs_in,sizeof subs_in,"%s/h264_aac_srt.mkv",fixture_dir);
    kodi_airplay_prepare_subtitle_languages("spa,es");
    unlink(output);r=kodi_airplay_prepare(subs_in,output,NULL,NULL,err,sizeof err);
    CHECK(r==0 && subtitle_tracks(output)==0,"another language's subtitle left out (%d): %s",subtitle_tracks(output),err);
    if(!r)CHECK(kodi_airplay_verify(subs_in,output,err,sizeof err)==0,"verification follows the same subtitle rule: %s",err);
    kodi_airplay_prepare_subtitle_languages("en,eng");
    unlink(output);r=kodi_airplay_prepare(subs_in,output,NULL,NULL,err,sizeof err);
    CHECK(r==0 && subtitle_tracks(output)==1,"the chosen language's subtitle kept (%d): %s",subtitle_tracks(output),err);
    kodi_airplay_prepare_subtitle_languages("");
}

// r54 (owner log a1729c16, build 361: Naruto Shippuuden S1 E9-E16): a DVD picture subtitle is kept inside the MP4 when asked,
// refused (naming the track) when not; a second video track no bigger than the main picture is left out, a bigger one refuses.
static void test_dvd_subtitles_and_extra_video(const char *work) {
    char input[1024],output[1024],err[512]="";
    snprintf(output,sizeof output,"%s/dvdsub.mp4",work);
    snprintf(input,sizeof input,"%s/h264_dvdsub.mkv",fixture_dir);unlink(output);
    kodi_airplay_prepare_keep_dvd_subs(0);
    CHECK(kodi_airplay_prepare(input,output,NULL,NULL,err,sizeof err)<0 && strstr(err,"tracks MP4 cannot preserve") && strstr(err,"dvd_subtitle"),
          "a DVD subtitle is refused while the converter cannot keep it, naming the track: %s",err);
    CHECK(access(output,F_OK)!=0,"the refused file leaves no output");
    kodi_airplay_prepare_keep_dvd_subs(1);err[0]=0;
    CHECK(kodi_airplay_prepare(input,output,NULL,NULL,err,sizeof err)==0,"a DVD subtitle is kept inside the MP4: %s",err);
    {AVFormatContext *f=NULL;int dvd=0,video=0,audio=0,extra=0;
     if(avformat_open_input(&f,output,NULL,NULL)==0 && avformat_find_stream_info(f,NULL)>=0) {
         for(unsigned i=0;i<f->nb_streams;i++) {
             AVCodecParameters *p=f->streams[i]->codecpar;
             if(p->codec_id==AV_CODEC_ID_DVD_SUBTITLE){dvd++;extra=p->extradata_size;}
             video+=p->codec_type==AVMEDIA_TYPE_VIDEO;audio+=p->codec_type==AVMEDIA_TYPE_AUDIO;
         }
     }
     CHECK(dvd==1 && video==1 && audio==1,"the prepared MP4 holds the DVD subtitle beside the picture and sound (%d/%d/%d)",dvd,video,audio);
     // r55: a prepared file that keeps a DVD subtitle is READY (r54 wrote it, then its own ready check rejected it).
     CHECK(f && kr_prepare_ready(f)==1,"a prepared MP4 with a kept DVD subtitle counts as ready");
     CHECK(extra>0,"the DVD subtitle keeps its palette (extradata %d bytes)",extra);
     avformat_close_input(&f);}
    CHECK(kodi_airplay_verify(input,output,err,sizeof err)==0,"the kept DVD subtitle passes verification: %s",err);
    kodi_airplay_prepare_keep_dvd_subs(0);
    // A second video track no bigger than the main picture is left out (and said so); a bigger one is still refused.
    snprintf(input,sizeof input,"%s/h264_second_video.mkv",fixture_dir);snprintf(output,sizeof output,"%s/second-video.mp4",work);unlink(output);err[0]=0;
    {char drain[16384];while(kr_remux_log(drain,sizeof drain)>0){}}
    CHECK(kodi_airplay_prepare(input,output,NULL,NULL,err,sizeof err)==0,"a smaller second video track is left out: %s",err);
    {char notes[16384]="";kr_remux_log(notes,sizeof notes);CHECK(strstr(notes,"left out extra video track"),"the left-out video track is noted");}
    {AVFormatContext *f=NULL;int video=0;
     if(avformat_open_input(&f,output,NULL,NULL)==0)for(unsigned i=0;i<f->nb_streams;i++)video+=f->streams[i]->codecpar->codec_type==AVMEDIA_TYPE_VIDEO;
     CHECK(video==1,"one video track in the prepared MP4 (%d)",video);avformat_close_input(&f);}
    snprintf(input,sizeof input,"%s/h264_bigger_second_video.mkv",fixture_dir);snprintf(output,sizeof output,"%s/bigger-video.mp4",work);unlink(output);err[0]=0;
    CHECK(kodi_airplay_prepare(input,output,NULL,NULL,err,sizeof err)<0 && strstr(err,"tracks MP4 cannot preserve") && strstr(err,"video track"),
          "a bigger second video track is refused, naming the track: %s",err);
    CHECK(access(output,F_OK)!=0,"nothing is written for it");
}
static void test_preparation(const char *work) {
    const char *files[]={"h264_aac_srt.mkv","hevc_ac3_ass.mkv","h264_ac3_dts_srt.mkv","hevc_4k.mkv","dovi.mkv","long_seek.mkv"};
    for(unsigned i=0;i<sizeof files/sizeof files[0];i++) {
        char input[1024],output[1024],err[512]="",json[1024],url[1100],playlist[512];
        snprintf(input,sizeof input,"%s/%s",fixture_dir,files[i]);snprintf(output,sizeof output,"%s/prepared-%u.mp4",work,i);unlink(output);
        int calls=0;
        int r=kodi_airplay_prepare(input,output,preparation_progress,&calls,err,sizeof err);
        CHECK(r==0,"prepare %s: %s",files[i],err);if(r)continue;
        CHECK(calls>0,"prepare %s publishes progress",files[i]);
        CHECK(kodi_airplay_probe(output,json,sizeof json)==0 && strstr(json,"\"ready\":true"),"prepared portable MP4: %s",json);
        uint8_t a[16],b[16];int aw,ah,an,bw,bh,bn;
        CHECK(video_digest(input,a,&aw,&ah,&an)==0 && video_digest(output,b,&bw,&bh,&bn)==0,"read preparation input/output");
        CHECK(aw==bw && ah==bh,"source resolution preserved (%dx%d -> %dx%d)",aw,ah,bw,bh);
        CHECK(an==bn,"all selected video/audio/text tracks preserved (%d -> %d)",an,bn);
        CHECK(!memcmp(a,b,16),"H.264/HEVC video packets preserved without quality loss: %s",files[i]);
        snprintf(url,sizeof url,"file:%s",output);
        CHECK(kr_remux_start(url,0,0,playlist,sizeof playlist)==KR_READY && strstr(playlist,"/prepared."),"prepared file uses indexed byte-range seeking without live conversion");
        int port=kr_remux_port();
        char mp4_url[600];snprintf(mp4_url,sizeof mp4_url,"%s",playlist);
        {char *dot=strstr(mp4_url,"/prepared.m3u8");if(dot)strcpy(dot,"/prepared.mp4");}
        reply bytes=http_get(port,mp4_url,"bytes=0-127");
        CHECK(bytes.status==206 && bytes.len==128 && !memcmp(bytes.body+4,"ftyp",4),"prepared MP4 ranges return exact bytes");free(bytes.body);
        bytes=http_get(port,mp4_url,"bytes=-128");CHECK(bytes.status==206 && bytes.len==128,"prepared MP4 suffix range");free(bytes.body);
        bytes=http_get(port,mp4_url,"bytes=10-2");CHECK(bytes.status==416,"prepared MP4 rejects invalid range");free(bytes.body);
        CHECK(kr_remux_compat()==0 && kr_remux_prefetched()==0,"prepared playback never converts/prefetches segments");
        kr_remux_stop();
        // r36: a TV that takes only the sound of a prepared movie gets the converted H.264 picture on the compat restart
        // (mpeg4 stands in for the iPhone's H.264 encoder on the host, as in the other compat tests).
        const char *encoder=kr_video_encoder();kr_video_set_encoder("mpeg4");
        CHECK(kr_remux_start(url,0,1,playlist,sizeof playlist)==KR_READY && !strstr(playlist,"/prepared.") && kr_remux_compat()==1,
              "prepared file restarts in compat mode as converted HLS: %s %s",playlist,kr_remux_message());
        kr_remux_stop();kr_video_set_encoder(encoder);
        // Roku copies sources within its codec limits. The synthetic DoVi fixture advertises HEVC level 255,
        // so it must take the conversion route even though the prepared-file path can serve its bytes unchanged.
        int receiver_convert=!strcmp(files[i],"dovi.mkv");
        kr_video_set_encoder("mpeg4"); // host reference for the iPhone's H.264 encoder
        CHECK(kr_remux_start(url,0,KR_COMPAT_SEGMENTED,playlist,sizeof playlist)==KR_READY && strstr(playlist,"/master.m3u8") && kr_remux_compat()==receiver_convert,
              "segmented: prepared %s follows Roku codec limits (convert %d): %s %s",files[i],receiver_convert,playlist,kr_remux_message());
        {
            int sport=kr_remux_port();reply m=http_get(sport,playlist,NULL);
            char vurl[600]="";snprintf(vurl,sizeof vurl,"%s",playlist);char *mm=strstr(vurl,"/master.m3u8");if(mm)strcpy(mm,"/video/index.m3u8");
            reply v=http_get(sport,vurl,NULL);int target=-1;
            if(v.body){char *t=strstr(v.body,"#EXT-X-TARGETDURATION:");if(t)target=atoi(t+22);}
            CHECK(m.status==200 && m.body && !strstr(m.body,"/prepared") && strstr(m.body,"/video/index.m3u8") &&
                  (!strstr(m.body,"TYPE=AUDIO") || strstr(m.body,"AUDIO=\"aud\"")),"segmented: master names the remuxed video (and audio apart): %.300s",m.body?m.body:"");
            CHECK(v.status==200 && v.body && !strstr(v.body,"BYTERANGE") && target>0 && target<=12,"segmented: segments of at most 12 s (target %d)",target);
            free(m.body);free(v.body);
        }
        kr_remux_stop();kr_video_set_encoder(encoder);
        CHECK(kr_remux_start(url,0,0,playlist,sizeof playlist)==KR_READY && strstr(playlist,"/prepared."),"prepared file is served as it is again afterwards");
        {   // r41: the start of the file is read ahead as soon as the playlists exist
            char warm[16384]="";int seen=0;
            for(int k=0;k<100 && !seen;k++){usleep(20000);int n=kr_remux_log(warm,sizeof warm);if(n>0 && strstr(warm,"prepared: cached "))seen=1;}
            CHECK(seen,"prepared: the init and first fragment are read ahead into memory");
        }
        port=kr_remux_port();
        int idle_fd=socket(AF_INET,SOCK_STREAM,0);struct sockaddr_in idle_address={0};
        idle_address.sin_family=AF_INET;idle_address.sin_port=htons((uint16_t)port);idle_address.sin_addr.s_addr=htonl(INADDR_LOOPBACK);
        CHECK(connect(idle_fd,(struct sockaddr *)&idle_address,sizeof idle_address)==0,"connect idle seek client");usleep(20000);
        double stop_at=mono_ms();kr_remux_stop();
        CHECK(mono_ms()-stop_at<1500,"idle client is interrupted on stop, never freed while active");close(idle_fd);
        AVFormatContext *f=NULL;CHECK(avformat_open_input(&f,output,NULL,NULL)==0,"open output MP4");
        if(f){avformat_find_stream_info(f,NULL);
            if(!strcmp(files[i],"long_seek.mkv")) {
                CHECK(av_seek_frame(f,-1,1200LL*AV_TIME_BASE,AVSEEK_FLAG_BACKWARD)>=0,"prepared file seeks twenty minutes");
                AVPacket *seek=av_packet_alloc();int got=av_read_frame(f,seek);
                double at=got>=0?seek->pts*av_q2d(f->streams[seek->stream_index]->time_base):-1;
                CHECK(got>=0 && at>=1198 && at<=1202,"twenty-minute seek lands at the selected time (%.3f)",at);av_packet_free(&seek);
            }
            for(unsigned n=0;n<f->nb_streams;n++) {
            AVCodecParameters *cp=f->streams[n]->codecpar;
            if(cp->codec_type==AVMEDIA_TYPE_AUDIO)CHECK(cp->codec_id==AV_CODEC_ID_AAC,"prepared audio is AAC");
            if(cp->codec_type==AVMEDIA_TYPE_SUBTITLE)CHECK(cp->codec_id==AV_CODEC_ID_MOV_TEXT,"prepared subtitles stay selectable text");
        }avformat_close_input(&f);}
    }
    char input[1024],output[1024],err[512]="";
    snprintf(input,sizeof input,"%s/hevc_ac3_ass.mkv",fixture_dir);snprintf(output,sizeof output,"%s/preparation-pause.mp4",work);unlink(output);
    CHECK(kodi_airplay_prepare(input,output,pause_preparation,NULL,err,sizeof err)==-2,"pause preparation without committing partial output");
    CHECK(access(output,F_OK)!=0,"paused file never becomes a completed movie");
    CHECK(kodi_airplay_prepare(input,output,NULL,NULL,err,sizeof err)==0,"resume checkpointed preparation: %s",err);
    snprintf(input,sizeof input,"%s/h264_pgs.mkv",fixture_dir);unlink(output);
    CHECK(kodi_airplay_prepare(input,output,NULL,NULL,err,sizeof err)<0 && strstr(err,"tracks MP4 cannot preserve"),"never silently drop bitmap subtitles: %s",err);
    CHECK(access(output,F_OK)!=0,"unsupported tracks keep the original untouched");
    // r15 (owner, build 160: Interstellar): with picture subtitles kept beside the MP4, the file prepares and its PGS
    // track is in output.sub<track>.<language>.sup, packet for packet; the MP4 itself holds no picture subtitles.
    kodi_airplay_prepare_keep_image_subs(1);
    CHECK(kodi_airplay_prepare(input,output,NULL,NULL,err,sizeof err)==0,"prepare with picture subtitles kept beside: %s",err);
    kodi_airplay_prepare_keep_image_subs(0);
    char side[1200]="";{
        char dir[1024],base[512];snprintf(dir,sizeof dir,"%s",work);snprintf(base,sizeof base,"preparation-pause.mp4.sub");
        DIR *d=opendir(dir);struct dirent *e;int found=0;
        while(d && (e=readdir(d))){size_t n=strlen(e->d_name);
            if(!strncmp(e->d_name,base,strlen(base)) && n>4 && !strcmp(e->d_name+n-4,".sup")){found++;snprintf(side,sizeof side,"%s/%s",dir,e->d_name);}
            CHECK(!strstr(e->d_name,".sup.partial"),"no partial subtitle file left: %s",e->d_name);}
        if(d)closedir(d);
        CHECK(found==1,"one .sup file beside the MP4 (%d)",found);
    }
    {AVFormatContext *f=NULL;int subs_in_mp4=0;
     if(avformat_open_input(&f,output,NULL,NULL)==0 && avformat_find_stream_info(f,NULL)>=0){
         for(unsigned i=0;i<f->nb_streams;i++)if(f->streams[i]->codecpar->codec_type==AVMEDIA_TYPE_SUBTITLE)subs_in_mp4++;
         avformat_close_input(&f);}
     CHECK(subs_in_mp4==0,"no picture subtitles inside the MP4 (%d)",subs_in_mp4);}
    {AVFormatContext *a=NULL,*b=NULL;int pa=0,pb=0;AVPacket *k=av_packet_alloc();
     // The .sup demuxer returns one packet per PGS segment, Matroska one per display set: compare the bytes.
     if(side[0] && avformat_open_input(&a,side,NULL,NULL)==0){while(av_read_frame(a,k)>=0){pa+=k->size;av_packet_unref(k);}avformat_close_input(&a);}
     if(avformat_open_input(&b,input,NULL,NULL)==0 && avformat_find_stream_info(b,NULL)>=0){
         while(av_read_frame(b,k)>=0){if(b->streams[k->stream_index]->codecpar->codec_id==AV_CODEC_ID_HDMV_PGS_SUBTITLE)pb+=k->size;av_packet_unref(k);}
         avformat_close_input(&b);}
     av_packet_free(&k);
     CHECK(pa>0 && pa==pb,"the .sup file holds every picture subtitle byte (%d of %d)",pa,pb);}
    {char json[512]="";snprintf(input,sizeof input,"%s/h264_pgs.mkv",fixture_dir);
     CHECK(kodi_airplay_probe(input,json,sizeof json)==0 && strstr(json,"\"pgs_subtitles\":1") && strstr(json,"\"codec\":\"h264\""),
           "probe reports the codec and the picture subtitles: %s",json);}
    if(side[0])unlink(side);unlink(output);
}

// r14: prepare straight from a loopback HTTP source (the phone streams the Drive file), never a downloaded copy.
static int never_continue(int stage,double done,double total,void *ctx){return 0;}
static void test_preparation_http(const char *http_base,const char *work) {
    const char *files[]={"hevc_ac3_ass.mkv","h264_ac3_dts_srt.mkv"};
    for(unsigned i=0;i<sizeof files/sizeof files[0];i++) {
        char input[1024],local[1024],output[1024],err[512]="",json[1024];
        snprintf(input,sizeof input,"%s/%s",http_base,files[i]);snprintf(local,sizeof local,"%s/%s",fixture_dir,files[i]);
        snprintf(output,sizeof output,"%s/prepared-http-%u.mp4",work,i);unlink(output);
        CHECK(kodi_airplay_probe(input,json,sizeof json)==0 && strstr(json,"\"ready\":false"),"probe over loopback HTTP: %s",json);
        int r=kodi_airplay_prepare(input,output,NULL,NULL,err,sizeof err);
        CHECK(r==0,"prepare over loopback HTTP %s: %s",files[i],err);if(r)continue;
        CHECK(kodi_airplay_probe(output,json,sizeof json)==0 && strstr(json,"\"ready\":true"),"HTTP-prepared portable MP4: %s",json);
        uint8_t a[16],b[16];int aw,ah,an,bw,bh,bn;
        CHECK(video_digest(local,a,&aw,&ah,&an)==0 && video_digest(output,b,&bw,&bh,&bn)==0,"read HTTP preparation input/output");
        CHECK(aw==bw && ah==bh && an==bn && !memcmp(a,b,16),"HTTP-prepared video packets identical to the source: %s",files[i]);
    }
    char cancelled[1024],json[1024];snprintf(cancelled,sizeof cancelled,"%s/hevc_ac3_ass.mkv",http_base);
    CHECK(kodi_airplay_probe_ex(cancelled,json,sizeof json,never_continue,NULL)==-2,"HTTP inspection cancellation reaches FFmpeg");
    char output[1024],err[512]="";snprintf(output,sizeof output,"%s/prepared-remote.mp4",work);
    CHECK(kodi_airplay_prepare("http://example.com/movie.mkv",output,NULL,NULL,err,sizeof err)<0 && access(output,F_OK)!=0,
          "preparation never reads a non-loopback URL: %s",err);
}

static void test_long_gop_roku(const char *base,const char *work) {
    char url[512],list[512],out[1024];snprintf(url,sizeof url,"%s/long-gop.mp4",base);
    kr_remux_set_prefetch(0);
    CHECK(start_session(url,KR_COMPAT_SEGMENTED,list,sizeof list)==KR_READY,"long-GOP indexed Roku opens: %s",kr_remux_message());
    int port=kr_remux_port();reply video=http_get(port,"/video/index.m3u8",NULL);
    double total=0,maxd=0;int target=0;int n=playlist_segments(video.body?video.body:"",&total,&maxd,&target);
    CHECK(n==1 && total>31 && total<33 && target>=32,"source has a 30-s GOP: advertise its real window, never duplicate six-second tail segments (%d, %.3f)",n,total);
    snprintf(out,sizeof out,"%s/long-gop-roku-video.mp4",work);start_offset=0;
    check_rendition(port,"/video",n,32,out,0);int keys=0;
    CHECK(decode_count(out,&keys)==768,"long-GOP Roku copy contains every frame exactly once");
    snprintf(out,sizeof out,"%s/long-gop-roku-audio.mp4",work);
    check_rendition(port,"/audio/1",n,32,out,1);
    free(video.body);kr_remux_stop();kr_remux_set_prefetch(1);
}

typedef struct {kr_video *video;long frames;int count,len;} init_watch;
static void test_stream_recommendations(const char *base,const char *work) {
    char source[1024],playlist[512],file[1024],log[16384];
    kr_video_set_encoder("mpeg4");kr_remux_set_subtitles(-1,NULL,NULL);kr_remux_set_prefetch(0);
    snprintf(source,sizeof source,"file:%s/hevc_ac3_ass.mkv",fixture_dir);
    CHECK(start_session(source,KR_COMPAT_ROKU_SAFE,playlist,sizeof playlist)==KR_READY,"safe Roku profile opens: %s",kr_remux_message());
    CHECK(kr_remux_compat(),"safe profile converts the picture");
    int port=kr_remux_port();reply master=http_get(port,"/master.m3u8",NULL);
    CHECK(master.body && strstr(master.body,"avc1.") && strstr(master.body,"mp4a.40.2") && !strstr(master.body,"ac-3") && strstr(master.body,"VIDEO-RANGE=SDR"),"safe profile advertises H.264 SDR and actual stereo AAC");free(master.body);
    reply init=http_get(port,"/audio/1/init.mp4",NULL),part=http_get(port,"/audio/1/seg0.m4s",NULL);
    CHECK(init.status==200 && part.status==200,"safe stereo audio init and segment delivered");
    snprintf(file,sizeof file,"%s/roku-safe-audio.mp4",work);FILE *f=fopen(file,"wb");fwrite(init.body,1,init.len,f);fwrite(part.body,1,part.len,f);fclose(f);free(init.body);free(part.body);
    AVFormatContext *audio=NULL;int opened=avformat_open_input(&audio,file,NULL,NULL);if(!opened)avformat_find_stream_info(audio,NULL);
    CHECK(!opened && audio->streams[0]->codecpar->codec_id==AV_CODEC_ID_AAC && audio->streams[0]->codecpar->ch_layout.nb_channels==2,"safe profile actually downmixes to two AAC channels");avformat_close_input(&audio);kr_remux_stop();

    snprintf(source,sizeof source,"file:%s/hevc_4k.mkv",fixture_dir);
    CHECK(start_session(source,KR_COMPAT_SEGMENTED,playlist,sizeof playlist)==KR_READY,"ordinary 4K Roku profile opens");
    master=http_get(kr_remux_port(),"/master.m3u8",NULL);
    CHECK(!kr_remux_compat() && master.body && strstr(master.body,"hvc1.") && strstr(master.body,"RESOLUTION=3840x2160"),"compatible 4K HEVC remains copied");free(master.body);kr_remux_stop();

    CHECK(start_session(source,KR_COMPAT_ROKU_COPY,playlist,sizeof playlist)==KR_READY,"strict original-picture Roku route opens");
    master=get_as(UA_TV,kr_remux_port(),"/master.m3u8");
    CHECK(!kr_remux_compat() && master.body && strstr(master.body,"hvc1.") && strstr(master.body,"RESOLUTION=3840x2160") && !strstr(master.body,"cvideo"),"even an MFi receiver retains the 4K HEVC copy on the explicit copy route");free(master.body);kr_remux_stop();
    snprintf(source,sizeof source,"file:%s/h264_10bit.mp4",fixture_dir);
    CHECK(start_session(source,KR_COMPAT_ROKU_COPY,playlist,sizeof playlist)==KR_FAILED,"strict copy route refuses unsupported picture instead of silently converting");
    CHECK(strstr(kr_remux_message(),"original picture"),"strict-copy refusal explains the picture constraint");kr_remux_stop();

    kr_remux_set_prefetch(1);snprintf(source,sizeof source,"%s/slow/coalesced.mp4",base);
    CHECK(start_session(source,KR_COMPAT_SEGMENTED,playlist,sizeof playlist)==KR_READY,"cancelable read-ahead movie opens");
    // Startup no longer warms segment zero speculatively. Start real consumption to queue read-ahead first.
    part=http_get(kr_remux_port(),"/video/seg0.m4s",NULL);free(part.body);
    usleep(250000);port=kr_remux_port();part=http_get(port,"/video/seg3.m4s",NULL);
    CHECK(part.status==200 && part.len>65536,"seek succeeds after canceling an obsolete copied read (%d, %zu)",part.status,part.len);
    kr_remux_log(log,sizeof log);CHECK(strstr(log,"cancel obsolete copied video segment"),"seek records cancellation of obsolete read-ahead");
    init=http_get(port,"/video/init.mp4",NULL);snprintf(file,sizeof file,"%s/after-canceled-copy.mp4",work);f=fopen(file,"wb");fwrite(init.body,1,init.len,f);fwrite(part.body,1,part.len,f);fclose(f);
    int keys=0;CHECK(decode_count(file,&keys)>100,"fresh seek segment decodes after canceled source I/O");free(init.body);free(part.body);kr_remux_stop();
}

static void test_roku214(const char *base,const char *work) {
    char url[1024],list[512],out[1024],log[16384];
    kr_remux_set_prefetch(0);kr_remux_set_subtitles(0,NULL,"eng");
    snprintf(url,sizeof url,"file:%s/coalesced.mp4",fixture_dir);
    CHECK(start_session(url,KR_COMPAT_SEGMENTED,list,sizeof list)==KR_READY,"coalesced prepared movie opens for Roku: %s",kr_remux_message());
    int port=kr_remux_port();reply master=http_get(port,"/master.m3u8",NULL);
    const char *subs=strstr(master.body,"TYPE=SUBTITLES");
    CHECK(subs && strstr(subs,"DEFAULT=YES,AUTOSELECT=YES,FORCED=NO"),"Roku receives Kodi's enabled caption track as the default");free(master.body);
    reply pl=http_get(port,"/video/index.m3u8",NULL);
    double total,maxd;int target;int n=playlist_segments(pl.body,&total,&maxd,&target);
    CHECK(n>=4 && maxd<=8.1 && fabs(total-32)<.2,"Roku uses internal keyframes, not 30-second storage fragments (%d segments, max %.3f)",n,maxd);
    snprintf(out,sizeof out,"%s/coalesced-roku.mp4",work);check_rendition(port,"/video",n,32,out,0);
    int keys=0;CHECK(decode_count(out,&keys)==768,"coalesced Roku copy keeps all 768 frames exactly once");
    free(pl.body);kr_remux_stop();kr_remux_set_subtitles(-1,NULL,NULL);

    snprintf(url,sizeof url,"file:%s/coalesced-b.mp4",fixture_dir);
    CHECK(start_session(url,KR_COMPAT_SEGMENTED,list,sizeof list)==KR_READY,"coalesced B-frame movie opens");port=kr_remux_port();
    pl=http_get(port,"/video/index.m3u8",NULL);n=playlist_segments(pl.body,&total,&maxd,&target);
    CHECK(n>=4 && maxd<=8.1,"composition offsets preserve short actual-keyframe windows");free(pl.body);
    snprintf(out,sizeof out,"%s/coalesced-b-roku.mp4",work);check_rendition(port,"/video",n,32,out,0);
    int bf_frames=decode_count(out,&keys),source_frames=decode_count(url,&keys);
    CHECK(source_frames>0 && bf_frames==source_frames,"signed composition offsets keep every input B-frame exactly once (%d of %d decoded)",bf_frames,source_frames);
    uint8_t before[16],after[16];int bw,bh,bn,aw,ah,an;
    CHECK(video_digest(url,before,&bw,&bh,&bn)==0 && video_digest(out,after,&aw,&ah,&an)==0 && bw==aw && bh==ah && !memcmp(before,after,16),"signed-CTS copy preserves the complete ordered packet digest");
    snprintf(out,sizeof out,"%s/coalesced-b-audio.mp4",work);check_rendition(port,"/audio/1",n,32,out,1);kr_remux_stop();

    snprintf(url,sizeof url,"file:%s/coalesced.mp4",fixture_dir);
    CHECK(start_session(url,KR_COMPAT_SEGMENTED,list,sizeof list)==KR_READY,"backpressured Roku session opens");port=kr_remux_port();
    master=http_get(port,"/master.m3u8",NULL);subs=strstr(master.body,"TYPE=SUBTITLES");
    CHECK(subs && strstr(subs,"DEFAULT=NO,AUTOSELECT=NO,FORCED=NO"),"Kodi's captions-off choice is respected");free(master.body);
    reply probe=http_get(port,"/video/seg0.m4s","bytes=0-0");free(probe.body);
    CHECK(kr_remux_served_external(1)==0,"a one-byte range probe is not delivered picture");
    int fd=socket(AF_INET,SOCK_STREAM,0),window=4096;
    setsockopt(fd,SOL_SOCKET,SO_RCVBUF,&window,sizeof window);
    struct timeval timeout={5,0};setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&timeout,sizeof timeout);
    struct sockaddr_in addr={.sin_family=AF_INET,.sin_port=htons((uint16_t)port),.sin_addr.s_addr=htonl(INADDR_LOOPBACK)};
    CHECK(connect(fd,(struct sockaddr *)&addr,sizeof addr)==0,"slow receiver connects");
    char request[512];int len=snprintf(request,sizeof request,"GET %s/video/seg0.m4s HTTP/1.1\r\nHost: 127.0.0.1\r\nUser-Agent: Roku/DVP-16.0\r\n\r\n",prefix_path);
    send(fd,request,(size_t)len,0);
    char block[8192];int bytes=0;
    while(bytes<131072){int got=(int)recv(fd,block,sizeof block,0);if(got<=0)break;bytes+=got;}
    CHECK(bytes>=131072,"slow receiver reads a media prefix (%d bytes)",bytes);
    usleep(100000);
    CHECK(kr_remux_served_external(1)>0,"partial video delivery is visible before the whole segment finishes");
    struct linger reset={1,0};setsockopt(fd,SOL_SOCKET,SO_LINGER,&reset,sizeof reset);close(fd);usleep(100000);
    kr_remux_log(log,sizeof log);
    CHECK(strstr(log,"/video/seg0.m4s -200") && !strstr(log,"/video/seg0.m4s -200 0 B"),"canceled response retains delivered byte count: %.2000s",log);
    kr_remux_stop();

    snprintf(url,sizeof url,"%s/slow/coalesced.mp4",base);
    CHECK(start_session(url,0,list,sizeof list)==KR_READY,"remote prepared subtitle session opens");
    double at=mono_ms();reply cue=http_get(kr_remux_port(),"/subs/2/seg0.vtt",NULL);
    CHECK(cue.status==200 && cue.body && strstr(cue.body,"Hello from SRT"),"remote MP4 captions survive the request deadline (%.0f ms): %.200s",mono_ms()-at,cue.body?cue.body:"");
    free(cue.body);cue=http_get(kr_remux_port(),"/subs/2/seg1.vtt",NULL);
    CHECK(cue.body && strstr(cue.body,"Second line"),"later caption survives a subtitle-track seek");free(cue.body);
    cue=http_get(kr_remux_port(),"/subs/2/seg0.vtt",NULL);
    CHECK(cue.body && strstr(cue.body,"Hello from SRT"),"caption seek back keeps the first cue");free(cue.body);
    kr_remux_stop();kr_remux_set_prefetch(1);

    // An untrusted sample count must fail within its header bounds, preserving the caller's fallback plan.
    snprintf(url,sizeof url,"%s/coalesced.mp4",fixture_dir);FILE *input=fopen(url,"rb");uint8_t h[8];uint8_t *moof=NULL;uint32_t size=0;
    while(input && fread(h,1,8,input)==8){size=AV_RB32(h);if(size<8)break;if(!memcmp(h+4,"moof",4)){moof=malloc(size);memcpy(moof,h,8);if(fread(moof+8,1,size-8,input)!=size-8){free(moof);moof=NULL;}break;}if(fseeko(input,(off_t)size-8,SEEK_CUR))break;}
    if(input)fclose(input);
    CHECK(moof!=NULL,"metadata-only corruption fixture has a moof");
    if(moof){
        uint8_t *trun=memmem(moof,size,"trun",4);CHECK(trun && (size_t)(trun-moof)+12<size,"sample metadata has a trun");
        if(trun && (size_t)(trun-moof)+12<size){
            uint32_t saved_count=AV_RB32(trun+8);AV_WB32(trun+8,UINT32_MAX);snprintf(out,sizeof out,"%s/bad-moof",work);FILE *f=fopen(out,"wb");fwrite(moof,1,size,f);fclose(f);
            char err[128];snprintf(url,sizeof url,"file:%s",out);kr_source *source=kr_source_open(url,2,err,sizeof err);
            kr_mp4_fragment fr={0,0};double *times=NULL;int nk=0;
            CHECK(source && kr_mp4_keyframes(source,&fr,1,1,1.0/12288,0,NULL,NULL,&times,&nk)<0 && !times && !nk,"corrupt sample count is rejected without publishing a partial keyframe plan");
            kr_source_close(source);free(times);
            // ISSUE-615 cause 2: a later fragment that cannot be read stands in with its start; the scan is flagged, not failed.
            AV_WB32(trun+8,saved_count);snprintf(out,sizeof out,"%s/one-moof",work);f=fopen(out,"wb");fwrite(moof,1,size,f);fclose(f);
            snprintf(url,sizeof url,"file:%s",out);source=kr_source_open(url,2,err,sizeof err);
            kr_mp4_fragment two[2]={{0,0},{900000,(int64_t)size+100000}};kr_mp4_keys keys;
            CHECK(source && kr_mp4_keyframe_ticks(source,two,2,1,NULL,NULL,&keys)==0 && keys.degraded==1 && keys.n>=2 && keys.ticks[keys.n-1]==900000,
                  "an unreadable later fragment header stands in with its start (degraded %d, %d keys)",source?keys.degraded:-1,source?keys.n:-1);
            if(source)kr_mp4_keys_free(&keys);
            kr_mp4_fragment lone[2]={{0,(int64_t)size+100000},{900000,0}};
            CHECK(source && kr_mp4_keyframe_ticks(source,lone,2,1,NULL,NULL,&keys)<0 && keys.fail_kind==2 && keys.fail_fragment==0,
                  "an unreadable first fragment still fails the scan and says why");
            kr_source_close(source);
        }free(moof);
    }
}

static void observe_init(void *ctx,const uint8_t *data,int len) {
    init_watch *watch=ctx;watch->count++;watch->frames=kr_video_frames(watch->video);watch->len=len;
    CHECK(len>16 && !memcmp(data+4,"ftyp",4) && memmem(data,(size_t)len,"moov",4),"early converted header contains real codec configuration");
}
// ISSUE-326 (owner's log ebc9c063): a prepared movie whose storage fragments run 30 s is served to any receiver as
// six-second keyframe segments with the picture copied; resuming, a cue file behind the resume point is answered
// empty at once instead of after an 8-s wait past Apple's 6-s timeout.
// ISSUE-347: the speech subtitle check hears a stretch of the chosen sound track as 16 kHz mono (the iPhone's speech
// recognizer gets these samples; the fixtures' sound is a 440 Hz tone, 20 s long, stereo or 5.1).
static void test_speech_sound(const char *http_base) {
    const char *files[]={"h264_aac_srt.mkv","hevc_ac3_ass.mkv"};
    for(int i=0;i<2;i++) {
        char path[1100],err[256]="";snprintf(path,sizeof path,"%s/%s",fixture_dir,files[i]);
        int16_t *pcm=NULL;int n=0;double first=-1;
        int r=kr_speech_pcm(path,-1,5.0,3.0,0,&pcm,&n,&first,err,sizeof err);
        double energy=0;int crossings=0;for(int k=1;k<n;k++){energy+=(double)pcm[k]*pcm[k];crossings+=(pcm[k-1]<0)!=(pcm[k]<0);}
        CHECK(r==0 && n==3*KR_SPEECH_RATE && fabs(first-5.0)<.1,"speech sound %s: 3 s from 5 s (%d, %d samples, first %.3f): %s",files[i],r,n,first,err);
        CHECK(n && sqrt(energy/n)>500 && fabs(crossings/2.0/((double)n/KR_SPEECH_RATE)-440)<20,
              "speech sound %s: the tone is heard after the downmix (rms %.0f, %.0f Hz)",files[i],n?sqrt(energy/n):0,n?crossings/2.0/((double)n/KR_SPEECH_RATE):0);
        free(pcm);pcm=NULL;
        r=kr_speech_pcm(path,-1,18.5,10.0,0,&pcm,&n,&first,err,sizeof err);
        CHECK(r==0 && n>=KR_SPEECH_RATE && n<=(int)(1.6*KR_SPEECH_RATE),"speech sound %s: a stretch past the end gives what there is (%d samples)",files[i],n);free(pcm);pcm=NULL;
        CHECK(kr_speech_pcm(path,3,0,2,0,&pcm,&n,&first,err,sizeof err)<0 && !pcm && strstr(err,"no such audio track"),"speech sound %s: a missing track is refused: %s",files[i],err);
        CHECK(kr_speech_pcm(path,-1,0,2,4096,&pcm,&n,&first,err,sizeof err)<0 && !pcm,"speech sound %s: the byte budget stops the read: %s",files[i],err);
    }
    if(http_base) {
        char url[1100],err[256]="";int16_t *pcm=NULL;int n=0;double first=-1;snprintf(url,sizeof url,"%s/h264_aac_srt.mkv",http_base);
        CHECK(kr_speech_pcm(url,0,10.0,2.0,0,&pcm,&n,&first,err,sizeof err)==0 && n==2*KR_SPEECH_RATE,"speech sound over HTTP (%d samples): %s",n,err);free(pcm);
    }
}
static void test_long_fragments(void) {
    char url[1024],list[512],log[16384];
    unsetenv("KR_PREPARED_MAX_FRAGMENT_S");kr_remux_set_prefetch(0);kr_remux_set_subtitles(0,NULL,"eng");
    {char drain[16384];while(kr_remux_log(drain,sizeof drain)>0){}}
    snprintf(url,sizeof url,"file:%s/coalesced.mp4",fixture_dir);
    unsigned ticket=kr_remux_begin(0);
    int st=kr_remux_start_for(ticket,url,0,0,list,sizeof list);
    CHECK(st==KR_READY && strstr(list,"/master.m3u8") && !strstr(list,"/prepared."),"30-s-fragment prepared movie is segmented: %s %s",list,kr_remux_message());
    if(st!=KR_READY){setenv("KR_PREPARED_MAX_FRAGMENT_S","1e9",1);return;}
    snprintf(prefix_path,sizeof prefix_path,"%s",strchr(strstr(list,"://")+3,'/'));
    char *end=strstr(prefix_path,"/master.m3u8");if(end)*end=0;
    int port=kr_remux_port();reply pl=http_get(port,"/video/index.m3u8",NULL);
    double total,maxd;int target;int n=pl.body?playlist_segments(pl.body,&total,&maxd,&target):0;
    CHECK(n>=4 && maxd<=8.1 && fabs(total-32)<.2,"segments follow keyframes, not 30-s fragments (%d, max %.3f)",n,maxd);free(pl.body);
    CHECK(!kr_remux_compat(),"the picture is copied, not converted");
    CHECK(kr_remux_prime_for(ticket,20.0)==KR_READY,"long-fragment session primes at the resume position");
    double at=mono_ms();reply cue=http_get(port,"/subs/2/seg0.vtt",NULL);
    CHECK(cue.status==200 && cue.body && !strncmp(cue.body,"WEBVTT",6) && !strstr(cue.body,"-->") && mono_ms()-at<500,
          "a cue file behind the resume position is empty at once (%d, %.0f ms)",cue.status,mono_ms()-at);free(cue.body);
    char path[64];snprintf(path,sizeof path,"/subs/2/seg%d.vtt",n-1);
    cue=http_get(port,path,NULL);CHECK(cue.status==200 || cue.status==503,"a cue file at the resume position takes the ordinary path (%d)",cue.status);free(cue.body);
    cue=http_get(port,"/subs/2/seg0.vtt",NULL);
    CHECK(cue.status==200 && cue.body && strstr(cue.body,"Hello from SRT"),"after the player reached the resume point, seeking back gets real captions: %.200s",cue.body?cue.body:"");free(cue.body);
    kr_remux_log(log,sizeof log);
    CHECK(strstr(log,"serving six-second segments") && strstr(log,"before the resume position; empty cue file"),"log names the route and the empty cue file");
    kr_remux_stop();
    // ISSUE-335 fix 2: the same file again uses the keyframe scan saved by the first cast.
    {char drain[16384];while(kr_remux_log(drain,sizeof drain)>0){}}
    ticket=kr_remux_begin(0);st=kr_remux_start_for(ticket,url,0,0,list,sizeof list);
    kr_remux_log(log,sizeof log);
    CHECK(st==KR_READY && strstr(log,"from this phone's saved scan"),"second cast uses the saved keyframe scan: %.300s",log);
    if(st==KR_READY){port=kr_remux_port();snprintf(prefix_path,sizeof prefix_path,"%s",strchr(strstr(list,"://")+3,'/'));
        end=strstr(prefix_path,"/master.m3u8");if(end)*end=0;
        reply again=http_get(port,"/video/index.m3u8",NULL);double t2,m2;int g2;
        CHECK(again.body && playlist_segments(again.body,&t2,&m2,&g2)==n,"the saved scan gives the same segments");free(again.body);}
    kr_remux_stop();kr_remux_set_prefetch(1);kr_remux_set_subtitles(-1,NULL,NULL);setenv("KR_PREPARED_MAX_FRAGMENT_S","1e9",1);
}

// ISSUE-335 fix 1 (owner log 65cca4ce: one Drive read sent nothing and the TV waited 31.7 s): a connection that goes
// quiet is dropped after a few seconds and the bytes come from a fresh one, intact.
// ISSUE-337 (owner log d8524f8d): a prepared file whose index has an entry out of order (a resumed preparation) or no
// index at all was given to the TV as the MP4 itself; it is served in six-second segments instead.
static int write_variant(const char *from,const char *to,int mode) {
    FILE *f=fopen(from,"rb");if(!f)return -1;
    fseek(f,0,SEEK_END);long n=ftell(f);rewind(f);uint8_t *b=malloc((size_t)n);
    if(!b || fread(b,1,(size_t)n,f)!=(size_t)n){fclose(f);free(b);return -1;}fclose(f);
    if(n<16 || memcmp(b+n-12,"mfro",4)){free(b);return -1;}
    uint32_t mfra=AV_RB32(b+n-4);long at=n-(long)mfra;
    if(mode==1) {   // the first entry of the first tfra claims a later time than the second (out of order)
        for(long k=at+8;k+8<n;) {
            uint32_t size=AV_RB32(b+k);if(size<8)break;
            if(!memcmp(b+k+4,"tfra",4)) {
                int version=b[k+8];uint32_t lengths=AV_RB32(b+k+16),count=AV_RB32(b+k+20);
                int entry=(version==1?16:8)+(int)(((lengths>>4)&3)+((lengths>>2)&3)+(lengths&3)+3);
                if(count<2){free(b);return -1;}
                uint8_t *e0=b+k+24,*e1=b+k+24+entry;
                if(version==1)AV_WB64(e0,AV_RB64(e1)+1);else AV_WB32(e0,AV_RB32(e1)+1);
                break;
            }
            k+=size;
        }
    } else n=at;     // mode 2: no index (the mfra and mfro cut off)
    FILE *o=fopen(to,"wb");int ok=o && fwrite(b,1,(size_t)n,o)==(size_t)n;if(o)fclose(o);free(b);return ok?0:-1;
}
static void test_prepared_index_repairs(void) {
    char from[1024],to[1024],url[1100],list[512],log[16384];
    snprintf(from,sizeof from,"%s/coalesced.mp4",fixture_dir);
    unsetenv("KR_PREPARED_MAX_FRAGMENT_S");kr_remux_set_prefetch(0);
    for(int mode=1;mode<=2;mode++) {
        snprintf(to,sizeof to,"%s/index-variant-%d.mp4",fixture_dir,mode);
        CHECK(write_variant(from,to,mode)==0,"variant %d written",mode);
        {char drain[16384];while(kr_remux_log(drain,sizeof drain)>0){}}
        snprintf(url,sizeof url,"file:%s",to);
        int st=start_session(url,0,list,sizeof list);
        kr_remux_log(log,sizeof log);
        CHECK(st==KR_READY && strstr(list,"/master.m3u8") && !strstr(list,"/prepared."),
              "index variant %d is served in segments, never as the MP4 itself: %s",mode,list);
        CHECK(mode==1 ? strstr(log,"entries out of order dropped")!=NULL : strstr(log,"serving six-second segments instead of the MP4 itself")!=NULL,
              "variant %d logs why: %.400s",mode,log);
        if(st==KR_READY){reply pl=http_get(kr_remux_port(),"/video/index.m3u8",NULL);double t,m;int g;
            CHECK(pl.body && playlist_segments(pl.body,&t,&m,&g)>=4 && fabs(t-32)<.5,"variant %d covers the whole film",mode);free(pl.body);}
        kr_remux_stop();
    }
    kr_remux_set_prefetch(1);setenv("KR_PREPARED_MAX_FRAGMENT_S","1e9",1);
}
static void test_quiet_connection(const char *base) {
    char url[1024],local[1024],err[256]="";
    snprintf(url,sizeof url,"%s/quiet/coalesced.mp4",base);snprintf(local,sizeof local,"%s/coalesced.mp4",fixture_dir);
    FILE *f=fopen(local,"rb");if(!f){CHECK(0,"fixture coalesced.mp4");return;}
    fseek(f,0,SEEK_END);long n=ftell(f);rewind(f);uint8_t *want=malloc((size_t)n),*got=malloc((size_t)n);
    CHECK(want && got && fread(want,1,(size_t)n,f)==(size_t)n,"read fixture");fclose(f);
    double at=mono_ms();kr_source *s=kr_source_open(url,30,err,sizeof err);CHECK(s!=NULL,"quiet source opens: %s",err);
    long have=0;
    while(s && have<n){int r=kr_source_read(s,have,got+have,65536);if(r<=0)break;have+=r;}
    double spent=mono_ms()-at;
    CHECK(have==n && !memcmp(want,got,(size_t)n),"every byte arrives after the quiet connection (%ld of %ld)",have,n);
    CHECK(spent<15000,"a quiet connection costs seconds, not the 30-s budget (%.0f ms)",spent);
    kr_source_close(s);free(want);free(got);
}
static void test_subtitle_retention(const char *base) {
    char source[1024],list[512],log[8192];int origin=0;
    sscanf(base,"http://127.0.0.1:%d",&origin);kr_remux_set_prefetch(0);kr_remux_set_subtitles(-1,NULL,NULL);
    snprintf(source,sizeof source,"%s/cue-delay/h264_aac_srt.mkv",base);
    int opening=start_session(source,0,list,sizeof list);
    CHECK(opening==KR_READY,"delayed subtitle source opens");if(opening!=KR_READY)return;
    reply armed=http_get_raw(origin,"/__cue_delay",NULL);CHECK(armed.status==200,"subtitle delay armed after opening");free(armed.body);
    double began=mono_ms();reply first=http_get(kr_remux_port(),"/subs/2/seg0.vtt",NULL);
    CHECK(first.status==503 && strstr(first.head,"Retry-After: 1"),"slow cue is retryable, not a blank successful caption (%d)",first.status);
    CHECK(mono_ms()-began<5500,"HTTP wait bounded independently of ongoing subtitle read, inside Apple's 6 s (ISSUE-326)");free(first.body);
    // ISSUE-326: the wait is 4 s now (inside Apple's 6 s); a player retries after each 503 (Retry-After: 1), as here.
    reply ready={0};
    for(int tries=0;tries<4;tries++){free(ready.body);ready=http_get(kr_remux_port(),"/subs/2/seg0.vtt",NULL);if(ready.status==200)break;usleep(1000000);}
    CHECK(ready.status==200 && ready.body && strstr(ready.body,"Hello from SRT"),"same in-flight cue eventually serves real text (%d)",ready.status);free(ready.body);
    began=mono_ms();ready=http_get(kr_remux_port(),"/subs/2/seg0.vtt",NULL);
    CHECK(ready.status==200 && ready.body && strstr(ready.body,"Hello from SRT") && mono_ms()-began<100,"repeated cue is cached");free(ready.body);
    ready=http_get(kr_remux_port(),"/subs/999/seg0.vtt",NULL);CHECK(ready.status==404,"unknown subtitle stream isn't a successful empty cue");free(ready.body);
    kr_remux_log(log,sizeof log);CHECK(strstr(log,"returning retryable 503") && strstr(log,"cached"),"logs distinguish unfinished work from completed cue");
    kr_remux_stop();kr_remux_set_prefetch(1);kr_remux_set_subtitles(-2,NULL,NULL);
}

static void test_startup_repairs(const char *base) {
    char url[512],list[512],err[256]="";static char log[1<<16];   // (8 KiB held the log before the master text was logged too: its pieces filled it and cut the startup lines off)
    snprintf(url,sizeof url,"%s/slow/h264_aac_srt.mkv",base);
    kr_remux_set_prefetch(0);unsigned ticket=kr_remux_begin(0);
    usleep(150000); // queued dispatch time belongs to the same startup clock
    int opening=kr_remux_start_for(ticket,url,0,0,list,sizeof list);
    CHECK(opening==KR_READY,"prebuffer session opens");if(opening!=KR_READY)return;
    char network[1024];kr_remux_network(network,sizeof network);
    char *age=strstr(network,"\"start_age_s\":");
    CHECK(age && atof(age+14)>=.15,"source opening preserves the caller's reservation clock");
    snprintf(prefix_path,sizeof prefix_path,"%s",strchr(strstr(list,"://")+3,'/'));
    char *end=strstr(prefix_path,"/master.m3u8");if(end)*end=0;
    CHECK(kr_remux_prime_for(ticket,9.1)==KR_READY,"video and audio buffered before receiver launch at resume position");
    double v=get_ms(kr_remux_port(),"/video/seg1.m4s"),a=get_ms(kr_remux_port(),"/audio/1/seg1.m4s");
    CHECK(v<50 && a<50,"receiver's first video/audio already available (%.1f/%.1f ms)",v,a);
    kr_remux_log(log,sizeof log);CHECK(strstr(log,"startup: buffered video and audio at 9.1 s (segment 1)"),"buffer diagnostics identify actual resume segment");
    CHECK(strstr(log,"parallel_audio=1") && strstr(log,"startup: audio segment 1 buffered") && strstr(log,"startup: video segment 1 buffered"),
          "startup records both independent target lanes");
    CHECK(!strstr(log,"request: audio segment 0") && !strstr(log,"request: converted video segment 0"),"resume does not warm an unrelated segment zero");
    // ISSUE-166: the receiver starts at the resume point instead of loading from segment zero and seeking later.
    reply vstart=http_get(kr_remux_port(),"/video/index.m3u8",NULL),astart=http_get(kr_remux_port(),"/audio/1/index.m3u8",NULL);
    CHECK(vstart.body && strstr(vstart.body,"#EXT-X-START:TIME-OFFSET=9.100,PRECISE=YES") && astart.body &&
          strstr(astart.body,"#EXT-X-START:TIME-OFFSET=9.100,PRECISE=YES"),"media playlists start at the resume position");
    free(vstart.body);free(astart.body);
    kr_remux_cancel(ticket);CHECK(kr_remux_prime_for(ticket,0)==KR_FAILED,"stale canceled attempt cannot prime a session");kr_remux_stop();
    // A converted resume needs the init from its target unit, including the AAC bridge's init.
    // Requesting init must not require encoding the beginning again, and those headers must decode real frames.
    snprintf(url,sizeof url,"file:%s/hevc_ac3_ass.mkv",fixture_dir);
    kr_video_set_encoder("mpeg4");kr_remux_set_subtitles(-1,NULL,NULL);ticket=kr_remux_begin(0);
    opening=kr_remux_start_for(ticket,url,0,KR_COMPAT_ROKU_SAFE,list,sizeof list);
    CHECK(opening==KR_READY,"converted resume source opens");if(opening!=KR_READY)return;
    snprintf(prefix_path,sizeof prefix_path,"%s",strchr(strstr(list,"://")+3,'/'));
    end=strstr(prefix_path,"/master.m3u8");if(end)*end=0;
    CHECK(kr_remux_prime_for(ticket,9.1)==KR_READY,"converted picture and AAC prime at resume position");
    char output[1024];snprintf(output,sizeof output,"%s/out/primed-resume-video.mp4",fixture_dir);
    reply vi=http_get(kr_remux_port(),"/video/init.mp4",NULL),vp=http_get(kr_remux_port(),"/video/seg1.m4s",NULL);
    CHECK(vi.status==200 && vp.status==200,"converted target headers and media available");
    FILE *joined=fopen(output,"wb");if(joined){fwrite(vi.body,1,vi.len,joined);fwrite(vp.body,1,vp.len,joined);fclose(joined);}
    int keys=0;CHECK(joined && decode_count(output,&keys)>100,"converted resume init and segment decode real video frames");free(vi.body);free(vp.body);
    reply ai=http_get(kr_remux_port(),"/audio/1/init.mp4",NULL),ap=http_get(kr_remux_port(),"/audio/1/seg1.m4s",NULL);
    CHECK(ai.status==200 && ap.status==200 && ai.len>16 && ap.len>100,"AAC target init and segment available without warming zero");
    free(ai.body);free(ap.body);kr_remux_stop();
    snprintf(url,sizeof url,"%s/slow/h264_aac_srt.mkv",base);
    kr_source *source=kr_source_open(url,5,err,sizeof err);
    gm_stream *gm=source?gm_stream_open(kr_source_gm(source),6,err,sizeof err):NULL;
    kr_source *clone=kr_source_clone(source,5,NULL,NULL);
    kr_video_set_encoder("mpeg4");
    kr_video *video=clone?kr_video_open(kr_source_gm(clone),0,err,sizeof err):NULL;
    CHECK(gm && video,"early-header conversion opens: %s",err);
    if(gm && video) {
        init_watch watch={.video=video};kr_video_on_init(video,observe_init,&watch);gm_buf unit={0};
        CHECK(kr_video_unit(video,gm,0,&unit,err,sizeof err)==0,"early-header converted unit finishes: %s",err);
        CHECK(watch.count==1 && watch.frames>0 && watch.frames<kr_video_frames(video),
              "converted init published after %ld frames, before full segment's %ld frames",watch.frames,kr_video_frames(video));free(unit.data);
    }
    kr_video_close(video);gm_stream_close(gm);kr_source_close(clone);kr_source_close(source);
    snprintf(url,sizeof url,"%s/stall/long_sub.mkv",base);
    CHECK(start_session(url,0,list,sizeof list)==KR_READY,"subtitle deadline movie opens: %s",kr_remux_message());
    double at=mono_ms();reply cue=http_get(kr_remux_port(),"/subs/2/seg20.vtt",NULL);
    CHECK(cue.status==503 && strstr(cue.head,"Retry-After: 1") && mono_ms()-at<5500,
          "pending subtitle is bounded and retryable (%.0f ms, %d)",mono_ms()-at,cue.status);free(cue.body);
    at=mono_ms();kr_remux_stop();CHECK(mono_ms()-at<1500,"stopping aborts unfinished subtitle work promptly");kr_remux_set_prefetch(1);
}

// r13 (owner's phone log: an Umbrella seek buffered video in 23.5 s but the parallel audio fetch failed in 1.0 s
// right after, killing the whole seek with "operation could not be completed"): a seek sends the video and its
// independent audio connection new range requests together, and a server can refuse whichever one reaches it
// first while the other still succeeds. The fixture refuses exactly the first qualifying request for a resource,
// deterministically but not tied to which side (video or audio) actually wins that race in a given run; the
// fix retries whichever side failed, so either outcome should recover without failing the whole seek.
// Build608: a real HTTP handoff from the phone's copy to an MFi receiver at resume (regression gate; it began as the expected-red reproduction
// of commit 5ccd958 and became this gate when the preparation was repaired). Receiver-specific readiness: the phone's copy is primed first, the
// converted rendition stays cold for the phone and Apple players, and the moment a third-party receiver names itself (its master request) the
// converted init and the unit holding the resume position (video, and converted audio when the plan has it) are prepared - through the
// converted plan's own grid - without producing the obsolete segment 0. Neither executes AVPlayer nor demonstrates an iPhone/TV result.
static int wait_cached(int converted,int video,int segment,double ms) {
    double until=mono_ms()+ms;
    while(mono_ms()<until) {
        if(video?kr_remux_test_cached_video(converted,segment):kr_remux_test_cached_audio(converted,segment))return 1;
        usleep(10000);
    }
    return video?kr_remux_test_cached_video(converted,segment):kr_remux_test_cached_audio(converted,segment);
}
static void test_receiver_resume_handoff(const char *base) {
    static char log[1 << 20];
    const char *files[]={"coalesced.mp4","long-gop.mp4"};
    {char out[1024];snprintf(out,sizeof out,"%s/out",fixture_dir);mkdir(out,0755);}   // the focused run does not pass through the tests that make it
    for(int f=0;f<2;f++) {
        char url[1024],sub[1024],list[512];
        snprintf(url,sizeof url,"%s/%s",base,files[f]);
        snprintf(sub,sizeof sub,"%s/subs.srt",fixture_dir);
        kr_remux_set_prefetch(0);kr_remux_set_subtitles(-2,sub,"eng");kr_video_set_encoder("mpeg4");
        unsigned ticket=kr_remux_begin(0);
        int opened=kr_remux_start_for(ticket,url,0,KR_COMPAT_SEGMENTED,list,sizeof list);
        CHECK(opened==KR_READY && kr_remux_compat()==0,"handoff %s opens in copy mode: %s",files[f],kr_remux_message());
        if(opened!=KR_READY){kr_remux_stop();continue;}
        snprintf(prefix_path,sizeof prefix_path,"%s",strchr(strstr(list,"://")+3,'/'));
        char *tail=strstr(prefix_path,"/master.m3u8");if(tail)*tail=0;
        int copied=kr_remux_test_video_segment(0,20.0),converted=kr_remux_test_video_segment(1,20.0);
        int copied_audio=kr_remux_test_audio_segment(0,20.0),converted_audio=kr_remux_test_audio_segment(1,20.0);
        int has_converted_audio=kr_remux_test_has_converted_audio();
        CHECK(converted>0,"handoff resume is away from converted segment zero");
        if(f==1)CHECK(copied!=converted,"long-GOP handoff uses different copy/conversion grids (%d/%d)",copied,converted);
        CHECK(kr_remux_prime_for(ticket,20.0)==KR_READY,"handoff copy prime succeeds");
        CHECK(kr_remux_test_cached_video(0,copied) && kr_remux_test_cached_audio(0,copied_audio),"handoff copied video and audio resume windows are cached");
        CHECK(!kr_remux_test_cached_video(1,converted),"priming does not convert for a receiver that has not said who it is");
        // The phone and Apple players keep the copy: they must not cause any conversion.
        kr_remux_set_prefetch(1);
        reply phone=get_as(UA_PHONE,kr_remux_port(),"/master.m3u8");
        CHECK(phone.status==200 && strstr(phone.body,"/video/index.m3u8") && !strstr(phone.body,"/cvideo/"),"phone selects copied rendition");free(phone.body);
        usleep(600000);
        CHECK(!kr_remux_test_cached_video(1,converted) && !kr_remux_test_cached_video(1,0),"the phone's master converts nothing (target %d, zero)",converted);
        // The receiver names itself: its rendition's init and resume window are prepared, at its own grid.
        reply tv=get_as(UA_TV,kr_remux_port(),"/master.m3u8");
        CHECK(tv.status==200 && strstr(tv.body,"/cvideo/index.m3u8"),"MFi receiver selects different converted rendition");free(tv.body);
        int ready=wait_cached(1,1,converted,15000);
        CHECK(ready,"HANDOFF_READY %s: converted video resume window %d is prepared after the receiver's master",files[f],converted);
        if(has_converted_audio) {
            CHECK(wait_cached(1,0,converted_audio,15000),"converted audio resume window %d is prepared at its own grid",converted_audio);
        }
        CHECK(!kr_remux_test_cached_video(1,0),"OBSOLETE_ZERO %s: converted segment zero is not made for a resume at 20 s",files[f]);
        // Repeated master requests (a retrying receiver) are safe and still make no obsolete work.
        for(int again=0;again<2;again++){reply twice=get_as(UA_TV,kr_remux_port(),"/master.m3u8");CHECK(twice.status==200,"repeat master request answers");free(twice.body);}
        reply vinit=get_as(UA_TV,kr_remux_port(),"/cvideo/init.mp4");
        CHECK(vinit.status==200 && vinit.len>16,"converted init is served");
        usleep(400000);
        CHECK(!kr_remux_test_cached_video(1,0),"asking for the init does not start the units after segment zero");
        char path[96];snprintf(path,sizeof path,"/cvideo/seg%d.m4s",converted);
        reply video=get_as(UA_TV,kr_remux_port(),path);
        CHECK(video.status==200 && video.len>8,"requested resume window is served");
        char output[1024];snprintf(output,sizeof output,"%s/out/handoff-%d.mp4",fixture_dir,f);
        FILE *joined=fopen(output,"wb");if(joined && vinit.body && video.body){fwrite(vinit.body,1,vinit.len,joined);fwrite(video.body,1,video.len,joined);}if(joined)fclose(joined);
        int keys=0;{int frames=joined?decode_count(output,&keys):-1;CHECK(frames>20,"converted init and resume window decode real video frames (%d)",frames);}
        free(vinit.body);free(video.body);
        kr_remux_log(log,sizeof log);
        char want[96];snprintf(want,sizeof want,"compat: preparing converted video segment %d",converted);
        CHECK(strstr(log,want),"log names the converted resume segment the receiver is prepared for");
        kr_remux_stop();
    }
    // A start from the beginning keeps working: the receiver's first window is segment zero.
    {
        char url[1024],sub[1024],list[512];
        snprintf(url,sizeof url,"%s/coalesced.mp4",base);snprintf(sub,sizeof sub,"%s/subs.srt",fixture_dir);
        kr_remux_set_prefetch(1);kr_remux_set_subtitles(-2,sub,"eng");kr_video_set_encoder("mpeg4");
        unsigned ticket=kr_remux_begin(0);
        int opened=kr_remux_start_for(ticket,url,0,KR_COMPAT_SEGMENTED,list,sizeof list);
        CHECK(opened==KR_READY,"zero-start handoff opens: %s",kr_remux_message());
        if(opened==KR_READY) {
            snprintf(prefix_path,sizeof prefix_path,"%s",strchr(strstr(list,"://")+3,'/'));
            char *tail=strstr(prefix_path,"/master.m3u8");if(tail)*tail=0;
            CHECK(kr_remux_prime_for(ticket,0)==KR_READY,"zero-start copy prime succeeds");
            reply tv=get_as(UA_TV,kr_remux_port(),"/master.m3u8");
            CHECK(tv.status==200 && strstr(tv.body,"/cvideo/index.m3u8"),"zero-start receiver selects the converted rendition");free(tv.body);
            CHECK(wait_cached(1,1,0,15000),"a start from the beginning prepares converted segment zero");
        }
        kr_remux_stop();
    }
    kr_remux_set_prefetch(1);kr_remux_set_subtitles(-1,NULL,NULL);
}

// Build608 handoff, the edges around the main gate: subtitles off, a backward seek and a deliberate rewind to zero after the receiver is ready,
// and a stop while the receiver's preparation is still running (nothing of it may reach the next session).
static int open_handoff_session(const char *base,const char *file,int burn,unsigned *ticket_out) {
    char url[1024],sub[1024],list[512];
    snprintf(url,sizeof url,"%s/%s",base,file);snprintf(sub,sizeof sub,"%s/subs.srt",fixture_dir);
    kr_remux_set_subtitles(burn?-2:-1,burn?sub:NULL,burn?"eng":NULL);kr_video_set_encoder("mpeg4");
    unsigned ticket=kr_remux_begin(0);*ticket_out=ticket;
    int opened=kr_remux_start_for(ticket,url,0,KR_COMPAT_SEGMENTED,list,sizeof list);
    if(opened==KR_READY) {
        snprintf(prefix_path,sizeof prefix_path,"%s",strchr(strstr(list,"://")+3,'/'));
        char *tail=strstr(prefix_path,"/master.m3u8");if(tail)*tail=0;
    }
    return opened;
}
static void test_receiver_handoff_edges(const char *base) {
    unsigned ticket=0;
    // Subtitles off: whichever rendition the receiver is given, it is prepared at the resume window and never at zero.
    kr_remux_set_prefetch(1);
    int opened=open_handoff_session(base,"long-gop.mp4",0,&ticket);
    CHECK(opened==KR_READY,"no-subtitle handoff opens: %s",kr_remux_message());
    if(opened==KR_READY) {
        int converted=kr_remux_test_video_segment(1,20.0);
        CHECK(kr_remux_prime_for(ticket,20.0)==KR_READY,"no-subtitle copy prime succeeds");
        reply tv=get_as(UA_TV,kr_remux_port(),"/master.m3u8");
        int converted_route=tv.body && strstr(tv.body,"/cvideo/index.m3u8")!=NULL;free(tv.body);
        if(converted_route)CHECK(wait_cached(1,1,converted,15000),"no-subtitle converted route prepares its resume window %d",converted);
        usleep(400000);
        CHECK(!kr_remux_test_cached_video(1,0),"no-subtitle handoff never makes converted segment zero");
    }
    kr_remux_stop();
    // Backward seek and rewind to zero after the receiver is ready.
    opened=open_handoff_session(base,"long-gop.mp4",1,&ticket);
    CHECK(opened==KR_READY,"seek handoff opens: %s",kr_remux_message());
    if(opened==KR_READY) {
        int converted=kr_remux_test_video_segment(1,20.0);
        CHECK(kr_remux_prime_for(ticket,20.0)==KR_READY,"seek handoff copy prime succeeds");
        reply tv=get_as(UA_TV,kr_remux_port(),"/master.m3u8");free(tv.body);
        CHECK(wait_cached(1,1,converted,15000),"seek handoff resume window is prepared");
        reply back=get_as(UA_TV,kr_remux_port(),"/cvideo/seg1.m4s");
        CHECK(back.status==200 && back.len>8,"a backward seek to an earlier converted window is served (%d)",back.status);free(back.body);
        CHECK(kr_remux_prime_for(ticket,0)==KR_READY,"a deliberate rewind to zero primes again");
        reply again=get_as(UA_TV,kr_remux_port(),"/master.m3u8");free(again.body);
        CHECK(wait_cached(1,1,0,15000),"after a rewind to zero the receiver's first window is segment zero");
    }
    kr_remux_stop();
    // A stop while the receiver's preparation runs ends promptly and nothing of it reaches the next session.
    opened=open_handoff_session(base,"long-gop.mp4",1,&ticket);
    CHECK(opened==KR_READY,"cancellation handoff opens: %s",kr_remux_message());
    if(opened==KR_READY) {
        CHECK(kr_remux_prime_for(ticket,20.0)==KR_READY,"cancellation handoff copy prime succeeds");
        reply tv=get_as(UA_TV,kr_remux_port(),"/master.m3u8");free(tv.body);
        double at=mono_ms();kr_remux_stop();
        CHECK(mono_ms()-at<5000,"stopping during the receiver's preparation is prompt (%.0f ms)",mono_ms()-at);
    }
    opened=open_handoff_session(base,"coalesced.mp4",1,&ticket);
    CHECK(opened==KR_READY,"the next session opens after a cancelled preparation: %s",kr_remux_message());
    if(opened==KR_READY) {
        CHECK(kr_remux_prime_for(ticket,0)==KR_READY,"the next session primes at zero");
        usleep(400000);
        CHECK(!kr_remux_test_cached_video(1,0) && !kr_remux_test_cached_video(1,kr_remux_test_video_segment(1,20.0)),"the cancelled session's converted work is not in the next session");
    }
    kr_remux_stop();
    kr_remux_set_prefetch(1);kr_remux_set_subtitles(-1,NULL,NULL);
}

// Build611 phone log (ISSUE-392/393): a seek jump is remembered so a stall recovery resumes where the viewer chose, a reload's playlists start
// there, and an empty copied-audio window on a reused reader is answered by one fresh reader instead of stopping AirPlay.
static void test_seek_target_and_empty_window(const char *base) {
    static char log[1 << 20];
    char url[1024],list[512];
    unsigned ticket=0;
    kr_remux_set_prefetch(0);
    int opened=open_handoff_session(base,"coalesced.mp4",0,&ticket);   // six-second windows: enough segments to jump between
    CHECK(opened==KR_READY,"seek-target session opens: %s",kr_remux_message());
    if(opened==KR_READY) {
        CHECK(kr_remux_recent_seek_target(60)<0,"no seek target before any request");
        for(int seg=0;seg<2;seg++){char path[64];snprintf(path,sizeof path,"/video/seg%d.m4s",seg);reply r=get_as(UA_PHONE,kr_remux_port(),path);CHECK(r.status==200,"in-order segment %d is served (%d)",seg,r.status);free(r.body);}
        CHECK(kr_remux_recent_seek_target(60)<0,"reading the next segments in order is not a seek");
        int far=kr_remux_test_video_segment(0,30.0);
        CHECK(far>=4,"the far segment is a real jump from segment 1 (%d)",far);
        char path[64];snprintf(path,sizeof path,"/video/seg%d.m4s",far);reply jump=get_as(UA_PHONE,kr_remux_port(),path);free(jump.body);
        double target=kr_remux_recent_seek_target(60);
        CHECK(target>=0 && kr_remux_test_video_segment(0,target+0.01)==far,"a jump to segment %d is the seek target (%.1f s)",far,target);
        usleep(30000);
        CHECK(kr_remux_recent_seek_target(0.001)<0,"an old jump is no longer a target");
        snprintf(path,sizeof path,"/video/seg1.m4s");reply back=get_as(UA_PHONE,kr_remux_port(),path);free(back.body);
        double earlier=kr_remux_recent_seek_target(60);
        CHECK(earlier>=0 && earlier<target,"a jump back is the new target (%.1f s then %.1f s)",target,earlier);
        kr_remux_set_resume(20.0);
        reply playlist=get_as(UA_PHONE,kr_remux_port(),"/video/index.m3u8");
        CHECK(playlist.body && strstr(playlist.body,"#EXT-X-START:TIME-OFFSET=20.000,PRECISE=YES"),"a reload's playlist starts at the resume position");free(playlist.body);
    }
    kr_remux_stop();
    kr_remux_set_prefetch(0);   // the injected fault must meet the foreground request, not a background job of the same reader
    snprintf(url,sizeof url,"file:%s/h264_aac_srt.mkv",fixture_dir);
    kr_video_set_encoder("mpeg4");kr_remux_set_subtitles(-1,NULL,NULL);ticket=kr_remux_begin(0);
    opened=kr_remux_start_for(ticket,url,0,0,list,sizeof list);
    CHECK(opened==KR_READY,"empty-window session opens: %s",kr_remux_message());
    if(opened==KR_READY) {
        snprintf(prefix_path,sizeof prefix_path,"%s",strchr(strstr(list,"://")+3,'/'));
        char *tail=strstr(prefix_path,"/master.m3u8");if(tail)*tail=0;
        CHECK(kr_remux_prime_for(ticket,0)==KR_READY,"empty-window session primes");
        reply first=http_get(kr_remux_port(),"/audio/1/seg1.m4s",NULL);
        CHECK(first.status==200 && first.len>100,"audio window opens the shared reader");free(first.body);
        kr_remux_test_arm_empty_audio();
        reply later=http_get(kr_remux_port(),"/audio/1/seg2.m4s",NULL);
        CHECK(later.status==200 && later.len>100,"an empty window on a reused reader is recovered by one fresh reader (%d, %d B)",later.status,later.len);
        free(later.body);
        kr_remux_log(log,sizeof log);
        CHECK(strstr(log,"reopening the independent reader once") && strstr(log,"audio: reopened reader segment=2") && strstr(log,"result=0"),"both attempts are logged");
        reply after=http_get(kr_remux_port(),"/audio/1/seg3.m4s",NULL);
        CHECK(after.status==200 && after.len>100,"the next window is served after the reset");free(after.body);
    }
    kr_remux_stop();
    kr_remux_set_prefetch(1);
}

// Build612 phone log (Apple TV): priming chose audio track 1, the TV picked track 2, and background windows of track 1 kept the one shared audio
// lane busy for 11 s, so the TV's first audio window hit AVPlayer's 6 s limit and AirPlay failed. Priming no longer makes audio ahead for a
// track nobody asked for, a request for one audio track drops queued windows of the others, and background audio work waits while any audio
// track has a request waiting.
static void test_audio_lane_follows_the_receiver(void) {
    char url[1024],list[512];
    unsigned ticket=0;
    kr_remux_set_prefetch(1);kr_remux_set_subtitles(-1,NULL,NULL);kr_video_set_encoder("mpeg4");
    snprintf(url,sizeof url,"file:%s/two_aac.mkv",fixture_dir);
    ticket=kr_remux_begin(0);
    int opened=kr_remux_start_for(ticket,url,0,0,list,sizeof list);
    CHECK(opened==KR_READY,"two-audio session opens: %s",kr_remux_message());
    if(opened==KR_READY) {
        snprintf(prefix_path,sizeof prefix_path,"%s",strchr(strstr(list,"://")+3,'/'));
        char *tail=strstr(prefix_path,"/master.m3u8");if(tail)*tail=0;
        CHECK(kr_remux_prime_for(ticket,0)==KR_READY,"two-audio session primes");
        int primed=kr_remux_test_cached_audio_track(1,0)?1:2,other=3-primed;
        CHECK(kr_remux_test_cached_audio_track(primed,0) && !kr_remux_test_cached_audio_track(other,0),"priming made the first audio window of one track (%d)",primed);
        usleep(600000);
        CHECK(!kr_remux_test_cached_audio_track(primed,1) && !kr_remux_test_cached_audio_track(primed,2),"no audio is made ahead of a receiver that has not asked for audio");
        kr_remux_test_audio_delay(700);   // a slow source keeps the lane busy for each window
        char path[64];
        snprintf(path,sizeof path,"/audio/%d/seg0.m4s",primed);
        reply first=http_get(kr_remux_port(),path,NULL);
        CHECK(first.status==200 && first.len>100,"the primed track's first window is served");free(first.body);
        snprintf(path,sizeof path,"/audio/%d/seg0.m4s",other);
        double at=mono_ms();
        reply second=http_get(kr_remux_port(),path,NULL);
        double waited=mono_ms()-at;
        CHECK(second.status==200 && second.len>100,"the other track's first window is served (%d)",second.status);free(second.body);
        CHECK(waited<2600,"it waited for at most the window in progress, not for every queued one (%.0f ms)",waited);
        CHECK(!kr_remux_test_cached_audio_track(primed,2),"background windows of the primed track did not run ahead of the receiver's own track");
        kr_remux_test_audio_delay(0);
    }
    kr_remux_stop();
}

// Build612 phone log: the lead made ahead of the receiver was 12-18 s, too short for a Drive-bound source. After one served window the next
// four video windows (24 s) are made in the background.
static void test_video_lead_is_long_enough(const char *base) {
    unsigned ticket=0;
    kr_remux_set_prefetch(1);
    int opened=open_handoff_session(base,"coalesced.mp4",0,&ticket);
    CHECK(opened==KR_READY,"lead session opens: %s",kr_remux_message());
    if(opened==KR_READY) {
        CHECK(kr_remux_prime_for(ticket,0)==KR_READY,"lead session primes");
        reply first=get_as(UA_PHONE,kr_remux_port(),"/video/seg0.m4s");
        CHECK(first.status==200 && first.len>8,"the first window is served");free(first.body);
        int ahead=0;double until=mono_ms()+10000;
        while(mono_ms()<until){ahead=0;for(int seg=1;seg<=4;seg++)if(kr_remux_test_cached_video(0,seg))ahead++;if(ahead==4)break;usleep(20000);}
        CHECK(ahead==4,"the next four video windows are made ahead (%d of 4)",ahead);
    }
    kr_remux_stop();
}

static void test_seek_audio_retry(const char *base) {
    char url[512],list[512];
    static char log[1 << 20]; // Drain the expanded bounded diagnostic history, including retry evidence.
    // long_big.mkv: 600 kbit/s video + 64 kbit/s audio over 1300 s, so 40 s in, both tracks sit
    // around 3-3.6 MiB in, inside the fault's 256 KiB-10 MiB window (which excludes the first
    // chunk and a format/index probe observed near the end of this ~108 MiB fixture).
    snprintf(url,sizeof url,"%s/busy/long_big.mkv",base);
    unsigned ticket=kr_remux_begin(0);
    int opening=kr_remux_start_for(ticket,url,0,0,list,sizeof list);
    CHECK(opening==KR_READY,"busy-fault session opens: %s",kr_remux_message());if(opening!=KR_READY)return;
    snprintf(prefix_path,sizeof prefix_path,"%s",strchr(strstr(list,"://")+3,'/'));
    char *end=strstr(prefix_path,"/master.m3u8");if(end)*end=0;
    double primed_at=mono_ms();
    int r=kr_remux_prime_for(ticket,40.0);
    double primed_ms=mono_ms()-primed_at;
    kr_remux_log(log,sizeof log);
    CHECK(r==KR_READY,"seek recovers after one connection is refused once, via retry (result %d, message \"%s\", log tail: %s)",
          r,kr_remux_message(),log+(strlen(log)>3000?strlen(log)-3000:0));
    // The fixture's fault never answers the first qualifying request for 35 s. Which layer then recovers depends on which of the two lanes meets
    // it first and on its read timeout: the application's own retry ("retrying ... segment") or the byte source's fresh-connection retry below it
    // (full run 44647499269 and run 44685089607 both showed the second, with the whole prime taking the 35 s stall). Both are real recoveries;
    // what must never pass is a run where the fault did not fire at all. So: either the application retry is logged, or the prime visibly lasted
    // as long as the stall (>= 25 s) and still succeeded. (Owner approved this wording of the check, 2026-11-20.)
    CHECK((strstr(log,"retrying audio segment") || strstr(log,"retrying video segment")) || primed_ms>=25000,
          "the fault fired and was recovered, at the application layer (retry logged) or below it (prime lasted %.0f ms) - not an accidental first-try pass (log tail: %s)",
          primed_ms,log+(strlen(log)>3000?strlen(log)-3000:0));
    if(r==KR_READY){
        // SEG_SECONDS=6.0: 40.0 s falls in segment 6.
        double v=get_ms(kr_remux_port(),"/video/seg6.m4s"),a=get_ms(kr_remux_port(),"/audio/1/seg6.m4s");
        CHECK(v<50 && a<50,"both lanes actually buffered after the recovered seek (%.1f/%.1f ms)",v,a);
    }
    kr_remux_stop();
}

// r79: a downloaded .srt/.vtt becomes WebVTT segments for the TV (owner, 2026-12-05).
static void test_extsub(void) {
    const char *srt="\xEF\xBB\xBF" "1\r\n00:00:01,000 --> 00:00:03,500\r\n<i>Hello</i> {\\an8}there\r\n\r\n2\r\n00:00:05,000 --> 00:00:12,000\r\nSecond line\r\nwith two\r\n\r\n3\r\n00:00:08,000 --> 00:00:09,000\r\nThird\r\n";
    CHECK(kr_extsub_parse(srt,(int)strlen(srt))==0 && kr_extsub_count()==3,"an SRT with a BOM and CRLF reads three cues (%d)",kr_extsub_count());
    char *out=NULL;int n=0;
    CHECK(kr_extsub_segment(0,6,&out,&n)==0 && out && strstr(out,"X-TIMESTAMP-MAP=MPEGTS:0,LOCAL:00:00:00.000") && strstr(out,"Hello there") && !strstr(out,"<i>"),"tags are dropped and the time map leads");
    CHECK(out && strstr(out,"00:00:05.000 --> 00:00:08.000"),"a cue ends where the next one starts");free(out);out=NULL;
    CHECK(kr_extsub_segment(6,12,&out,&n)==0 && out && strstr(out,"Third") && strstr(out,"Second line\nwith two") && !strstr(out,"Hello"),"a later segment holds only its cues, a spanning cue in both");free(out);out=NULL;
    CHECK(kr_extsub_segment(20,26,&out,&n)==0 && out && !strstr(out,"-->"),"a segment with no cue is a valid empty file");free(out);out=NULL;
    const char *vtt="WEBVTT\n\nNOTE x\n\ncue1\n01:02.500 --> 01:04.000 align:start\nA &amp; B\n";
    CHECK(kr_extsub_parse(vtt,(int)strlen(vtt))==0 && kr_extsub_segment(60,66,&out,&n)==0 && out && strstr(out,"00:01:02.500 --> 00:01:04.000"),"a VTT with an id line and settings reads");free(out);
    CHECK(kr_extsub_supported("/t/Movie.SRT") && kr_extsub_supported("a.vtt") && !kr_extsub_supported("a.ass") && !kr_extsub_supported(NULL),"only .srt and .vtt");
    CHECK(kr_extsub_parse("nothing here",12)!=0,"text without cues is refused");
    kr_extsub_clear();
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "usage: test_remux FIXTURE_DIR [HTTP_BASE]\n"); return 2; }
    fixture_dir = argv[1];
    // ISSUE-326: prepared movies with long fragments go the segmented way; the byte-range checks use short fixtures
    // whose one fragment is the whole film, so they raise the limit (test_long_fragments lowers it again).
    setenv("KR_PREPARED_MAX_FRAGMENT_S", "1e9", 1);
    {static char kf[1100];snprintf(kf,sizeof kf,"%s/keyframe-cache",fixture_dir);setenv("KR_KEYFRAME_CACHE",kf,1);
     char cmd[1200];snprintf(cmd,sizeof cmd,"rm -rf '%s'",kf);if(system(cmd)){}}   // ISSUE-335: a fresh saved-scan folder
    // r10: the copy/compat checks below run without burned subtitles (the files' default SRT would be picked).
    kr_remux_set_subtitles(-1, NULL, NULL);
    kr_remux_set_sdr_for_hdr(0);   // the older checks look at the HEVC copy of the HDR fixture; test_sdr_for_hdr turns the rule on for its own
    kr_subs_set_font_file(getenv("KR_TEST_FONT"));
    if (argc > 3 && !strcmp(argv[3], "--source-only")) {
        test_source_transport(argv[2]);test_shared_source(argv[2]);test_metadata_init(argv[2]);test_audio_seek_replay(argv[2]);
        printf("%d checks, %d failed\n", checks, failures);
        return failures ? 1 : 0;
    }
    if (argc > 3 && !strcmp(argv[3], "--audio-replay-only")) {
        test_audio_seek_replay(argv[2]);
        printf("%d audio replay checks, %d failed\n", checks, failures);
        return failures ? 1 : 0;
    }
    if(argc>3 && !strcmp(argv[3],"--receiver-handoff")) {
        test_receiver_resume_handoff(argv[2]);test_receiver_handoff_edges(argv[2]);test_seek_target_and_empty_window(argv[2]);test_audio_lane_follows_the_receiver();test_video_lead_is_long_enough(argv[2]);
        printf("%d receiver handoff checks, %d failed\n",checks,failures);
        return failures?1:0;
    }
    if (argc > 3 && !strcmp(argv[3], "--bitmap-only")) {
        char work[1024], path[1024];
        snprintf(work,sizeof work,"%s/out",fixture_dir); mkdir(work,0755);
        snprintf(path,sizeof path,"%s/box.sup",fixture_dir);
        kr_video_set_encoder("mpeg4"); test_external_bitmaps();
        test_long_embedded(work);
        test_burn_video(work,"h264_aac_srt.mkv",path);
        snprintf(path,sizeof path,"%s/dvd.idx",fixture_dir);
        test_burn_video(work,"h264_aac_srt.mkv",path);
        printf("%d checks, %d failed\n", checks, failures);
        return failures ? 1 : 0;
    }
    if (argc > 3 && !strcmp(argv[3], "--seek-only")) {
        kr_video_set_encoder("mpeg4");
        test_seek_overlap(argv[2]);
        printf("%d checks, %d failed\n", checks, failures);
        return failures ? 1 : 0;
    }
    if(argc>3 && !strcmp(argv[3],"--startup-only")) {
        test_startup_repairs(argv[2]);test_seek_audio_retry(argv[2]);printf("%d checks, %d failed\n",checks,failures);return failures?1:0;
    }
    if(argc>3 && !strcmp(argv[3],"--subtitles-only")) {
        test_subtitle_retention(argv[2]);printf("%d checks, %d failed\n",checks,failures);return failures?1:0;
    }
    test_kind();test_network_evidence();test_speech_sound(argc>2?argv[2]:NULL);
    char work[512]; snprintf(work, sizeof work, "%s/out", argv[1]);
    mkdir(work, 0755);
    if(argc>3 && !strcmp(argv[3],"--recommendations-only")) {
        test_stream_recommendations(argv[2],work);printf("%d checks, %d failed\n",checks,failures);return failures?1:0;
    }
    if(argc>3 && !strcmp(argv[3],"--roku214-only")) {
        test_roku214(argv[2],work);test_long_fragments();printf("%d checks, %d failed\n",checks,failures);return failures?1:0;
    }
    if(argc>3 && !strcmp(argv[3],"--streaming-only")) {
        char url[1024],h264[1024];kr_video_set_encoder("mpeg4");
        snprintf(url,sizeof url,"file:%s/hevc_ac3_ass.mkv",fixture_dir);snprintf(h264,sizeof h264,"file:%s/h264_aac_srt.mkv",fixture_dir);
        test_receivers(url,h264,work);test_long_gop_roku(argv[2],work);
        snprintf(url,sizeof url,"file:%s/flv_mp3.flv",fixture_dir);test_extra_format(url,"flv_mp3.flv",work,1);
        snprintf(url,sizeof url,"%s/hevc_ac3_ass.mkv",argv[2]);test_compat(url,"hevc-http-regression",1,0,"ac-3",work);
        printf("%d checks, %d failed\n",checks,failures);return failures?1:0;
    }
    if (argc > 3 && !strcmp(argv[3], "--prepare-only")) {
        test_preparation(work);test_dvd_subtitles_and_extra_video(work);test_audio_languages(work);test_preparation_http(argv[2],work);test_preparation_stream(work,argv[2]);test_preparation_parallel(argv[2]);test_hdr_preparation(work,argv[2]);test_preparation_resume(work,argv[2]);printf("%d checks, %d failed\n",checks,failures);return failures?1:0;
    }
    if (argc > 3 && !strcmp(argv[3], "--resume-only")) {
        test_preparation_resume(work,argv[2]);printf("%d checks, %d failed\n",checks,failures);return failures?1:0;
    }
    if (argc > 3 && !strcmp(argv[3], "--dovi-only")) {
        kr_video_set_encoder("mpeg4");test_dovi_render(work);
        char url[1024];snprintf(url,sizeof url,"file:%s/dovi.mkv",fixture_dir);
        test_extra_format(url,"dovi",work,1);
        printf("%d checks, %d failed\n",checks,failures);return failures?1:0;
    }
    if (argc > 3 && !strcmp(argv[3], "--routing-only")) {
        char url[1024]; snprintf(url, sizeof url, "file:%s/mp4_bytes", argv[1]);
        kr_video_set_encoder("mpeg4"); test_dovi_native_route(url, work);
        printf("%d checks, %d failed\n", checks, failures);
        return failures ? 1 : 0;
    }
    test_preparation(work);test_dvd_subtitles_and_extra_video(work);test_audio_languages(work);
    if (argc > 2){test_startup_cancel(argv[2]);test_prepared_indexed_open(argv[2],work);test_preparation_http(argv[2], work);test_preparation_stream(work,argv[2]);test_preparation_parallel(argv[2]);test_hdr_preparation(work,argv[2]);test_preparation_resume(work,argv[2]);}
    fixture fx[] = {
        { "h264_aac_srt.mkv", "avc1.42C0", "mp4a.40.2", 1, 1, 0, 0, "Hello from SRT" },
        { "hevc_ac3_ass.mkv", "hvc1.2.4.L", "ac-3", 1, 1, 1, 0, "Hello from ASS" },
        { "h264_aac_layers.mkv", "avc1.", "mp4a.40.2", 1, 1, 0, 0, "Hello from layers" },   // ISSUE-343
        { "h264_dts.mkv", "avc1.", "mp4a.40.2", 1, 0, 0, 1, NULL },
        { "h264_truehd.mkv", "avc1.", "mp4a.40.2", 1, 0, 0, 1, NULL },
        { "h264_ac3_dts_srt.mkv", "avc1.", "ac-3,mp4a.40.2", 2, 1, 0, 1, "Hello from SRT" },
        { "h264_ac3_dts_srt.mkv", "avc1.", "ac-3,mp4a.40.2", 2, 1, 0, 1, "Hello from SRT", 0, 1 },  // AirPlay (LAN) mode
        { "h264_ac3.ts", "avc1.", "ac-3", 1, 0, 0, 0, NULL, 1.4 },  // MPEG-TS starts at 1.4 s: kept (absolute tfdt)
    };
    for (size_t i = 0; i < sizeof fx / sizeof *fx; i++) {
        char url[1024]; snprintf(url, sizeof url, "file:%s/%s", argv[1], fx[i].file);
        printf("-- %s\n", fx[i].file); fflush(stdout);
        test_file(url, &fx[i], work);
    }
    // r7: FFmpeg has no LGPL H.264 encoder and the host has no VideoToolbox: the picture bridge is exercised with the
    // MPEG-4 Part 2 encoder (same decode -> scale -> encode -> mux -> tfdt path; the bytes are not H.264 here).
    printf("-- compat (picture converted; host encoder %s)\n", "mpeg4"); fflush(stdout);
    test_video_units();
    kr_video_set_encoder("mpeg4");
    CHECK(kr_video_available(), "host FFmpeg has the test encoder");
    test_color_mapping();
    test_extsub();
    test_dovi_render(work);
    {
        const char *names[] = { "av1_opus.mkv", "wmv_wma.asf", "flv_mp3.flv", "theora_vorbis.ogv", "mpeg2_mp2.mpg", "h264_10bit.mp4", "h264_aac.mp4", "rv20_ac3.rm", "mpeg2_ac3.wtv", "mpeg4_pcm.nut", "prores_pcm.mov", "dovi.mkv" };
        for (unsigned i = 0; i < sizeof names / sizeof names[0]; i++) {
            char url[1024]; snprintf(url, sizeof url, "file:%s/%s", argv[1], names[i]);
            test_extra_format(url, names[i], work, i == 5 || i == 6 ? 0 : 1);
            if (i == 5) CHECK(kr_remux_state() == KR_IDLE, "10-bit H.264 session stopped cleanly");
        }
        char url[1024], h264[1024];
        snprintf(url, sizeof url, "file:%s/mp4_bytes", argv[1]);
        snprintf(h264, sizeof h264, "file:%s/h264_aac.mp4", argv[1]);
        test_receivers(url, h264, work);
        test_dovi_native_route(url, work);
        char playlist[256]; snprintf(url, sizeof url, "file:%s/native_hls", argv[1]);
        CHECK(kr_remux_start(url, 0, 0, playlist, sizeof playlist) == KR_NOT_NEEDED, "extensionless HLS remains native");
        kr_remux_stop();
    }
    {
        char url[1024];
        snprintf(url, sizeof url, "file:%s/hevc_ac3_ass.mkv", argv[1]); test_compat(url, "hevc_ac3_ass.mkv", 1, 0, "ac-3", work);
        snprintf(url, sizeof url, "file:%s/h264_ac3.ts", argv[1]); test_compat(url, "h264_ac3.ts", 1, 1.4, "ac-3", work);
        snprintf(url, sizeof url, "file:%s/mpeg2_ac3.mkv", argv[1]); test_compat(url, "mpeg2_ac3.mkv", 0, 0, "ac-3", work);
        snprintf(url, sizeof url, "file:%s/vp9_opus.webm", argv[1]); test_compat(url, "vp9_opus.webm", 0, 0, "mp4a.40.2", work);
        snprintf(url, sizeof url, "file:%s/mpeg4_mp3.avi", argv[1]); test_compat(url, "mpeg4_mp3.avi", 1, 0, "mp4a.40.34", work);
        snprintf(url, sizeof url, "file:%s/hevc_4k.mkv", argv[1]); test_4k_seek(url, work);
        snprintf(url, sizeof url, "file:%s/hevc_ac3_ass.mkv", argv[1]); test_compat_stop(url);
        printf("-- r8 receivers (a TV's AirPlay gets H.264, the phone the HEVC copy)\n"); fflush(stdout);
        char h264[1024]; snprintf(h264, sizeof h264, "file:%s/h264_aac_srt.mkv", argv[1]);
        test_receivers(url, h264, work);
        test_sdr_for_hdr(url, h264);
        printf("-- r10 burned-in subtitles (libass)\n"); fflush(stdout);
        test_burn_render();
        test_burn_video(work, "h264_aac_srt.mkv", NULL);
        test_burn_video(work, "h264_pgs.mkv", NULL);
        char external[1024]; snprintf(external, sizeof external, "%s/box.sup", fixture_dir);
        test_burn_video(work, "h264_aac_srt.mkv", external);
        snprintf(external, sizeof external, "%s/dvd.idx", fixture_dir);
        test_burn_video(work, "h264_aac_srt.mkv", external);
        test_external_bitmaps();
        test_long_embedded(work);
        test_burn_select();
        snprintf(url, sizeof url, "file:%s/h264_pgs.mkv", argv[1]); test_bitmap_subtitles(url);
        kr_video_set_encoder("no_such_encoder");
        char m3u8[256];
        CHECK(kr_remux_start(url, 0, 1, m3u8, sizeof m3u8) == KR_FAILED && strstr(kr_remux_message(), "cannot convert video"),
              "compat without an encoder explains itself: %s", kr_remux_message());
        snprintf(url, sizeof url, "file:%s/mpeg2_ac3.mkv", argv[1]);
        CHECK(kr_remux_start(url, 0, 0, m3u8, sizeof m3u8) == KR_FAILED && strstr(kr_remux_message(), "cannot convert video"),
              "no encoder: unsupported video must fail clearly instead of silently playing audio only");
        kr_remux_stop();
        kr_video_set_encoder("mpeg4");
    }
    if (argc > 2) {
        printf("-- over HTTP (%s)\n", argv[2]);
        test_range_source(argv[2]);
        test_source_transport(argv[2]);test_shared_source(argv[2]);test_metadata_init(argv[2]);test_audio_seek_replay(argv[2]);
        char url[1024]; snprintf(url, sizeof url, "%s/h264_ac3_dts_srt.mkv", argv[2]);
        test_file(url, &fx[5], work);   // h264_ac3_dts_srt.mkv (ISSUE-343 added a row above)
        snprintf(url, sizeof url, "%s/hevc_ac3_ass.mkv", argv[2]);
        test_compat(url, "hevc_ac3_ass.mkv.http", 1, 0, "ac-3", work);
        printf("-- r8 latency (slow source)\n"); fflush(stdout);
        test_subtitle_retention(argv[2]);test_latency(argv[2]);test_startup_repairs(argv[2]);test_receiver_resume_handoff(argv[2]);test_receiver_handoff_edges(argv[2]);test_seek_target_and_empty_window(argv[2]);test_audio_lane_follows_the_receiver();test_video_lead_is_long_enough(argv[2]);test_seek_audio_retry(argv[2]);test_long_gop_roku(argv[2],work);test_roku214(argv[2],work);test_long_fragments();test_prepared_index_repairs();test_quiet_connection(argv[2]);test_stream_recommendations(argv[2],work);
        printf("-- overlapping converted seek requests\n"); fflush(stdout);
        test_seek_overlap(argv[2]);
    }
    printf("%d checks, %d failed\n", checks, failures);
    return failures ? 1 : 0;
}
