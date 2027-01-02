#!/usr/bin/env bash
# Builds KodiAirPlay.framework: Apple's AirPlay route button (AVRoutePickerView) placed over Kodi's top-right corner.
# Kodi's skin cannot draw a native control, so the setup add-on loads this library with ctypes and calls
# kodi_airplay_show(1/0) during playback, kodi_airplay_open() from the iPhone menu, and kodi_airplay_play(url,
# title) to hand a stream to Apple's player for real AirPlay video (MP4/HLS). Needs macOS with Xcode.
# r3: kodi_airplay_state() says whether Apple's player could open the stream (Python falls back to Screen Mirroring
# and resumes Kodi when it could not), kodi_airplay_close() dismisses it, and kodi_background_keep(1/0) keeps Kodi
# running after it leaves the screen while a download or upload has work (silence mixed with other apps' sound).
# r4: Apple's player never turns the phone and Kodi rebuilds its screen when it closes (half-drawn Kodi after AirPlay).
# r5: MKV / AVI / WebM / MPEG-TS over AirPlay. kodi_airplay_play() sends those through the remuxer in remux/ (GMPlayer
# core + Kodi iOS code, FFmpeg 8.1.1 LGPL linked statically, its symbols kept private): an HLS server on the phone's
# Wi-Fi address that the Apple TV reads, video copied, DTS/TrueHD/FLAC/Opus/Vorbis re-encoded to AAC. MP4/MOV/HLS keep
# the direct path. kodi_airplay_message() gives the reason when it cannot play, for the screen. Licences in
# remux/THIRD-PARTY-NOTICES (also inside the framework).
# r6: kodi_airplay_log(buf, len) hands Python what happened for kodi.log: the variant line (CODECS, RESOLUTION,
# VIDEO-RANGE), the receiver's User-Agent, every request (path, status, bytes, ms), remux errors, and Apple's player
# events (ready, failed, its error log, presentation size, external playback). HEVC CODECS carry the stream's real
# constraint bytes (was a fixed B0). An AirPlay TV that takes the audio segments but never a video one (owner
# build-133: TCL Roku TV, HEVC file, sound with a music note) gets "No picture on the TV" with the way out.
# r7: a picture for those TVs. When the TV takes audio segments but no video ones, the stream restarts once in compat
# mode at the same position (kr_remux_start(..., compat=1): the remuxer decodes the video, VideoToolbox when it can,
# and re-encodes it to H.264 High 8-bit SDR at most 1080p with Apple's hardware encoder; CODECS avc1.640028), with
# "Converting the picture for this TV..." on the phone meanwhile; "No picture on the TV" only if that fails too. Files
# whose video AirPlay cannot carry at all (VP9, MPEG-2) convert from the start. Costs battery and warmth (a hardware
# decode + encode while playing; nothing runs once the player closes). HDR is not tone mapped (looks washed out).
# FFmpeg gains video decoders, libswscale and VideoToolbox (LGPL kept), linked with VideoToolbox, CoreMedia, CoreVideo.
# r8: owner build-136, TCL Roku TV: the TV fetched the master itself, read the HEVC init, hung up on the segments and
# AirPlay switched off within ~10 s, so r7's 30 s sound-only check never fired. The remuxer now tells receivers apart
# by User-Agent: a third-party AirPlay TV ("MFi_AirPlay_Device") gets the picture converted to H.264 from its first
# request while the phone and an Apple TV keep the copy (same segment grid). Fallback here: external playback ending
# within 20 s with no video segment served to the TV restarts once in compat mode. Segments come faster: inits and
# recent segments cached, the next two made ahead in the background, audio and video made at the same time (each on
# its own connection). Apple's player holder follows the screen (any orientation but upside down, relaid out on every
# size change) instead of the orientation Kodi had when it opened (controls laid out landscape on a portrait screen).
# r9: owner build-138, TCL Roku TV played the H.264 picture but slowly (a converted 6-s segment of a 4K 10-bit HEVC
# source took 5-9 s), stalled after skips and showed no subtitles. VideoToolbox-decoded frames now stay on the GPU
# (VTPixelTransferSession scales 4K P010 to 1080p NV12 into the encoder's own buffers, iOS 16+; threaded libswscale
# otherwise), the TV's first converted segment starts with its master request, a conversion far from a new request
# is cancelled, a dead source connection gives up in seconds and reopens at the offset, subtitles read 10 s back on
# the idle session demuxer instead of 30 s on the audio one, and failed requests carry their reason in kodi.log.
# r10: subtitles on the TV. Third-party AirPlay TVs ignore the master's WebVTT rendition, so the converted picture
# carries them burned in: kodi_airplay_subtitles(ordinal, file, lang) takes Kodi's current subtitle before
# kodi_airplay_play (Kodi's subtitle stream number, -1 off, -2 the file's forced/default; an external .srt/.vtt/.ass
# file such as a4kSubtitles' download), the remuxer draws it into each converted frame with libass (ISC; FreeType FTL,
# FriBidi LGPL-2.1+, HarfBuzz MIT, linked statically, built by build-libass.sh; fonts from iOS through CoreText) on
# the same segment grid, and a third-party TV gets the converted picture even for H.264 sources when subtitles are
# on. FFmpeg's own libass filter is not used (FFmpeg stays LGPL without external libraries).
# r11: audio never waits. r10 read WebVTT cue files on the audio demuxer's lock (5-13 s each on a 4K Drive source) and
# a TV hung up on an audio segment after 5.5 s. Subtitles now have their own connection and lock and answer an empty
# cue file within ~1.5 s when busy; a client whose picture has them burned in gets no SUBTITLES group at all. Audio
# is made 6 segments ahead, video 3 (three background workers), and kodi.log names the conversion path per session
# (GPU transfer or libswscale) with each slow segment's share of realtime. The output stays at most 1080p: the cost
# is decoding the 4K source, which a smaller output does not reduce.
# r14: one-file preparation reads its source from the phone's loopback (http://127.0.0.1, the setup add-on streaming
# the Drive file) instead of a downloaded copy, so a movie needs its prepared size on the phone, not twice that
# (owner, build 157). Loopback only; kodi_airplay_prepare_streams() tells the add-on this build can do it.
# r41 (ISSUE-138, Roku): kodi_airplay_serve_segmented (export 29) gives a Roku's own player (Media Assistant) a
# prepared movie remuxed (picture copied, 6-s segments, audio apart) instead of the muxed byte-range playlist; the
# start of a prepared file is read ahead into the cache (and kept there) as soon as its playlists exist; a TV's AirPlay
# that turns the prepared playlist down before any fragment gets the converted stream once.
# r48 (DEC-039/DEC-040): AI upscaled copies. kodi_airplay_prepare_upscale(box_w, box_h, engine, kbps) makes the next
# preparation an HEVC copy at a larger size: each picture goes through Apple's super resolution (VTFrameProcessor with
# VTSuperResolutionScalerConfiguration / VTLowLatencySuperResolutionScalerConfiguration, iOS 26+, remux/src/kr_upscale.m)
# and is fitted to the box on the GPU; audio and subtitles as preparation keeps them. kodi_airplay_upscale_support()
# and kodi_airplay_upscale_model() say what this phone can do and fetch the model; kodi_device_state() gives battery,
# charging, thermal state and Low Power Mode for the measurement build and "only while charging". Built with the
# iOS 26 SDK (Xcode 26); the classes are weak-linked, so older iOS reports "not available" and runs as before.
# r51: the background silent audio is tried again every 10 s while work waits after iOS interrupted it (iOS often never
# says the interruption ended; build-317 log: 62 min of throttled copies).
# r52: no compat restart while the TV still waits for a video segment (a slow source, not a codec; build-319 log).
# r57 (ISSUE-278, owner's build-430 log: Naruto S1 E1, a prepared H.264 file; the Roku took the sound only and Apple's
# player stopped "Cannot Complete Action" 1.5 s in): a prepared file the TV turns down restarts once, also when the
# picture is already H.264; an H.264 picture is kept as it is in 6-s segments (KR_COMPAT_SEGMENTED), not converted.
# r73/r74 (owner, 2026-11-23/24: "the photo doesn't match where the film is going ... the frame must load within 3 seconds"): the seek bar's preview strip,
# 0.jpg ... 100.jpg, the keyframe at or before each whole percent of the video (software decode of one keyframe per picture over the remuxer's own HTTP Range
# source, remux/src/kr_thumbs.c; JPEG by the public-domain stb_image_write.h). r74 is a SESSION: kodi_thumbs_open(url, dir, w, h, quality, err, len) keeps one video
# open (its container probed once) and returns a handle; one picture every 5 s (index i = the keyframe at or before i*5 s; the grid is written to dir/grid);
# kodi_thumbs_fill(handle, pause_ms, center, budget_mb, out, len) makes the strip in the background, coarse first (every 12th, 6th, 3rd, then all) from picture `center`
# outwards, until budget_mb is read (0: no limit); kodi_thumbs_frame(handle, index, err, len) makes ONE picture now, from another thread (a seek and a keyframe);
# kodi_thumbs_stop/resume interrupt and release the reads; kodi_thumbs_close.
# Usage: build-airplay.sh OUT_DIR   (REMUX_FFMPEG=DIR reuses an iOS build of build-remux-ffmpeg.sh, REMUX_LIBASS=DIR
# one of build-libass.sh ios)
set -euo pipefail
[[ "$(uname -s)" == Darwin ]] || { echo 'BLOCKED: macOS with the iPhoneOS SDK is required.' >&2; exit 2; }
# r48: the AI upscaler needs the iOS 26 SDK. The runner's default Xcode may be older: take the newest Xcode 26+.
if [[ "$(xcrun --sdk iphoneos --show-sdk-version | cut -d. -f1)" -lt 26 ]]; then
  for x in $(ls -d /Applications/Xcode_2[6-9]*.app 2>/dev/null | sort -t_ -k2 -V -r); do export DEVELOPER_DIR="$x/Contents/Developer"; break; done
fi
echo "Xcode: ${DEVELOPER_DIR:-default}; iPhoneOS SDK $(xcrun --sdk iphoneos --show-sdk-version)"
[[ "$(xcrun --sdk iphoneos --show-sdk-version | cut -d. -f1)" -ge 26 ]] || { echo 'BLOCKED: r48 needs the iOS 26 SDK (Xcode 26) for AI upscaling' >&2; exit 2; }
OUT="$(mkdir -p "${1:?output directory}" && cd "$1" && pwd)"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/kodi-airplay.XXXXXX")"
HERE="$(cd "$(dirname "$0")" && pwd)"; REMUX="$HERE/remux"
FF="${REMUX_FFMPEG:-$WORK/ffmpeg-ios}"
[[ -f "$FF/lib/libavformat.a" ]] || bash "$HERE/build-remux-ffmpeg.sh" ios "$FF"
ASS="${REMUX_LIBASS:-$WORK/libass-ios}"
[[ -f "$ASS/lib/libass.a" ]] || bash "$HERE/build-libass.sh" ios "$ASS"
MIN_IOS=14.0
SDK="$(xcrun --sdk iphoneos --show-sdk-path)"
cat > "$WORK/KodiAirPlay.m" <<'OBJC'
#import <UIKit/UIKit.h>
#import <AVKit/AVKit.h>
#import <AVFoundation/AVFoundation.h>

#import <math.h>
#import <stdatomic.h>

#import <objc/message.h>
#import <os/lock.h>

#import "kr_remux.h"

static AVRoutePickerView *picker;
static AVPlayerViewController *airplayController;
static atomic_int airplayState = 0; // 0 idle or loading, 1 Apple's player has the stream, -1 it could not open it
static NSTimer *airplayWatch;

static UIWindow *kodiWindow(void) {
    for (UIScene *scene in UIApplication.sharedApplication.connectedScenes) {
        if (![scene isKindOfClass:UIWindowScene.class]) continue;
        for (UIWindow *window in ((UIWindowScene *)scene).windows) {
            if (window.isKeyWindow) return window;
        }
    }
    return UIApplication.sharedApplication.windows.firstObject;
}

static AVRoutePickerView *ensurePicker(void) {
    UIWindow *window = kodiWindow();
    if (!window) return nil;
    if (!picker) {
        picker = [[AVRoutePickerView alloc] initWithFrame:CGRectZero];
        picker.tintColor = UIColor.whiteColor;
        picker.activeTintColor = UIColor.systemBlueColor;
        picker.prioritizesVideoDevices = YES;
        picker.translatesAutoresizingMaskIntoConstraints = NO;
        picker.hidden = YES;
    }
    if (picker.superview != window) {
        [picker removeFromSuperview];
        [window addSubview:picker];
        UILayoutGuide *safe = window.safeAreaLayoutGuide;
        [NSLayoutConstraint activateConstraints:@[
            [picker.topAnchor constraintEqualToAnchor:safe.topAnchor constant:6],
            [picker.trailingAnchor constraintEqualToAnchor:safe.trailingAnchor constant:-10],
            [picker.widthAnchor constraintEqualToConstant:44],
            [picker.heightAnchor constraintEqualToConstant:44],
        ]];
    }
    [window bringSubviewToFront:picker];
    return picker;
}

// Shows or hides the button in the top-right corner. Safe to call from any thread.
__attribute__((visibility("default"))) void kodi_airplay_show(int visible) {
    dispatch_async(dispatch_get_main_queue(), ^{
        AVRoutePickerView *view = ensurePicker();
        view.hidden = !visible;
    });
}

static void openSheet(AVRoutePickerView *view) {
    for (UIView *subview in view.subviews) {
        if ([subview isKindOfClass:UIButton.class]) {
            [(UIButton *)subview sendActionsForControlEvents:UIControlEventTouchUpInside];
            return;
        }
    }
}

// r4: Apple's player presented full screen turned the phone (it allows landscape) while Kodi's own view was taken
// off the screen; back in Kodi the turn was missed and Kodi drew only the left 46% of the screen with no text (owner
// screenshots). The holder keeps the orientation Kodi has, is presented over Kodi (Kodi's view stays in place), and
// when it closes asks Kodi to rebuild its screen (XBMCController applyRotatedScreen, from the portrait patch).
static void healKodi(void) {
    UIViewController *root = kodiWindow().rootViewController;
    SEL heal = NSSelectorFromString(@"applyRotatedScreen");
    if ([root respondsToSelector:heal]) ((void (*)(id, SEL))objc_msgSend)(root, heal);
}

// r5: why the current AirPlay stream could not play or stopped (for the alert and kodi_airplay_message()), set from
// any thread.
static char remuxNote[320];
static os_unfair_lock noteLock = OS_UNFAIR_LOCK_INIT;
static NSTimer *stallWatch;

static void setNote(NSString *text) {
    os_unfair_lock_lock(&noteLock);
    snprintf(remuxNote, sizeof remuxNote, "%s", text ? text.UTF8String : "");
    os_unfair_lock_unlock(&noteLock);
}

static UIView *airplayHolderView(void);

// r6: Apple's player events for kodi_airplay_log() (read with the remuxer's request log), latest 64 kept.
static NSMutableArray<NSString *> *playerLines;

static void playerNote(NSString *format, ...) NS_FORMAT_FUNCTION(1, 2);
static void playerNote(NSString *format, ...) {
    va_list ap; va_start(ap, format);
    NSString *line = [[NSString alloc] initWithFormat:format arguments:ap];
    va_end(ap);
    NSLog(@"KodiAirPlay: %@", line);
    os_unfair_lock_lock(&noteLock);
    if (!playerLines) playerLines = [NSMutableArray array];
    [playerLines addObject:[@"player: " stringByAppendingString:line]];
    if (playerLines.count > 64) [playerLines removeObjectAtIndex:0];
    os_unfair_lock_unlock(&noteLock);
}

// r7: the converted stream's source, for the one restart in compat mode (picture converted to H.264).
static char *remuxSource;
// r34: a canceled source probe must never present a late player over a newer attempt.
static atomic_uint playGeneration;
static atomic_uint remuxTicket;
static atomic_int playbackActive;
// r37 (owner's build-200 log): an H.264 restart for a TV that took the sound only is starting; the old item's failure
// must not reach Kodi as the outcome (it closed the player and cancelled the restart half a second in).
static atomic_int compatBusy;
// r38 (owner's build-201 log): Kodi's Play on TV card watches the start by polling kodi_airplay_state(). While it does,
// a problem goes to that card (state -1) instead of Apple's "AirPlay stopped" alert, which hid what went wrong.
static _Atomic double kodiPolledAt;
// r39 (owner, build 202: "if i stop airplay it restarts the movie"): where Kodi was, so the TV starts there
// (kodi_airplay_start_at before kodi_airplay_play; taken by the next player).
static _Atomic double pendingStart;
// A generation check and its native reservation/cancel are one operation, including compat restarts.
static os_unfair_lock ownershipLock = OS_UNFAIR_LOCK_INIT;
static NSTimer *routeWatch;
static NSMutableArray<id> *playbackObservers;
static const NSInteger convertingTag = 7707;
static void keepUpdate(void);

// Safe, non-draining playback evidence. AVPlayer properties are sampled on its main-thread timer;
// Python reads atomics, never dispatches synchronously to UIKit and never receives signed URLs.
static _Atomic double healthPosition,healthDuration,healthRate,healthUpdated;
static atomic_int healthGeneration,healthControl,healthExternal,healthEmpty,healthLikely,healthItem,healthPlayer,healthError,healthDomain,healthReason;
static void healthSample(AVPlayer *player,unsigned generation) {
    if(!player || generation!=atomic_load(&playGeneration))return;
    double pos=CMTimeGetSeconds(player.currentTime),duration=CMTimeGetSeconds(player.currentItem.duration);
    atomic_store(&healthGeneration,(int)generation);atomic_store(&healthPosition,isfinite(pos)?fmax(0,pos):0);
    atomic_store(&healthDuration,isfinite(duration)?fmax(0,duration):0);atomic_store(&healthRate,player.rate);
    atomic_store(&healthControl,(int)player.timeControlStatus);atomic_store(&healthExternal,player.externalPlaybackActive);
    atomic_store(&healthEmpty,player.currentItem.playbackBufferEmpty);atomic_store(&healthLikely,player.currentItem.playbackLikelyToKeepUp);
    atomic_store(&healthItem,(int)player.currentItem.status);atomic_store(&healthPlayer,(int)player.status);
    NSError *error=player.currentItem.error ?: player.error;
    atomic_store(&healthError,(int)error.code);
    atomic_store(&healthDomain,[error.domain isEqualToString:NSURLErrorDomain]?1:[error.domain isEqualToString:AVFoundationErrorDomain]?2:error?3:0);
    atomic_store(&healthUpdated,NSDate.timeIntervalSinceReferenceDate);
}
__attribute__((visibility("default"))) int kodi_airplay_health(char *out,int size) {
    if(!out || size<=0)return 0;
    snprintf(out,(size_t)size,"{\"generation\":%d,\"state\":%d,\"active\":%d,\"position\":%.3f,\"duration\":%.3f,\"rate\":%.3f,\"time_control\":%d,\"external\":%d,\"buffer_empty\":%d,\"likely_to_keep_up\":%d,\"item_status\":%d,\"player_status\":%d,\"error_code\":%d,\"error_domain\":%d,\"stop_reason\":%d,\"sample_age_s\":%.3f}",
        atomic_load(&healthGeneration),atomic_load(&airplayState),atomic_load(&playbackActive),atomic_load(&healthPosition),atomic_load(&healthDuration),atomic_load(&healthRate),atomic_load(&healthControl),atomic_load(&healthExternal),atomic_load(&healthEmpty),atomic_load(&healthLikely),atomic_load(&healthItem),atomic_load(&healthPlayer),atomic_load(&healthError),atomic_load(&healthDomain),atomic_load(&healthReason),atomic_load(&healthUpdated)?fmax(0,NSDate.timeIntervalSinceReferenceDate-atomic_load(&healthUpdated)):0);
    return (int)strlen(out);
}

static BOOL playbackStateFor(unsigned generation,int state,int active) {
    os_unfair_lock_lock(&ownershipLock);
    BOOL owned=generation==atomic_load(&playGeneration);
    if(owned){atomic_store(&airplayState,state);atomic_store(&playbackActive,active);}
    os_unfair_lock_unlock(&ownershipLock);
    return owned;
}

static void clearPlaybackObservers(void) {
    for(id observer in playbackObservers)[NSNotificationCenter.defaultCenter removeObserver:observer];
    [playbackObservers removeAllObjects];
}

static void showConverting(BOOL on) {
    UIView *host = airplayHolderView();
    UIView *old = [host viewWithTag:convertingTag];
    if (!on) { [old removeFromSuperview]; return; }
    if (old || !host) return;
    // r38 (owner's build-201 photo): centred, the text ran across Apple's skip-10 s buttons. A pill at the top,
    // between Apple's top-left and top-right buttons, clear of the centre and bottom controls.
    UIView *pill = [[UIView alloc] init];
    pill.tag = convertingTag;
    pill.backgroundColor = [UIColor colorWithWhite:0.17 alpha:0.92];
    pill.layer.cornerRadius = 18;
    pill.userInteractionEnabled = NO;
    pill.translatesAutoresizingMaskIntoConstraints = NO;
    UILabel *label = [[UILabel alloc] init];
    label.text = @"Converting the picture for this TV\u2026";
    label.textColor = UIColor.whiteColor;
    label.font = [UIFont preferredFontForTextStyle:UIFontTextStyleSubheadline];
    label.adjustsFontForContentSizeCategory = YES;
    label.textAlignment = NSTextAlignmentCenter;
    label.numberOfLines = 0;
    label.translatesAutoresizingMaskIntoConstraints = NO;
    [pill addSubview:label];
    [host addSubview:pill];
    UILayoutGuide *safe = host.safeAreaLayoutGuide;
    [NSLayoutConstraint activateConstraints:@[
        [label.leadingAnchor constraintEqualToAnchor:pill.leadingAnchor constant:16],
        [label.trailingAnchor constraintEqualToAnchor:pill.trailingAnchor constant:-16],
        [label.topAnchor constraintEqualToAnchor:pill.topAnchor constant:8],
        [label.bottomAnchor constraintEqualToAnchor:pill.bottomAnchor constant:-8],
        [pill.centerXAnchor constraintEqualToAnchor:safe.centerXAnchor],
        [pill.topAnchor constraintEqualToAnchor:safe.topAnchor constant:12],
        [pill.leadingAnchor constraintGreaterThanOrEqualToAnchor:safe.leadingAnchor constant:120],
        [pill.trailingAnchor constraintLessThanOrEqualToAnchor:safe.trailingAnchor constant:-120],
        [pill.heightAnchor constraintGreaterThanOrEqualToConstant:36],
    ]];
}

static NSString *sizeText(CGSize size) { return [NSString stringWithFormat:@"%.0fx%.0f", size.width, size.height]; }

static dispatch_queue_t remuxQueue(void) {
    static dispatch_queue_t queue;static dispatch_once_t once;
    dispatch_once(&once, ^{ queue=dispatch_queue_create("org.kodi.airplay.session",DISPATCH_QUEUE_SERIAL); });
    return queue;
}

static void stopRemuxFor(unsigned ticket) {
    if(!ticket)return;
    // Interrupt now, before queued cleanup. A blocked open must not hold Cancel behind itself.
    os_unfair_lock_lock(&ownershipLock);
    if(ticket==atomic_load(&remuxTicket))kr_remux_cancel(ticket);
    os_unfair_lock_unlock(&ownershipLock);
    dispatch_async(remuxQueue(), ^{ kr_remux_stop_for(ticket); });
}

static BOOL retirePlaybackFor(unsigned generation) {
    os_unfair_lock_lock(&ownershipLock);
    BOOL owned=generation==atomic_load(&playGeneration);
    unsigned ticket=owned ? atomic_load(&remuxTicket) : 0;
    if(owned){atomic_fetch_add(&playGeneration,1);atomic_store(&playbackActive,0);atomic_store(&airplayState,0);}
    os_unfair_lock_unlock(&ownershipLock);
    if(owned)stopRemuxFor(ticket);
    return owned;
}

static BOOL tvRoute(AVPlayer *player) {
    if(player.externalPlaybackActive)return YES;
    for(AVAudioSessionPortDescription *output in AVAudioSession.sharedInstance.currentRoute.outputs)
        if([output.portType isEqualToString:AVAudioSessionPortAirPlay])return YES;
    return NO;
}

@interface KodiAirPlayHolder : UIViewController <AVRoutePickerViewDelegate>
@property (nonatomic, weak) UIButton *closeButton;
@property (nonatomic) unsigned generation;
@property (nonatomic) unsigned ticket;
@end

// r8: the holder follows the screen. r4 pinned the orientation Kodi had when Apple's player opened; Kodi then stopped
// and turned to portrait underneath, and Apple's controls stayed laid out landscape-wide on the portrait screen, cut
// off (owner screenshot, build-136). Any orientation but upside down, and the player view is laid out again on every
// size change. Kodi's screen is still rebuilt when the holder closes (healKodi, ISSUE-081).
@implementation KodiAirPlayHolder
- (UIInterfaceOrientationMask)supportedInterfaceOrientations { return UIInterfaceOrientationMaskAllButUpsideDown; }
- (BOOL)shouldAutorotate { return YES; }
- (UIInterfaceOrientation)preferredInterfaceOrientationForPresentation {
    // Open in the orientation the screen has now (no turn when it appears).
    UIWindowScene *scene = self.view.window.windowScene ?: kodiWindow().windowScene;
    UIInterfaceOrientation now = scene ? scene.interfaceOrientation : UIInterfaceOrientationUnknown;
    return now == UIInterfaceOrientationUnknown || now == UIInterfaceOrientationPortraitUpsideDown ? UIInterfaceOrientationPortrait : now;
}
- (void)layoutPlayer {
    for (UIViewController *child in self.childViewControllers) child.view.frame = self.view.bounds;
}
- (void)viewWillLayoutSubviews {
    [super viewWillLayoutSubviews];
    [self layoutPlayer];
}
- (void)viewWillTransitionToSize:(CGSize)size withTransitionCoordinator:(id<UIViewControllerTransitionCoordinator>)coordinator {
    [super viewWillTransitionToSize:size withTransitionCoordinator:coordinator];
    [coordinator animateAlongsideTransition:^(id<UIViewControllerTransitionCoordinatorContext> context) { [self layoutPlayer]; }
                                 completion:^(id<UIViewControllerTransitionCoordinatorContext> context) { [self layoutPlayer]; }];
}
- (void)viewDidAppear:(BOOL)animated {
    [super viewDidAppear:animated];
    // The screen may have turned while the holder was being presented (Kodi stopping): take the current orientation.
    if (@available(iOS 16.0, *)) [self setNeedsUpdateOfSupportedInterfaceOrientations];
    else [UIViewController attemptRotationToDeviceOrientation];
    [self layoutPlayer];
}
- (void)viewDidLoad {
    [super viewDidLoad];
    self.view.backgroundColor = UIColor.blackColor;
    UIButton *close = [UIButton buttonWithType:UIButtonTypeSystem];
    [close setImage:[UIImage systemImageNamed:@"xmark.circle.fill"] forState:UIControlStateNormal];
    close.tintColor = UIColor.whiteColor;
    close.translatesAutoresizingMaskIntoConstraints = NO;
    [close addTarget:self action:@selector(closeTapped) forControlEvents:UIControlEventTouchUpInside];
    [self.view addSubview:close];
    [NSLayoutConstraint activateConstraints:@[
        [close.topAnchor constraintEqualToAnchor:self.view.safeAreaLayoutGuide.topAnchor constant:8],
        [close.leadingAnchor constraintEqualToAnchor:self.view.safeAreaLayoutGuide.leadingAnchor constant:12],
        [close.widthAnchor constraintEqualToConstant:44], [close.heightAnchor constraintEqualToConstant:44],
    ]];
    self.closeButton = close;
}
- (void)closeTapped {
    if(self.generation!=atomic_load(&playGeneration))return;
    healthSample(airplayController.player,self.generation);atomic_store(&healthReason,3);
    [airplayController.player pause];
    [self dismissViewControllerAnimated:YES completion:nil];
}
- (void)routePickerViewDidEndPresentingRoutes:(AVRoutePickerView *)view {
    if(self.generation==atomic_load(&playGeneration))kr_remux_player(self.ticket,tvRoute(airplayController.player));
}
- (void)viewDidDisappear:(BOOL)animated {
    [super viewDidDisappear:animated];
    if ((self.isBeingDismissed || self.presentingViewController == nil) && retirePlaybackFor(self.generation)) {
        [routeWatch invalidate];routeWatch=nil;
        [airplayWatch invalidate];airplayWatch=nil;
        [stallWatch invalidate]; stallWatch = nil;
        clearPlaybackObservers();
        if(!atomic_load(&healthReason))atomic_store(&healthReason,3);
        playerNote(@"closed at %.1f s", CMTimeGetSeconds(airplayController.player.currentTime));
        // Twice: once now, once after any rotation iOS still runs has settled.
        healKodi();
        dispatch_after(dispatch_time(DISPATCH_TIME_NOW, (int64_t)(0.8 * NSEC_PER_SEC)), dispatch_get_main_queue(), ^{ healKodi(); });
    }
}
@end

static KodiAirPlayHolder *airplayHolder;
static UIView *airplayHolderView(void) { return airplayHolder.view; }

// Real AirPlay video: Apple's player with external playback, then the device sheet. The TV keeps playing while
// Kodi is in the background (playback audio session). Apple's player handles MP4/MOV/HLS, not MKV.
// r5: never a silent hang: when the converted stream fails or stalls while the remuxer reports an error, say so.
static void showProblem(NSString *text) {
    setNote(text);
    playerNote(@"stopped: %@", text);
    if (NSProcessInfo.processInfo.systemUptime - atomic_load(&kodiPolledAt) < 2.0) {
        // r38: Kodi is watching: its card says what happened (and closes this player); no second alert here.
        playerNote(@"problem left to Kodi's card");
        playbackStateFor(atomic_load(&playGeneration), -1, 0);
        return;
    }
    if (!airplayHolder || airplayHolder.presentedViewController) return;
    // Nothing keeps playing behind the message: the TV is let go and the phone's server stops.
    [stallWatch invalidate]; stallWatch = nil;
    [airplayController.player pause];
    stopRemuxFor(atomic_load(&remuxTicket));
    UIAlertController *alert = [UIAlertController alertControllerWithTitle:@"AirPlay stopped" message:text
                                                            preferredStyle:UIAlertControllerStyleAlert];
    [alert addAction:[UIAlertAction actionWithTitle:@"Close" style:UIAlertActionStyleDefault handler:^(UIAlertAction *a) {
        [airplayController.player pause];
        [airplayHolder dismissViewControllerAnimated:YES completion:nil];
    }]];
    [airplayHolder presentViewController:alert animated:YES completion:nil];
}

// r6: sound but no picture on an AirPlay TV. Closing or carrying on with the sound is the person's choice.
static void showNoPicture(BOOL hevc) {
    NSString *text = hevc
        ? @"This TV's AirPlay can't play HEVC (H.265) video, so it plays only the sound. An Apple TV can. On this TV use "
          @"Play on TV › its Roku / TV app, or Screen Mirroring."
        : @"This TV's AirPlay is playing only the sound: it did not ask for the video. Try Play on TV › its Roku / TV "
          @"app, or Screen Mirroring.";
    setNote(text);
    if (!airplayHolder || airplayHolder.presentedViewController) return;
    UIAlertController *alert = [UIAlertController alertControllerWithTitle:@"No picture on the TV" message:text
                                                            preferredStyle:UIAlertControllerStyleAlert];
    [alert addAction:[UIAlertAction actionWithTitle:@"Keep the sound" style:UIAlertActionStyleCancel handler:nil]];
    [alert addAction:[UIAlertAction actionWithTitle:@"Close" style:UIAlertActionStyleDefault handler:^(UIAlertAction *a) {
        [airplayController.player pause];
        [airplayHolder dismissViewControllerAnimated:YES completion:nil];
    }]];
    [airplayHolder presentViewController:alert animated:YES completion:nil];
}

// r5/r7: Apple's player failing on the converted stream: the remuxer's reason when it has one.
static void watchPlayback(AVPlayer *player,AVPlayerItem *item,unsigned generation) {
    clearPlaybackObservers();
    if(!playbackObservers)playbackObservers=[NSMutableArray array];
    __weak AVPlayer *weakPlayer=player;
    id ended=[[NSNotificationCenter defaultCenter] addObserverForName:AVPlayerItemDidPlayToEndTimeNotification
        object:item queue:NSOperationQueue.mainQueue usingBlock:^(NSNotification *note) {
        AVPlayer *current=weakPlayer;
        if(!current || current.currentItem!=note.object)return;
        if(playbackStateFor(generation,0,0)){healthSample(current,generation);atomic_store(&healthReason,1);playerNote(@"finished");}
    }];
    [playbackObservers addObject:ended];
    id failed=[[NSNotificationCenter defaultCenter] addObserverForName:AVPlayerItemFailedToPlayToEndTimeNotification
        object:item queue:NSOperationQueue.mainQueue usingBlock:^(NSNotification *note) {
        AVPlayer *current=weakPlayer;
        if(!current || current.currentItem!=note.object)return;
        if(atomic_load(&compatBusy))return;   // r37: the H.264 restart replaces this item
        BOOL wasReady=atomic_load(&airplayState)==1;
        if(!playbackStateFor(generation,-1,0))return;
        healthSample(current,generation);atomic_store(&healthReason,2);
        const char *m = kr_remux_message();
        NSError *e = note.userInfo[AVPlayerItemFailedToPlayToEndTimeErrorKey];
        if(wasReady)showProblem(m && *m ? @(m) : (e.localizedDescription ?: @"The stream stopped."));
    }];
    [playbackObservers addObject:failed];
}

static void presentPlayer(NSString *link, NSString *name, BOOL converted, unsigned generation, unsigned ticket) {
    dispatch_async(dispatch_get_main_queue(), ^{
        if (generation != atomic_load(&playGeneration)) return;
        NSURL *address = link ? [NSURL URLWithString:link] : nil;
        if (!address) playbackStateFor(generation,-1,0);
        UIViewController *root = kodiWindow().rootViewController;
        if (!address || !root) return;
        [[AVAudioSession sharedInstance] setCategory:AVAudioSessionCategoryPlayback mode:AVAudioSessionModeMoviePlayback options:0 error:nil];
        [[AVAudioSession sharedInstance] setActive:YES error:nil];
        // ISSUE-337: __block so a restart can hand every watcher below a new player when this one has failed for good.
        __block AVPlayer *player = [AVPlayer playerWithURL:address];
        if (@available(iOS 15.0, *)) player.audiovisualBackgroundPlaybackPolicy=AVPlayerAudiovisualBackgroundPlaybackPolicyContinuesIfPossible;
        const double startAt = atomic_exchange(&pendingStart, 0.0);
        __block BOOL initialSeekAllowed = YES;
        if(!playbackStateFor(generation,0,1))return;
        keepUpdate();
        [routeWatch invalidate];
        routeWatch=nil;
        watchPlayback(player,player.currentItem,generation);
        [airplayWatch invalidate];
        // r3: Apple's player opens MP4/MOV/HLS only (no MKV) and needs the link to answer on the Wi-Fi address.
        __block int openFailedSeen=0;
        airplayWatch = [NSTimer scheduledTimerWithTimeInterval:0.5 repeats:YES block:^(NSTimer *timer) {
            if(generation!=atomic_load(&playGeneration)){[timer invalidate];return;}
            AVPlayerItem *item = player.currentItem;
            // r37 (owner's build-200 log): "could not open the stream" set -1 in the same second the H.264 restart began,
            // so Kodi closed the player and cancelled it. A failure counts after 1.5 s and never while a restart runs.
            BOOL openFailed = item.status == AVPlayerItemStatusFailed || player.status == AVPlayerStatusFailed;
            openFailedSeen = openFailed && !atomic_load(&compatBusy) ? openFailedSeen + 1 : 0;
            if (item.status == AVPlayerItemStatusReadyToPlay) {
                playerNote(@"ready, presentation %@, %lu tracks, external %d", sizeText(item.presentationSize),
                           (unsigned long)item.tracks.count, player.externalPlaybackActive);
                // r39: start where Kodi was, and show the subtitle the stream marks DEFAULT (the one Kodi showed).
                if (initialSeekAllowed && startAt > 1 && isfinite(startAt)) {
                    initialSeekAllowed = NO;
                    playerNote(@"starting at %.1f s (where Kodi was)", startAt);
                    [player seekToTime:CMTimeMakeWithSeconds(startAt, 600) toleranceBefore:kCMTimeZero toleranceAfter:kCMTimeZero];
                }
                void (^pick)(AVMediaSelectionGroup *) = ^(AVMediaSelectionGroup *legible) {
                    if (!legible.defaultOption) return;
                    [item selectMediaOption:legible.defaultOption inMediaSelectionGroup:legible];
                    playerNote(@"subtitles on: %@", legible.defaultOption.displayName ?: @"");
                };
                if (@available(iOS 15.0, *)) {
                    [item.asset loadMediaSelectionGroupForMediaCharacteristic:AVMediaCharacteristicLegible completionHandler:^(AVMediaSelectionGroup *legible, NSError *error) {
                        dispatch_async(dispatch_get_main_queue(), ^{ if (generation == atomic_load(&playGeneration)) pick(legible); });
                    }];
                } else {
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
                    pick([item.asset mediaSelectionGroupForMediaCharacteristic:AVMediaCharacteristicLegible]);
#pragma clang diagnostic pop
                }
                playbackStateFor(generation,1,1);
                [timer invalidate];
            } else if (openFailedSeen >= 3) {
                playerNote(@"could not open the stream: %@", item.error ?: player.error);
                playbackStateFor(generation,-1,0);
                [timer invalidate];
            }
        }];
        [stallWatch invalidate]; stallWatch = nil;
        if (converted) {
            __block int waiting = 0, ticks = 0, externalTicks = 0, video0 = 0, audio0 = 0, external = 0, soundOnlyTicks = 0;
            __block NSUInteger errorsSeen = 0;
            // r36: a prepared movie may restart once in compat mode too, but only when the TV takes the sound only (below);
            // the older segment-based triggers stay off for it (it has no segments).
            const BOOL preparedLink = [link hasSuffix:@"/prepared.mp4"] || [link hasSuffix:@"/prepared.m3u8"];   // r38: HLS over the prepared file
            __block BOOL warned = NO, compatTried = kr_remux_compat() != 0, restarting = NO, everExternal = NO, slowNoted = NO;
            __block double resumeAt = -1;
            __block int recoveryDeadline = 0;
            // ISSUE-336: position watch for recovery after a source stall.
            __block double lastPos = -1;
            __block int stuckTicks = 0, stuckSince = 0, recoveries = 0, lastErrorTick = -1000;
            // B4: what the viewer had picked for subtitles before a reload (nil with keepSubtitles: off).
            __block BOOL keepSubtitles = NO;
            __block NSString *keptSubtitle = nil;
            // Seconds since the last byte went to the TV: a piece on its way is not a stall.
            __block long long lastBytes = 0;
            __block int quietTicks = 0;
            __block int recoveryLimit = 0;   // the latest the moving reload limit may reach
            // r7: once per stream: restart with the picture converted to H.264 at the same position. NO when it cannot
            // (already tried, or no source to restart).
            BOOL (^restartCompat)(BOOL) = ^BOOL(BOOL hevc) {
                char *source = NULL;
                unsigned restartTicket=0;
                os_unfair_lock_lock(&ownershipLock);
                os_unfair_lock_lock(&noteLock);
                if(generation==atomic_load(&playGeneration) && !compatTried && remuxSource)source=strdup(remuxSource);
                os_unfair_lock_unlock(&noteLock);
                if(source){restartTicket=kr_remux_begin(1);atomic_store(&remuxTicket,restartTicket);}
                os_unfair_lock_unlock(&ownershipLock);
                if (!source) return NO;
                // r57 (ISSUE-278): a prepared H.264 picture the TV turned down goes again in 6-s segments with the audio
                // apart (what Roku's specifications ask for), the picture copied; only another codec is converted.
                const char *pictureCodec = kr_remux_video_codec();
                const BOOL keepPicture = preparedLink && pictureCodec && !strncmp(pictureCodec, "avc1", 4);
                compatTried = YES; restarting = YES; atomic_store(&compatBusy,1);
                double at = CMTimeGetSeconds(player.currentTime);
                if (!isfinite(at) || at < 0) at = 0;
                // ReadyToPlay may have fired before the initial seek completed. Preserve Kodi's requested
                // position, and give the replacement timer sole ownership of the seek on the new item.
                if (at < 1 && isfinite(startAt) && startAt > 1) at = startAt;
                initialSeekAllowed = NO;
                if (keepPicture) {
                    playerNote(@"restarting in 6-s segments for this TV (H.264 picture kept as it is) at %.1f s", at);
                    setNote(@"Getting it ready for this TV\u2026");
                } else {
                    playerNote(@"restarting in compat mode (picture converted to H.264) at %.1f s", at);
                    setNote(@"Converting the picture for this TV\u2026");
                    showConverting(YES);
                }
                dispatch_async(remuxQueue(), ^{
                    if(generation!=atomic_load(&playGeneration) || restartTicket!=atomic_load(&remuxTicket)){free(source);return;}
                    char playlist[512] = "";
                    int r = kr_remux_start_for(restartTicket,source, 1, keepPicture ? KR_COMPAT_SEGMENTED : 1, playlist, sizeof playlist);
                    if(r==KR_READY)r=kr_remux_prime_for(restartTicket,at);
                    free(source);
                    NSString *link = r == KR_READY ? @(playlist) : nil;
                    dispatch_async(dispatch_get_main_queue(), ^{
                        if(generation!=atomic_load(&playGeneration))return;
                        restarting = NO; atomic_store(&compatBusy,0);
                        NSURL *address = link ? [NSURL URLWithString:link] : nil;
                        if (!address) {
                            const char *m = kr_remux_message();
                            playerNote(@"compat restart failed: %s", m ? m : "");
                            showConverting(NO);
                            showNoPicture(hevc);
                            return;
                        }
                        AVPlayerItem *next = [AVPlayerItem playerItemWithURL:address];
                        // ISSUE-337 (owner log d8524f8d): the player had failed for good (AVPlayerStatusFailed, -11819)
                        // before the converted stream was ready; given the new stream it still reported the failure and
                        // the app said "could not open the stream". A failed AVPlayer cannot be used again: a new one
                        // with the same settings takes the converted stream.
                        if (player.status == AVPlayerStatusFailed) {
                            playerNote(@"the player itself had failed (%@): a new one takes the converted stream",
                                       player.error.localizedDescription ?: @"");
                            AVPlayer *fresh = [[AVPlayer alloc] init];
                            if (@available(iOS 15.0, *)) fresh.audiovisualBackgroundPlaybackPolicy=AVPlayerAudiovisualBackgroundPlaybackPolicyContinuesIfPossible;
                            fresh.allowsExternalPlayback = YES;
                            fresh.usesExternalPlaybackWhileExternalScreenIsActive = YES;
                            [player pause];
                            player = fresh;
                            airplayController.player = fresh;
                        }
                        [player pause];
                        watchPlayback(player,next,generation);
                        [player replaceCurrentItemWithPlayerItem:next];
                        airplayHolder.ticket=restartTicket;
                        kr_remux_player(restartTicket,tvRoute(player));
                        // Same recovery contract as a stall reload: ready, owned seek, then play.
                        initialSeekAllowed = NO; recoveryDeadline = ticks + 30;
                        resumeAt = at; errorsSeen = 0; waiting = 0; warned = NO;
                        externalTicks = 0; video0 = kr_remux_served(1); audio0 = kr_remux_served(0);
                        setNote(nil);
                    });
                });
                return YES;
            };
            stallWatch = [NSTimer scheduledTimerWithTimeInterval:1.0 repeats:YES block:^(NSTimer *timer) {
                if(generation!=atomic_load(&playGeneration)){[timer invalidate];return;}
                AVPlayerItem *item = player.currentItem;
                ticks++;
                long long tvBytes = kr_remux_tv_bytes();
                quietTicks = tvBytes > lastBytes ? 0 : quietTicks + 1;
                lastBytes = tvBytes;
                // A reload that is still sending film gets more time, 120 s in all.
                if (!recoveryDeadline) recoveryLimit = 0;
                else if (!quietTicks && recoveryDeadline - ticks < 30) {
                    if (!recoveryLimit) recoveryLimit = recoveryDeadline + 90;
                    recoveryDeadline = MIN(ticks + 30, recoveryLimit);
                }
                if (restarting) return;  // r7: the compat session is starting
                // A replacement item can wait indefinitely for the original opening segment after a source stall.
                // Stop a bounded recovery rather than playing at the wrong position or retrying forever.
                if (recoveryDeadline && ticks >= recoveryDeadline) {
                    playerNote(@"stall recovery timed out before the seek completed");
                    [player pause];playbackStateFor(generation,-1,0);
                    showProblem(@"The TV could not play the converted stream.");
                    [timer invalidate];return;
                }
                // r7: the compat stream is ready: back to where the TV was, then play.
                if (resumeAt >= 0 && item.status == AVPlayerItemStatusReadyToPlay) {
                    playerNote(@"compat stream ready, resuming at %.1f s", resumeAt);
                    AVPlayerItem *seekItem = item;
                    if (keepSubtitles) {   // B4: the new item picks the stream's default by itself
                        keepSubtitles = NO;
                        NSString *wanted = keptSubtitle;
                        void (^restore)(AVMediaSelectionGroup *) = ^(AVMediaSelectionGroup *legible) {
                            if (!legible) return;
                            AVMediaSelectionOption *again = nil;
                            for (AVMediaSelectionOption *option in legible.options)
                                if ([option.displayName isEqualToString:wanted]) { again = option; break; }
                            if (!wanted || again) [seekItem selectMediaOption:again inMediaSelectionGroup:legible];
                        };
                        if (@available(iOS 15.0, *)) {
                            [seekItem.asset loadMediaSelectionGroupForMediaCharacteristic:AVMediaCharacteristicLegible completionHandler:^(AVMediaSelectionGroup *legible, NSError *error) {
                                dispatch_async(dispatch_get_main_queue(), ^{ if (generation == atomic_load(&playGeneration)) restore(legible); });
                            }];
                        } else {
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
                            restore([seekItem.asset mediaSelectionGroupForMediaCharacteristic:AVMediaCharacteristicLegible]);
#pragma clang diagnostic pop
                        }
                    }
                    [player seekToTime:CMTimeMakeWithSeconds(resumeAt, 600) toleranceBefore:kCMTimeZero
                        toleranceAfter:kCMTimePositiveInfinity completionHandler:^(BOOL done) {
                            dispatch_async(dispatch_get_main_queue(), ^{
                                playerNote(@"recovery seek completion: done %d owned %d same item %d active %d rate %.1f control %ld", done, generation==atomic_load(&playGeneration), player.currentItem==seekItem, atomic_load(&playbackActive), player.rate, (long)player.timeControlStatus);
                                if(generation!=atomic_load(&playGeneration) || player.currentItem!=seekItem || !atomic_load(&playbackActive))return;
                                if (!done) { playerNote(@"resume seek interrupted"); return; }
                                recoveryDeadline=0;[player play];
                            });
                        }];
                    resumeAt = -1;
                    showConverting(NO);
                }
                if (recoveryDeadline) return; // no new recovery until this item's seek completes or times out
                // r6: Apple's player error log (segment / decoder failures it recovered from or not), once each.
                NSArray<AVPlayerItemErrorLogEvent *> *errors = item.errorLog.events;
                if (errors.count > errorsSeen) lastErrorTick = ticks;
                for (NSUInteger i = errorsSeen; i < errors.count; i++)
                    playerNote(@"error log: %ld %@ %@ (%@)", (long)errors[i].errorStatusCode, errors[i].errorDomain,
                               errors[i].errorComment ?: @"", errors[i].URI.lastPathComponent ?: @"");
                errorsSeen = errors.count;
                if (player.externalPlaybackActive != external) {
                    int wasOn = external, lasted = externalTicks;
                    external = player.externalPlaybackActive;
                    if (external) everExternal = YES;   // r41: the TV had the route, even if it is off again by the failure
                    playerNote(@"external playback %@", external ? @"on (the TV fetches the stream)" : @"off");
                    externalTicks = 0; video0 = kr_remux_served(1); audio0 = kr_remux_served(0);
                    // r8: the TV gave up within seconds without one video segment (owner build-136: a TCL Roku TV read
                    // the HEVC master and init, hung up on the segments, AirPlay off ~10 s later): restart once with
                    // the picture converted instead of waiting for r7's 30 s of sound only. Only when the TV never had
                    // the converted picture (a receiver the remuxer did not recognise) and the video is not H.264.
                    if (!preparedLink && wasOn && !external && lasted <= 20 && !compatTried && kr_remux_served_external(1) == 0) {
                        const char *codec = kr_remux_video_codec();
                        BOOL hevc = codec && (!strncmp(codec, "hvc1", 4) || !strncmp(codec, "hev1", 4));
                        if (kr_remux_compat_clients() > 0)
                            playerNote(@"external playback ended after %d s with no video segment served to the TV; it already had the H.264 picture", lasted);
                        else if (codec && !strncmp(codec, "avc1", 4))
                            playerNote(@"external playback ended after %d s with no video segment served to the TV (already H.264)", lasted);
                        else {
                            playerNote(@"external playback ended after %d s with no video segment served to the TV (%s): converting the picture", lasted, codec ? codec : "");
                            if (restartCompat(hevc)) return;
                        }
                    }
                }
                if (external) externalTicks++;
                // r36 (owner's build-198 log and photo: a TCL Roku TV showed a music note; the player reported external 0
                // and every request came from the phone itself): a TV that cannot take this picture (third-party AirPlay,
                // HEVC) gets the AirPlay route as sound only and never fetches the video. Restart once with the H.264
                // picture; a TV that takes the video turns external playback on within a second or two.
                soundOnlyTicks = (!external && tvRoute(player)) ? soundOnlyTicks + 1 : 0;
                if (!compatTried && soundOnlyTicks >= 4) {
                    const char *codec = kr_remux_video_codec();
                    BOOL hevc = codec && (!strncmp(codec, "hvc1", 4) || !strncmp(codec, "hev1", 4));
                    if (preparedLink || !(codec && !strncmp(codec, "avc1", 4))) {   // r57: a prepared H.264 file too
                        playerNote(@"the TV took the sound only (%s, no external playback): restarting for this TV", codec ? codec : "");
                        if (restartCompat(hevc)) return;
                    }
                }
                if (ticks == 5 || ticks == 15 || ticks % 60 == 0)
                    playerNote(@"%ds: at %.1f s, rate %.1f, presentation %@, external %d, segments served video %d audio %d",
                               ticks, CMTimeGetSeconds(player.currentTime), player.rate, sizeText(item.presentationSize),
                               external, kr_remux_served(1), kr_remux_served(0));
                // r6: an AirPlay TV that cannot decode the video (many TVs' built-in AirPlay: no HEVC) takes the audio
                // segments and never a video one, plays the sound with a music note, and Apple's player looks fine.
                // r52 (owner's build-319 log: an Umbrella stream gave ~0.6 MB/s for a 3.5 MB/s movie; video segment 1 took 39 s,
                // the TV had asked for it all along, and this check restarted an H.264 movie in compat mode: a longer wait and
                // broken sound). A TV still waiting for a video segment is waiting on the source, not refusing the codec.
                if (!warned && external && externalTicks >= 30 && kr_remux_video_waiting() > 0) {
                    if (!slowNoted) playerNote(@"the TV is waiting for a video segment the source has not delivered yet (slow source, not the codec)");
                    slowNoted = YES;
                } else if (!warned && external && externalTicks >= 30 && player.timeControlStatus == AVPlayerTimeControlStatusPlaying &&
                    kr_remux_served(0) > audio0 && kr_remux_served(1) == video0) {
                    warned = YES;
                    const char *codec = kr_remux_video_codec();
                    BOOL hevc = codec && (!strncmp(codec, "hvc1", 4) || !strncmp(codec, "hev1", 4));
                    playerNote(@"the TV takes audio segments but no video ones (%s): sound only", codec ? codec : "");
                    if (restartCompat(hevc)) return;
                    showNoPicture(hevc);
                }
                if (item.status == AVPlayerItemStatusFailed) {
                    // r36: Apple's player gave up ("Cannot Complete Action") while the TV only had the sound: convert the
                    // picture once before reporting a problem.
                    if (!compatTried && !external && tvRoute(player)) {
                        const char *codec = kr_remux_video_codec();
                        if (preparedLink || !(codec && !strncmp(codec, "avc1", 4))) {   // r57 (ISSUE-278): a prepared H.264 file too
                            playerNote(@"the player failed while the TV had the sound only (%s): restarting for this TV", codec ? codec : "");
                            if (restartCompat(codec && (!strncmp(codec, "hvc1", 4) || !strncmp(codec, "hev1", 4)))) return;
                        }
                    }
                    // r41 (ISSUE-138, owner's build-211 log: a Roku TV's AirPlay read prepared.m3u8 and nothing else; the
                    // player stopped 0.5 s later, "The operation could not be completed"): a third-party receiver that
                    // turns down the prepared playlist (fragments with audio and video together, up to 70 s, HEVC) gets
                    // the converted stream once: demuxed 6-s segments, H.264, the one this TV took in builds 138 and 201.
                    if (!compatTried && preparedLink && everExternal && kr_remux_served_external(1) == 0) {
                        const char *codec = kr_remux_video_codec();
                        playerNote(@"the TV turned down the prepared playlist (%s) before any fragment: converting the picture", codec ? codec : "");
                        if (restartCompat(codec && (!strncmp(codec, "hvc1", 4) || !strncmp(codec, "hev1", 4)))) return;
                    }
                    const char *m = kr_remux_message();
                    showProblem(m && *m ? @(m) : (player.currentItem.error.localizedDescription ?: @"The TV could not play the converted stream."));
                    [timer invalidate]; return;
                }
                // ISSUE-336 (owner log 53a92f39, build 502): after a source stall ("No response for media file in 10.4 s
                // (seg1.m4s)", then -15628) the TV paused at 7.4 s and stayed there for 7 minutes, rate 0, although every
                // later segment was ready. A TV that stopped moving within 15 s of such an error, with no video segment
                // still owed, is asked to play again; if it still does not move, the stream is reloaded at that point
                // (at most three times). A pause long after any error is the viewer's and is left alone.
                double here = CMTimeGetSeconds(player.currentTime);
                if (isfinite(here) && fabs(here - lastPos) > 0.25) { lastPos = here; stuckTicks = 0; stuckSince = ticks; }
                else stuckTicks++;
                if (external && stuckTicks >= 6 && quietTicks >= 6 && recoveries < 3 && lastErrorTick >= stuckSince - 15 &&
                    kr_remux_video_waiting() == 0 && item.status != AVPlayerItemStatusFailed) {
                    recoveries++; stuckTicks = 0;
                    if (recoveries == 1) {
                        playerNote(@"stuck at %.1f s after a source stall (rate %.1f): playing again", here, player.rate);
                        [player play];
                    } else {
                        NSURL *url = [item.asset isKindOfClass:AVURLAsset.class] ? ((AVURLAsset *)item.asset).URL : nil;
                        if (url) {
                            // Build611 (owner phone log): a seek asks the TV for a segment far ahead; until it arrives the player's clock keeps
                            // its old value, so reloading "where the player is" restarted near the beginning. Resume at the place the viewer
                            // chose (the latest jump the TV made, if recent) and have the new stream's playlists start there, so the TV does
                            // not first fetch segment 0.
                            double jump = kr_remux_recent_seek_target(60);
                            double target = kr_remux_resume_point(jump >= 0 ? jump : here);
#pragma clang diagnostic push
#pragma clang diagnostic ignored "-Wdeprecated-declarations"
                            AVMediaSelectionGroup *had = [item.asset mediaSelectionGroupForMediaCharacteristic:AVMediaCharacteristicLegible];
#pragma clang diagnostic pop
                            keepSubtitles = had != nil;
                            keptSubtitle = had ? [item.currentMediaSelection selectedMediaOptionInMediaSelectionGroup:had].displayName : nil;
                            playerNote(@"still stuck at %.1f s after a source stall: reloading the stream there (resuming at %.1f s%s)", here,
                                       isfinite(target) && target > 0 ? target : 0.0, jump >= 0 ? ", the seek the viewer made" : "");
                            kr_remux_set_resume(isfinite(target) && target > 0 ? target : 0);
                            AVPlayerItem *next = [AVPlayerItem playerItemWithURL:url];
                            [player pause];
                            watchPlayback(player, next, generation);
                            [player replaceCurrentItemWithPlayerItem:next];
                            resumeAt = isfinite(target) && target > 0 ? target : 0; errorsSeen = 0;
                            initialSeekAllowed = NO;recoveryDeadline = ticks + 30;
                        }
                    }
                }
                waiting = player.timeControlStatus == AVPlayerTimeControlStatusWaitingToPlayAtSpecifiedRate ? waiting + 1 : 0;
                const char *m = kr_remux_message();
                if (waiting >= 20 && m && *m) { showProblem(@(m)); [timer invalidate]; }
            }];
        }
        player.allowsExternalPlayback = YES;
        player.usesExternalPlaybackWhileExternalScreenIsActive = YES;
        if (airplayHolder) [airplayHolder dismissViewControllerAnimated:NO completion:nil];
        airplayController = [[AVPlayerViewController alloc] init];
        airplayController.player = player;
        airplayController.title = name;
        airplayController.allowsPictureInPicturePlayback = YES;
        airplayController.entersFullScreenWhenPlaybackBegins = NO;
        // r4: inside a holder over Kodi rather than in place of it; r8: the holder follows the screen's orientation.
        KodiAirPlayHolder *holder = [[KodiAirPlayHolder alloc] init];
        holder.generation=generation;holder.ticket=ticket;
        holder.modalPresentationStyle = UIModalPresentationOverFullScreen;
        [holder addChildViewController:airplayController];
        airplayController.view.frame = holder.view.bounds;
        airplayController.view.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
        [holder.view insertSubview:airplayController.view atIndex:0];
        [airplayController didMoveToParentViewController:holder];
        if (holder.closeButton) [holder.view bringSubviewToFront:holder.closeButton];
        airplayHolder = holder;
        UIViewController *top = root;
        while (top.presentedViewController) top = top.presentedViewController;
        [top presentViewController:holder animated:YES completion:^{
            if(generation!=atomic_load(&playGeneration))return;
            __block int failedSeen=0, previousControl=-1, previousItemStatus=-1;
            __block float previousRate=-1;
            routeWatch=[NSTimer scheduledTimerWithTimeInterval:0.5 repeats:YES block:^(NSTimer *timer) {
                if(generation!=atomic_load(&playGeneration)){[timer invalidate];return;}
                healthSample(player,generation);
                AVPlayerItem *item=player.currentItem;
                if(previousControl!=(int)player.timeControlStatus || previousItemStatus!=(int)item.status || previousRate!=player.rate) {
                    playerNote(@"playback transition: generation %u rate %.1f control %ld item %ld", generation, player.rate, (long)player.timeControlStatus, (long)item.status);
                    previousControl=(int)player.timeControlStatus; previousItemStatus=(int)item.status; previousRate=player.rate;
                }
                BOOL failed=item.status==AVPlayerItemStatusFailed || player.status==AVPlayerStatusFailed;
                failedSeen=failed && !atomic_load(&compatBusy) ? failedSeen+1 : 0;
                // r37: a failure is final after 1.5 s, so the player's 1 s timer can first restart with the H.264 picture.
                if(failedSeen>=3){if(playbackStateFor(generation,-1,0))atomic_store(&healthReason,2);}
                else if(atomic_load(&airplayState)>=0 && player.timeControlStatus==AVPlayerTimeControlStatusPlaying && player.rate>0) {
                    BOOL resuming=!atomic_load(&playbackActive);
                    if(playbackStateFor(generation,1,1) && resuming) {
                        [AVAudioSession.sharedInstance setCategory:AVAudioSessionCategoryPlayback mode:AVAudioSessionModeMoviePlayback options:0 error:nil];
                        [AVAudioSession.sharedInstance setActive:YES error:nil];
                        keepUpdate();
                    }
                }
                kr_remux_player(holder.ticket,tvRoute(player));
            }];
            kr_remux_player(ticket,tvRoute(player));
            [player play];
            AVRoutePickerView *sheet = [[AVRoutePickerView alloc] initWithFrame:CGRectMake(0, 0, 1, 1)];
            sheet.prioritizesVideoDevices = YES;
            sheet.delegate=holder;
            [holder.view addSubview:sheet];
            // ISSUE-251: the add-on opens Apple's AirPlay list as soon as Play on TV starts; when a device was already
            // chosen there, the stream goes to it and the list is not opened a second time.
            BOOL chosen=NO;
            for (AVAudioSessionPortDescription *port in AVAudioSession.sharedInstance.currentRoute.outputs)
                if ([port.portType isEqualToString:AVAudioSessionPortAirPlay]) chosen=YES;
            if (!chosen) openSheet(sheet);
        }];
    });
}

// Real AirPlay video: Apple's player with external playback, then the device sheet. The TV keeps playing while
// Kodi is in the background (playback audio session). Apple's player handles MP4/MOV/HLS; r5 converts MKV, AVI,
// WebM and MPEG-TS on the phone first (and links whose bytes turn out not to be MP4).
__attribute__((visibility("default"))) int kodi_airplay_startup_budget(void) { return KR_STARTUP_SECONDS; }
// ISSUE-167 (build-229 log 5331b718): uploads to Google Drive ran at ~0.3 MB/s in total on a 115 Mbps Wi-Fi line,
// one lane or two, 5G or Wi-Fi alike, while nothing played: a limit inside the app, not the line. Python sends a body
// 16 KB at a time, each step waiting for the interpreter. This sends one HTTP request with the system's networking
// (NSURLSession: connection reuse, HTTP/2) while the caller's thread waits; ctypes releases the interpreter meanwhile.
// headers: "Name: value\n" lines. Returns the HTTP status, or -1 with the error in out_body. Redirects are not followed.
// Shared native HTTP transport. Results own their bytes: cancellation never borrows Python's freed buffer.
@interface KodiHTTPResult : NSObject
@property(nonatomic, strong) NSMutableData *data;
@property(nonatomic, strong) NSHTTPURLResponse *response;
@property(nonatomic, strong) NSError *error;
@property(nonatomic) NSUInteger limit;
@property(nonatomic, strong) dispatch_semaphore_t done;
@end
@implementation KodiHTTPResult
@end

@interface KodiHTTPNoRedirect : NSObject <NSURLSessionDataDelegate>
@property(nonatomic, strong) NSMutableDictionary<NSNumber *, KodiHTTPResult *> *pending;
@end
@implementation KodiHTTPNoRedirect
- (instancetype)init { if ((self=[super init])) _pending=[NSMutableDictionary dictionary]; return self; }
- (void)URLSession:(NSURLSession *)session task:(NSURLSessionTask *)task willPerformHTTPRedirection:(NSHTTPURLResponse *)response
        newRequest:(NSURLRequest *)request completionHandler:(void (^)(NSURLRequest *))completionHandler { completionHandler(nil); }
- (void)URLSession:(NSURLSession *)session dataTask:(NSURLSessionDataTask *)task didReceiveResponse:(NSURLResponse *)response
        completionHandler:(void (^)(NSURLSessionResponseDisposition))completionHandler {
    @synchronized(self) {
        KodiHTTPResult *r=self.pending[@(task.taskIdentifier)];
        if ([response isKindOfClass:NSHTTPURLResponse.class]) r.response=(NSHTTPURLResponse *)response;
        // Refuse ignored ranges before buffering an entire movie.
        BOOL huge=[task.originalRequest valueForHTTPHeaderField:@"Range"] && response.expectedContentLength>(long long)r.limit;
        if (huge) r.error=[NSError errorWithDomain:@"KodiHTTP" code:2 userInfo:nil];
        completionHandler(huge ? NSURLSessionResponseCancel : NSURLSessionResponseAllow);
    }
}
- (void)URLSession:(NSURLSession *)session dataTask:(NSURLSessionDataTask *)task didReceiveData:(NSData *)data {
    @synchronized(self) {
        KodiHTTPResult *r=self.pending[@(task.taskIdentifier)];
        if (!r) return;
        if (data.length>r.limit-r.data.length) {
            r.error=[NSError errorWithDomain:@"KodiHTTP" code:2 userInfo:nil]; [task cancel];
        } else if (!r.error) [r.data appendData:data];
    }
}
- (void)URLSession:(NSURLSession *)session task:(NSURLSessionTask *)task didCompleteWithError:(NSError *)error {
    KodiHTTPResult *r;
    @synchronized(self) {
        r=self.pending[@(task.taskIdentifier)];
        if (r && !r.error) r.error=error;
        [self.pending removeObjectForKey:@(task.taskIdentifier)];
    }
    if (r) dispatch_semaphore_signal(r.done);
}
@end
static KodiHTTPNoRedirect *kodiHTTPDelegate(void) {
    static KodiHTTPNoRedirect *delegate; static dispatch_once_t once;
    dispatch_once(&once, ^{ delegate=[KodiHTTPNoRedirect new]; }); return delegate;
}
static NSURLSession *kodiHTTPSession(void) {
    static NSURLSession *session; static dispatch_once_t once;
    dispatch_once(&once, ^{
        NSURLSessionConfiguration *c = [NSURLSessionConfiguration ephemeralSessionConfiguration];
        c.HTTPMaximumConnectionsPerHost = 6; c.timeoutIntervalForRequest = 60; c.timeoutIntervalForResource = 120;
        c.waitsForConnectivity=NO; c.URLCache=nil; c.HTTPCookieStorage=nil;
        session=[NSURLSession sessionWithConfiguration:c delegate:kodiHTTPDelegate() delegateQueue:nil];
    }); return session;
}
__attribute__((visibility("default"))) int kodi_http_send(const char *method, const char *url, const char *headers,
        const void *body, long long length, double timeout, char *out_headers, int out_headers_len,
        char *out_body, int out_body_len, int *out_body_used) {
    @autoreleasepool {
        if (out_body_used) *out_body_used=0;
        if (out_headers && out_headers_len>0) out_headers[0]=0;
        if (out_body && out_body_len>0) out_body[0]=0;
        NSURL *address=url ? [NSURL URLWithString:[NSString stringWithUTF8String:url]] : nil;
        if (!address || !([address.scheme isEqualToString:@"https"] || [address.scheme isEqualToString:@"http"]) ||
            length<0 || length>32LL*1024*1024 || out_body_len<0 || out_body_len>8*1024*1024) return -1;
        double budget=isfinite(timeout) && timeout>0 ? fmin(timeout,120.0) : 60.0;
        NSMutableURLRequest *request=[NSMutableURLRequest requestWithURL:address];
        request.HTTPMethod=method ? [NSString stringWithUTF8String:method] : @"GET";
        request.timeoutInterval=budget; request.cachePolicy=NSURLRequestReloadIgnoringLocalCacheData;
        if (headers) for (NSString *line in [[NSString stringWithUTF8String:headers] componentsSeparatedByString:@"\n"]) {
            NSRange colon=[line rangeOfString:@":"]; if (colon.location==NSNotFound) continue;
            NSString *name=[[line substringToIndex:colon.location] stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceCharacterSet];
            NSString *value=[[line substringFromIndex:colon.location+1] stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceCharacterSet];
            if (name.length) [request setValue:value forHTTPHeaderField:name];
        }
        KodiHTTPResult *result=[KodiHTTPResult new]; result.limit=(NSUInteger)out_body_len;
        result.data=[NSMutableData data]; result.done=dispatch_semaphore_create(0);
        NSData *payload=body && length>0 ? [NSData dataWithBytes:body length:(NSUInteger)length] : nil;
        NSURLSessionDataTask *task=payload ? [kodiHTTPSession() uploadTaskWithRequest:request fromData:payload]
                                          : [kodiHTTPSession() dataTaskWithRequest:request];
        KodiHTTPNoRedirect *delegate=kodiHTTPDelegate();
        @synchronized(delegate) { delegate.pending[@(task.taskIdentifier)]=result; }
        [task resume];
        long expired=dispatch_semaphore_wait(result.done,dispatch_time(DISPATCH_TIME_NOW,(int64_t)(budget*NSEC_PER_SEC)));
        if (expired) {
            [task cancel];
            if (out_body && out_body_len>0) snprintf(out_body,out_body_len,"request deadline reached");
            return -1;   // delegate/task retain their owned buffers until cancellation completes
        }
        if (result.error || !result.response) {
            if (out_body && out_body_len>0) snprintf(out_body,out_body_len,"request failed (%ld)",(long)result.error.code);
            return -1;
        }
        if (out_headers && out_headers_len>0) {
            NSMutableString *text=[NSMutableString string];
            for (id key in result.response.allHeaderFields) [text appendFormat:@"%@: %@\n",key,result.response.allHeaderFields[key]];
            if ([text lengthOfBytesUsingEncoding:NSUTF8StringEncoding]>=(NSUInteger)out_headers_len) return -1;
            snprintf(out_headers,out_headers_len,"%s",text.UTF8String ?: "");
        }
        if (out_body && result.data.length) memcpy(out_body,result.data.bytes,result.data.length);
        if (out_body_used) *out_body_used=(int)result.data.length;
        return (int)result.response.statusCode;
    }
}
static NSString *httpField(const char *fields,NSString *key) {
    NSString *text=[NSString stringWithUTF8String:fields ?: ""];
    for (NSString *line in [text componentsSeparatedByString:@"\n"]) {
        NSRange colon=[line rangeOfString:@":"]; if(colon.location==NSNotFound)continue;
        if([[line substringToIndex:colon.location] caseInsensitiveCompare:key]==NSOrderedSame)
            return [[line substringFromIndex:colon.location+1] stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceAndNewlineCharacterSet];
    } return nil;
}
// r53 (owner logs a0a4e492 + Speedtest, 115 Mbps up, copies at 1.4 MB/s; ISSUE-201): one piece used to be read
// whole from AllDebrid, then sent whole to Drive, then waited for Drive's answer: each side idle more than half the
// time. Now the piece streams: the Drive PUT starts at once and reads from a 1 MB pipe that the AllDebrid GET fills
// as its bytes arrive, so a lane runs at the slower side's speed instead of well under both. Nothing larger than the
// pipe is held in memory, so pieces may be large (256 MB): the per-piece round trips nearly vanish. Python asks
// kodi_http_copy_max (absent: 8 MB) and kodi_http_copy_streams (absent: the piece is read then sent).
#define KODI_HTTP_COPY_MAX (256*1024*1024)
__attribute__((visibility("default"))) int kodi_http_copy_max(void) { return KODI_HTTP_COPY_MAX; }
__attribute__((visibility("default"))) int kodi_http_copy_streams(void) { return 1; }
@interface KodiCopyLeg : NSObject
@property (nonatomic) BOOL isPut;
@property (nonatomic) long long offset, want, total, seen;
@property (nonatomic, strong) NSOutputStream *sink;
@property (nonatomic, strong) NSInputStream *source;
@property (nonatomic) BOOL gaveSource;
@property (nonatomic, strong) NSHTTPURLResponse *response;
@property (nonatomic, strong) NSMutableData *body;
@property (nonatomic, strong) NSError *error;
@property (nonatomic, strong) NSString *problem;
@property (nonatomic, strong) dispatch_semaphore_t done;
@end
@implementation KodiCopyLeg
@end
@interface KodiCopyDelegate : NSObject <NSURLSessionDataDelegate>
@property (nonatomic, strong) KodiCopyLeg *get, *put;
@end
@implementation KodiCopyDelegate
- (KodiCopyLeg *)legFor:(NSURLSessionTask *)task { return [task.taskDescription isEqualToString:@"put"] ? self.put : self.get; }
- (void)URLSession:(NSURLSession *)session task:(NSURLSessionTask *)task willPerformHTTPRedirection:(NSHTTPURLResponse *)response
        newRequest:(NSURLRequest *)request completionHandler:(void (^)(NSURLRequest *))completionHandler {
    // Only the GET follows redirects (AllDebrid's link to its file server): https only, and the source's
    // credentials never travel to another host.
    NSURL *old=task.originalRequest.URL, *next=request.URL;
    if ([task.taskDescription isEqualToString:@"put"] || ![next.scheme isEqualToString:@"https"] && [old.scheme isEqualToString:@"https"]) {
        completionHandler(nil); return;
    }
    NSMutableURLRequest *r=[request mutableCopy];
    if (![old.host isEqualToString:next.host]) { [r setValue:nil forHTTPHeaderField:@"Authorization"]; [r setValue:nil forHTTPHeaderField:@"Cookie"]; }
    completionHandler(r);
}
- (void)URLSession:(NSURLSession *)session dataTask:(NSURLSessionDataTask *)task didReceiveResponse:(NSURLResponse *)response
        completionHandler:(void (^)(NSURLSessionResponseDisposition))completionHandler {
    KodiCopyLeg *leg=[self legFor:task];
    leg.response=[response isKindOfClass:NSHTTPURLResponse.class] ? (NSHTTPURLResponse *)response : nil;
    if (!leg.isPut) {
        long long first=-1,last=-1,size=-1; int parsed=0; NSInteger status=leg.response.statusCode;
        NSString *range=leg.response.allHeaderFields[@"Content-Range"] ?: [leg.response valueForHTTPHeaderField:@"Content-Range"];
        const char *span=range.UTF8String ?: "";
        BOOL exact=status==206 && sscanf(span,"bytes %lld-%lld/%lld%n",&first,&last,&size,&parsed)==3 && !span[parsed] &&
                   first==leg.offset && last==leg.offset+leg.want-1 && size==leg.total;
        if (!(exact || (status==200 && leg.offset==0 && leg.want==leg.total))) {
            leg.problem=status>=300 ? @"source refused the range" : @"source answered another range";
            completionHandler(NSURLSessionResponseCancel); return;
        }
    }
    completionHandler(NSURLSessionResponseAllow);
}
- (void)URLSession:(NSURLSession *)session dataTask:(NSURLSessionDataTask *)task didReceiveData:(NSData *)data {
    KodiCopyLeg *leg=[self legFor:task];
    if (leg.isPut) { if (leg.body.length+data.length<=1024*1024) [leg.body appendData:data]; return; }
    if (leg.seen+(long long)data.length>leg.want) { leg.problem=@"source sent more than asked"; [task cancel]; return; }
    // Blocks this copy's own delegate queue until the PUT has room: the download never runs ahead of the upload by
    // more than the pipe.
    __block BOOL ok=YES;
    [data enumerateByteRangesUsingBlock:^(const void *bytes, NSRange range, BOOL *stop) {
        const uint8_t *p=bytes; NSUInteger left=range.length;
        while (left) {
            NSInteger wrote=[leg.sink write:p maxLength:left];
            if (wrote<=0) { ok=NO; *stop=YES; return; }
            p+=wrote; left-=(NSUInteger)wrote;
        }
    }];
    if (!ok) { leg.problem=@"upload stopped taking the piece"; [task cancel]; return; }
    leg.seen+=(long long)data.length;
}
- (void)URLSession:(NSURLSession *)session task:(NSURLSessionTask *)task
        needNewBodyStream:(void (^)(NSInputStream *))completionHandler {
    KodiCopyLeg *leg=self.put;
    if (leg.gaveSource) { completionHandler(nil); return; }   // a stream cannot be read twice: the PUT fails, Python asks Drive
    leg.gaveSource=YES; completionHandler(leg.source);
}
- (void)URLSession:(NSURLSession *)session task:(NSURLSessionTask *)task didCompleteWithError:(NSError *)error {
    KodiCopyLeg *leg=[self legFor:task];
    if (error && !leg.error) leg.error=error;
    if (!leg.isPut) [leg.sink close];   // the PUT sees the end of its body (short if the GET stopped early)
    dispatch_semaphore_signal(leg.done);
}
@end
// One resumable piece stays entirely native. Python keeps only status, offsets and the upload receipt.
__attribute__((visibility("default"))) int kodi_http_copy(const char *source,const char *source_headers,
        const char *target,const char *target_headers,long long offset,int count,long long total,double timeout,
        char *out_headers,int headers_size,char *out_body,int body_size,int *used,int *source_status) {
    @autoreleasepool {
        if(used)*used=0; if(source_status)*source_status=-1;
        if(out_headers && headers_size>0)out_headers[0]=0;
        if(out_body && body_size>0)out_body[0]=0;
        if(!source || !target || offset<0 || count<=0 || count>KODI_HTTP_COPY_MAX || total<=0 || offset>total || count>total-offset)return -1;
        NSURL *from=[NSURL URLWithString:[NSString stringWithUTF8String:source]], *to=[NSURL URLWithString:[NSString stringWithUTF8String:target]];
        if(!from || !to || !([from.scheme isEqualToString:@"https"] || [from.scheme isEqualToString:@"http"]) || ![to.scheme isEqualToString:@"https"])return -1;
        double budget=fmin(900.0,timeout>0?timeout:20.0);
        CFReadStreamRef readStream=NULL; CFWriteStreamRef writeStream=NULL;
        CFStreamCreateBoundPair(kCFAllocatorDefault,&readStream,&writeStream,1024*1024);
        if(!readStream || !writeStream){ if(readStream)CFRelease(readStream); if(writeStream)CFRelease(writeStream); return -1; }
        NSInputStream *pipeIn=(__bridge_transfer NSInputStream *)readStream; NSOutputStream *pipeOut=(__bridge_transfer NSOutputStream *)writeStream;
        [pipeOut open];
        KodiCopyLeg *get=[KodiCopyLeg new], *put=[KodiCopyLeg new];
        get.offset=offset; get.want=count; get.total=total; get.sink=pipeOut; get.done=dispatch_semaphore_create(0);
        put.isPut=YES; put.source=pipeIn; put.body=[NSMutableData data]; put.done=dispatch_semaphore_create(0);
        KodiCopyDelegate *delegate=[KodiCopyDelegate new]; delegate.get=get; delegate.put=put;
        NSURLSessionConfiguration *c=[NSURLSessionConfiguration ephemeralSessionConfiguration];
        c.timeoutIntervalForRequest=60; c.timeoutIntervalForResource=budget; c.waitsForConnectivity=NO; c.URLCache=nil; c.HTTPCookieStorage=nil;
        NSOperationQueue *queue=[NSOperationQueue new]; queue.maxConcurrentOperationCount=1;   // this copy's callbacks, in order
        NSURLSession *session=[NSURLSession sessionWithConfiguration:c delegate:delegate delegateQueue:queue];
        void (^headersFrom)(NSMutableURLRequest *, const char *)=^(NSMutableURLRequest *request, const char *text) {
            if (!text) return;
            for (NSString *line in [[NSString stringWithUTF8String:text] componentsSeparatedByString:@"\n"]) {
                NSRange colon=[line rangeOfString:@":"]; if (colon.location==NSNotFound) continue;
                NSString *name=[[line substringToIndex:colon.location] stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceCharacterSet];
                NSString *value=[[line substringFromIndex:colon.location+1] stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceCharacterSet];
                if (name.length) [request setValue:value forHTTPHeaderField:name];
            }
        };
        NSMutableURLRequest *up=[NSMutableURLRequest requestWithURL:to];
        up.HTTPMethod=@"PUT"; up.cachePolicy=NSURLRequestReloadIgnoringLocalCacheData; headersFrom(up,target_headers);
        [up setValue:[NSString stringWithFormat:@"%d",count] forHTTPHeaderField:@"Content-Length"];
        [up setValue:[NSString stringWithFormat:@"bytes %lld-%lld/%lld",offset,offset+count-1,total] forHTTPHeaderField:@"Content-Range"];
        NSMutableURLRequest *down=[NSMutableURLRequest requestWithURL:from];
        down.cachePolicy=NSURLRequestReloadIgnoringLocalCacheData; headersFrom(down,source_headers);
        [down setValue:[NSString stringWithFormat:@"bytes=%lld-%lld",offset,offset+count-1] forHTTPHeaderField:@"Range"];
        [down setValue:@"identity" forHTTPHeaderField:@"Accept-Encoding"];
        NSURLSessionUploadTask *putTask=[session uploadTaskWithStreamedRequest:up]; putTask.taskDescription=@"put";
        NSURLSessionDataTask *getTask=[session dataTaskWithRequest:down]; getTask.taskDescription=@"get";
        [putTask resume]; [getTask resume];
        dispatch_time_t until=dispatch_time(DISPATCH_TIME_NOW,(int64_t)(budget*NSEC_PER_SEC));
        long late=dispatch_semaphore_wait(get.done,until);
        if (late) { [getTask cancel]; [putTask cancel]; [session invalidateAndCancel];
            if(out_body && body_size>0)snprintf(out_body,body_size,"piece deadline reached"); return -1; }
        if(source_status)*source_status=get.response ? (int)get.response.statusCode : -1;
        if (get.problem || get.error || get.seen!=count) {
            // A short or refused source: the PUT ends with less than it announced and fails; Python asks Drive what it kept.
            [putTask cancel]; dispatch_semaphore_wait(put.done,dispatch_time(DISPATCH_TIME_NOW,5*NSEC_PER_SEC));
            [session invalidateAndCancel];
            if(out_body && body_size>0)snprintf(out_body,body_size,"%s",(get.problem ?: @"source range was not read completely").UTF8String);
            return -1;
        }
        late=dispatch_semaphore_wait(put.done,until);
        [session finishTasksAndInvalidate];
        if (late) { [putTask cancel]; if(out_body && body_size>0)snprintf(out_body,body_size,"Drive answer deadline reached"); return -1; }
        if (put.error || !put.response) { if(out_body && body_size>0)snprintf(out_body,body_size,"upload failed (%ld)",(long)put.error.code); return -1; }
        if (out_headers && headers_size>0) {
            NSMutableString *text=[NSMutableString string];
            for (id key in put.response.allHeaderFields) [text appendFormat:@"%@: %@\n",key,put.response.allHeaderFields[key]];
            if ([text lengthOfBytesUsingEncoding:NSUTF8StringEncoding]>=(NSUInteger)headers_size) return -1;
            snprintf(out_headers,headers_size,"%s",text.UTF8String ?: "");
        }
        if (out_body && put.body.length) {
            NSUInteger n=MIN(put.body.length,(NSUInteger)body_size);
            memcpy(out_body,put.body.bytes,n); if(used)*used=(int)n;
        }
        return (int)put.response.statusCode;
    }
}
__attribute__((visibility("default"))) int kodi_http_reads(void) { return 1; }

__attribute__((visibility("default"))) void kodi_airplay_play(const char *url, const char *title) {
    os_unfair_lock_lock(&ownershipLock);
    unsigned generation=atomic_fetch_add(&playGeneration,1)+1;
    atomic_store(&playbackActive,0);atomic_store(&compatBusy,0);
    atomic_store(&healthGeneration,(int)generation);atomic_store(&healthReason,0);
    atomic_store(&healthPosition,0);atomic_store(&healthDuration,0);atomic_store(&healthUpdated,0);
    atomic_store(&healthExternal,0);atomic_store(&healthError,0);atomic_store(&healthDomain,0);
    NSString *link = url ? [NSString stringWithUTF8String:url] : nil;
    NSString *name = title ? [NSString stringWithUTF8String:title] : @"";
    atomic_store(&airplayState, 0); // before returning, so a caller polling kodi_airplay_state() never sees the last result
    setNote(nil);
    BOOL direct = !link || kr_remux_kind(url) == KR_DIRECT;
    unsigned previous=atomic_load(&remuxTicket);
    unsigned ticket=kr_remux_begin(direct ? 0 : 1);atomic_store(&remuxTicket,ticket);
    os_unfair_lock_lock(&noteLock);  // Python calls from its own thread; the player's timer reads it on the main thread
    free(remuxSource); remuxSource = direct ? NULL : strdup(url);
    os_unfair_lock_unlock(&noteLock);
    os_unfair_lock_unlock(&ownershipLock);
    if (direct) { stopRemuxFor(previous); presentPlayer(link, name, NO, generation,ticket); return; }
    char *copy = strdup(url);
    dispatch_async(remuxQueue(), ^{
        if(generation!=atomic_load(&playGeneration)){free(copy);return;}
        char playlist[512] = "";
        int r = kr_remux_start_for(ticket,copy, 1, 0, playlist, sizeof playlist);
        if(r==KR_READY)r=kr_remux_prime_for(ticket,atomic_load(&pendingStart));
        free(copy);
        if (generation != atomic_load(&playGeneration)) return;
        if (r == KR_READY) { playerNote(@"stream ready (see server endpoint)"); presentPlayer(@(playlist), name, YES, generation,ticket); }
        else if (r == KR_NOT_NEEDED) presentPlayer(link, name, NO, generation,ticket);
        else {
            const char *m = kr_remux_message();
            NSString *why = m && *m ? @(m) : @"AirPlay could not convert this video.";
            setNote(why);
            NSLog(@"KodiAirPlay: %@", why);
            playbackStateFor(generation,-1,0);
        }
    });
}

// r10: the subtitles the next kodi_airplay_play burns into the picture a TV gets converted: Kodi's subtitle stream
// number (ordinal >= 0; past the file's own subtitles it is Kodi's external one, `file`), -1 none, -2 automatic (the
// file's forced / default text subtitle, else language `lang`, ISO 639-2). Changing them means playing again.
__attribute__((visibility("default"))) void kodi_airplay_subtitles(int ordinal, const char *file, const char *lang) {
    kr_remux_set_subtitles(ordinal, file, lang);
}

// r40 (owner, build 203: "work on any tv thats connected to the same wifi"): the phone's server for a TV that plays
// links itself (Roku with Media Assistant, Chromecast / Google TV, DLNA): the same playlist the Apple TV gets
// (prepared movies as byte ranges, other files remuxed), on the Wi-Fi address, without Apple's player. Drive's and
// Elementum's own helpers answer on 127.0.0.1 only, so a TV could never open Kodi's link. Blocks while the source
// opens (a few seconds); returns KR_READY with the link in out, KR_NOT_NEEDED (an HLS source: use it as it is) or
// KR_FAILED (kodi_airplay_message says why). compat 1: the picture as H.264 (for a TV without HEVC). The server
// runs until kodi_airplay_close or the next play/serve.
__attribute__((visibility("default"))) int kodi_airplay_serve(const char *url, int compat, char *out, int outlen) {
    if (out && outlen > 0) *out = 0;
    if (!url || !*url) return KR_FAILED;
    os_unfair_lock_lock(&ownershipLock);
    atomic_fetch_add(&playGeneration,1);   // an open Apple player from an earlier AirPlay stops counting
    atomic_store(&playbackActive,0);atomic_store(&compatBusy,0);atomic_store(&airplayState,0);
    unsigned ticket=kr_remux_begin(1);atomic_store(&remuxTicket,ticket);
    os_unfair_lock_lock(&noteLock);free(remuxSource);remuxSource=NULL;os_unfair_lock_unlock(&noteLock);
    os_unfair_lock_unlock(&ownershipLock);
    setNote(nil);
    int r = kr_remux_start_for(ticket, url, 1, compat == KR_COMPAT_ROKU_COPY ? KR_COMPAT_ROKU_COPY : compat == KR_COMPAT_ROKU_SAFE ? KR_COMPAT_ROKU_SAFE : compat ? 1 : 0, out, outlen);
    if(r==KR_READY && (compat==KR_COMPAT_ROKU_SAFE || compat==KR_COMPAT_ROKU_COPY))r=kr_remux_prime_for(ticket,atomic_exchange(&pendingStart,0.0));
    if(r!=KR_READY && out && outlen>0)*out=0;
    playerNote(@"served for a TV's own player: result %d", r);
    return r;
}

// r41 (ISSUE-138, owner's build-209 log: a Roku with Media Assistant read the prepared playlists and the init, then
// nothing): the same server for a Roku's own player, but a prepared movie is remuxed instead of served as-is: the
// picture copied (no conversion), 6-s segments, the audio as its own rendition. Roku's streaming specifications do
// not support CMAF HLS with audio and video muxed together and recommend 4-6 s chunks; the prepared fragments carry
// both and run up to 70 s. Same results as kodi_airplay_serve.
__attribute__((visibility("default"))) int kodi_airplay_serve_segmented(const char *url, char *out, int outlen) {
    if (out && outlen > 0) *out = 0;
    if (!url || !*url) return KR_FAILED;
    os_unfair_lock_lock(&ownershipLock);
    atomic_fetch_add(&playGeneration,1);
    atomic_store(&playbackActive,0);atomic_store(&compatBusy,0);atomic_store(&airplayState,0);
    unsigned ticket=kr_remux_begin(1);atomic_store(&remuxTicket,ticket);
    os_unfair_lock_lock(&noteLock);free(remuxSource);remuxSource=NULL;os_unfair_lock_unlock(&noteLock);
    os_unfair_lock_unlock(&ownershipLock);
    setNote(nil);
    int r = kr_remux_start_for(ticket, url, 1, KR_COMPAT_SEGMENTED, out, outlen);
    if(r==KR_READY)r=kr_remux_prime_for(ticket,atomic_exchange(&pendingStart,0.0));
    if(r!=KR_READY && out && outlen>0)*out=0;
    playerNote(@"served in segments for a TV's own player: result %d", r);
    return r;
}

// r39: Kodi's position in seconds; the next kodi_airplay_play starts the TV there (0: from the start).
__attribute__((visibility("default"))) int kodi_airplay_serve_copy(const char *url, char *out, int outlen) {
    return kodi_airplay_serve(url, KR_COMPAT_ROKU_COPY, out, outlen);
}

__attribute__((visibility("default"))) void kodi_airplay_start_at(double seconds) {
    atomic_store(&pendingStart, isfinite(seconds) && seconds > 0 ? seconds : 0.0);
}

// Setting airplay_sdr_copy_for_hdr (default on; Python sets it before each send): an HDR10 film is offered to every receiver as H.264 SDR.
__attribute__((visibility("default"))) void kodi_airplay_sdr_for_hdr(int on) {
    kr_remux_set_sdr_for_hdr(on);
}

// r5: why AirPlay could not play the last stream ("" when it could). Returns the length written.
__attribute__((visibility("default"))) int kodi_airplay_message(char *buf, int len) {
    if (!buf || len <= 0) return 0;
    os_unfair_lock_lock(&noteLock);
    snprintf(buf, (size_t)len, "%s", remuxNote);
    os_unfair_lock_unlock(&noteLock);
    return (int)strlen(buf);
}

// r6: what happened since the last call, for kodi.log: Apple's player events, then the remuxer's lines (variant
// CODECS, receiver User-Agent, requests with status, bytes and ms, errors). Newline-separated; what does not fit
// waits for the next call. Returns the length written.
__attribute__((visibility("default"))) int kodi_airplay_log(char *buf, int len) {
    if (!buf || len <= 0) return 0;
    buf[0] = 0;
    size_t used = 0;
    os_unfair_lock_lock(&noteLock);
    while (playerLines.count) {
        const char *line = playerLines.firstObject.UTF8String ?: "";
        size_t n = strlen(line);
        if (used + n + 2 > (size_t)len) break;
        memcpy(buf + used, line, n); used += n; buf[used++] = '\n'; buf[used] = 0;
        [playerLines removeObjectAtIndex:0];
    }
    os_unfair_lock_unlock(&noteLock);
    if ((int)used < len - 1) used += (size_t)kr_remux_log(buf + used, len - (int)used);
    return (int)used;
}

// r3: 1 once Apple's player has the stream, -1 if it could not open it, 0 before either (or when idle).
__attribute__((visibility("default"))) int kodi_airplay_state(void) {
    atomic_store(&kodiPolledAt, NSProcessInfo.processInfo.systemUptime);
    return atomic_load(&airplayState);
}

__attribute__((visibility("default"))) int kodi_airplay_active(void) { return atomic_load(&playbackActive); }

__attribute__((visibility("default"))) int kodi_airplay_network(char *buf, int len) {
    return kr_remux_network(buf,len);
}

__attribute__((visibility("default"))) void kodi_airplay_settings(void) {
    dispatch_async(dispatch_get_main_queue(), ^{
        NSURL *url=[NSURL URLWithString:UIApplicationOpenSettingsURLString];
        [UIApplication.sharedApplication openURL:url options:@{} completionHandler:^(BOOL opened) {
            NSLog(@"KodiAirPlay: app Settings %@",opened ? @"opened" : @"could not open");
        }];
    });
}

// r3: closes Apple's player (after it failed, so Kodi can carry on).
__attribute__((visibility("default"))) void kodi_airplay_close(void) {
    int noReason=0;atomic_compare_exchange_strong(&healthReason,&noReason,3);
    os_unfair_lock_lock(&ownershipLock);
    unsigned generation=atomic_fetch_add(&playGeneration,1)+1;
    unsigned ticket=atomic_load(&remuxTicket);
    atomic_store(&playbackActive,0);
    atomic_store(&airplayState,0);
    os_unfair_lock_unlock(&ownershipLock);
    stopRemuxFor(ticket);
    dispatch_async(dispatch_get_main_queue(), ^{
        if (generation != atomic_load(&playGeneration)) return;
        [airplayWatch invalidate];
        airplayWatch = nil;
        [stallWatch invalidate]; stallWatch = nil;
        [routeWatch invalidate];routeWatch=nil;
        clearPlaybackObservers();
        [airplayController.player pause];
        // With a message open on the player, dismissing the holder alone would take only the message away.
        UIViewController *from = airplayHolder.presentedViewController ? airplayHolder.presentingViewController : airplayHolder;
        [from dismissViewControllerAnimated:YES completion:nil];
        airplayHolder = nil;
        airplayController = nil;
    });
}

// r3: background downloads. iOS suspends an app a few seconds after it leaves the screen unless it plays sound
// (Kodi's Info.plist has the audio background mode). While Python says a download or upload has work and the app is
// in the background, play one second of silence on a loop, mixed with other apps so their sound carries on.
static AVAudioPlayer *keepPlayer;
static BOOL keepWanted, keepInBackground, keepSaved;
static BOOL keepInterrupted=NO;
// r51 (owner log ed63fe73, build 317: "audio interrupted by iOS" at 13:18, back only when Kodi was opened 62 min later;
// meanwhile iOS throttled the app and a Drive copy crawled at 1 MB pieces): iOS often never sends "interruption ended",
// and keepUpdate refused every restart while interrupted. Now, while work waits in the background, the mixable silence
// is tried again KEEP_RETRY_S after the interruption and every KEEP_RETRY_S after that (another app's sound may go on:
// MixWithOthers plays beside it); a try that iOS refuses leaves it interrupted until the next one.
static NSTimeInterval keepInterruptedAt=0, keepRetriedAt=0;
#define KEEP_RETRY_S 10.0
#define KEEP_FIRST_RETRY_S 15.0
static atomic_int keepState=0;
static AVAudioSessionCategory keepCategory;
static AVAudioSessionMode keepMode;
static AVAudioSessionCategoryOptions keepOptions;

static NSData *silence(void) {
    // 16-bit mono PCM WAV, 8 kHz, one second of zeros (little-endian, as on every iPhone).
    const uint32_t rate = 8000, bytes = rate * 2, riff = 36 + bytes, fmtSize = 16, byteRate = rate * 2;
    const uint16_t pcm = 1, mono = 1, align = 2, bits = 16;
    NSMutableData *wav = [NSMutableData dataWithLength:44 + bytes];
    uint8_t *b = wav.mutableBytes;
    memcpy(b, "RIFF", 4); memcpy(b + 4, &riff, 4); memcpy(b + 8, "WAVEfmt ", 8); memcpy(b + 16, &fmtSize, 4);
    memcpy(b + 20, &pcm, 2); memcpy(b + 22, &mono, 2); memcpy(b + 24, &rate, 4); memcpy(b + 28, &byteRate, 4);
    memcpy(b + 32, &align, 2); memcpy(b + 34, &bits, 2); memcpy(b + 36, "data", 4); memcpy(b + 40, &bytes, 4);
    return wav;
}

static void keepUpdate(void) {
    // Main thread only.
    AVAudioSession *session = AVAudioSession.sharedInstance;
    if(atomic_load(&playbackActive)) {
        // AVPlayer's playback/movie session owns AirPlay through lock/background. A download's silent-audio
        // helper must never replace it with a mixable/default session or restore a previous category over it.
        [keepPlayer stop];keepSaved=NO;atomic_store(&keepState,3);return;
    }
    BOOL retrying=NO;
    if(keepInterrupted){
        NSTimeInterval now=NSProcessInfo.processInfo.systemUptime;
        if(!(keepWanted && keepInBackground) || now-keepInterruptedAt<KEEP_FIRST_RETRY_S || now-keepRetriedAt<KEEP_RETRY_S){
            atomic_store(&keepState,-2);return;
        }
        keepRetriedAt=now;keepInterrupted=NO;retrying=YES;[keepPlayer stop];
    }
    const BOOL run = keepWanted && keepInBackground;
    if(!keepInBackground)atomic_store(&keepState,keepWanted?1:0);
    if (run && !keepPlayer.playing) {
        if (!keepSaved) {
            keepCategory = session.category; keepMode = session.mode; keepOptions = session.categoryOptions; keepSaved = YES;
        }
        NSError *error = nil;
        [session setCategory:AVAudioSessionCategoryPlayback mode:AVAudioSessionModeDefault
                     options:AVAudioSessionCategoryOptionMixWithOthers error:&error];
        [session setActive:YES error:&error];
        if (!keepPlayer) {
            keepPlayer = [[AVAudioPlayer alloc] initWithData:silence() error:&error];
            keepPlayer.numberOfLoops = -1;
        }
        BOOL playing = [keepPlayer prepareToPlay] && [keepPlayer play];
        if(retrying && !playing){keepInterrupted=YES;atomic_store(&keepState,-2);return;}   // r51: try again later
        atomic_store(&keepState,playing?2:-1);
        NSLog(@"KodiAirPlay: staying awake in the background for a download or upload: %@", playing ? @"yes" : error);
    } else if (!run && (keepPlayer.playing || keepSaved)) {
        atomic_store(&keepState,keepWanted?1:0);
        [keepPlayer stop];
        if (keepSaved) [session setCategory:keepCategory mode:keepMode options:keepOptions error:nil];
        keepSaved = NO;
        NSLog(@"KodiAirPlay: background keep-alive stopped");
    }
}

__attribute__((visibility("default"))) void kodi_background_keep(int on) {
    dispatch_async(dispatch_get_main_queue(), ^{
        static dispatch_once_t once;
        dispatch_once(&once, ^{
            NSNotificationCenter *center = NSNotificationCenter.defaultCenter;
            keepInBackground = UIApplication.sharedApplication.applicationState == UIApplicationStateBackground;
            // r28 (build-181 log: "audio interrupted by iOS" at 17:45 and the silence never came back): iOS often sends
            // no "interruption ended", so leaving or reopening Kodi tries the silence again instead of waiting for it.
            [center addObserverForName:UIApplicationDidEnterBackgroundNotification object:nil queue:NSOperationQueue.mainQueue
                            usingBlock:^(NSNotification *note) { keepInBackground = YES; keepInterrupted = NO; keepUpdate(); }];
            [center addObserverForName:UIApplicationWillEnterForegroundNotification object:nil queue:NSOperationQueue.mainQueue
                            usingBlock:^(NSNotification *note) { keepInBackground = NO; keepInterrupted = NO; keepUpdate(); }];
            // A phone call or another app's sound stops the silence; start it again when that ends.
            [center addObserverForName:AVAudioSessionInterruptionNotification object:nil queue:NSOperationQueue.mainQueue
                            usingBlock:^(NSNotification *note) {
                if ([note.userInfo[AVAudioSessionInterruptionTypeKey] unsignedIntegerValue] == AVAudioSessionInterruptionTypeBegan) {
                    keepInterrupted=YES;keepInterruptedAt=NSProcessInfo.processInfo.systemUptime;keepRetriedAt=0;
                    [keepPlayer stop];atomic_store(&keepState,-2);
                } else if ([note.userInfo[AVAudioSessionInterruptionTypeKey] unsignedIntegerValue] == AVAudioSessionInterruptionTypeEnded) {
                    keepInterrupted=NO;
                    [keepPlayer stop];
                    if(atomic_load(&playbackActive) && ([note.userInfo[AVAudioSessionInterruptionOptionKey] unsignedIntegerValue]&AVAudioSessionInterruptionOptionShouldResume)) {
                        [AVAudioSession.sharedInstance setActive:YES error:nil];
                        [airplayController.player play];
                    }
                    keepUpdate();
                }
            }];
        });
        keepWanted = on != 0;
        keepUpdate();
    });
}

__attribute__((visibility("default"))) int kodi_background_state(void) { return atomic_load(&keepState); }

// Opens the "AirPlay & Bluetooth devices" sheet as if the button had been tapped.
__attribute__((visibility("default"))) void kodi_airplay_open(void) {
    dispatch_async(dispatch_get_main_queue(), ^{
        AVRoutePickerView *view = ensurePicker();
        for (UIView *subview in view.subviews) {
            if ([subview isKindOfClass:UIButton.class]) {
                [(UIButton *)subview sendActionsForControlEvents:UIControlEventTouchUpInside];
                return;
            }
        }
    });
}
OBJC
FW="$OUT/KodiAirPlay.framework"; rm -rf "$FW"; mkdir -p "$FW"
# The remuxer (C) for iPhoneOS, against the remux-only FFmpeg.
CC_IOS=(xcrun --sdk iphoneos clang -arch arm64 -isysroot "$SDK" -miphoneos-version-min=$MIN_IOS -O2 -std=gnu11 -I"$FF/include" -I"$ASS/include")
OBJS=()
for c in "$REMUX"/src/*.c "$REMUX"/gmplayer/*.c; do
  [[ "$(basename "$c")" == kr_upscale_stub.c ]] && continue   # r48: the phone has the real engine (kr_upscale.m)
  o="$WORK/$(basename "${c%.c}").o"; "${CC_IOS[@]}" -c "$c" -o "$o"; OBJS+=("$o")
done
# r48: Apple's super resolution (Objective-C, ARC).
xcrun --sdk iphoneos clang -arch arm64 -isysroot "$SDK" -miphoneos-version-min=$MIN_IOS -O2 -fobjc-arc -fmodules \
  -I"$FF/include" -I"$REMUX/src" -c "$REMUX/src/kr_upscale.m" -o "$WORK/kr_upscale.o"
OBJS+=("$WORK/kr_upscale.o")
# ISSUE-347: Apple's speech recognition (on the phone only) for the subtitle speech check (Objective-C, ARC).
xcrun --sdk iphoneos clang -arch arm64 -isysroot "$SDK" -miphoneos-version-min=$MIN_IOS -O2 -fobjc-arc -fmodules \
  -I"$FF/include" -I"$REMUX/src" -c "$REMUX/src/kr_speech.m" -o "$WORK/kr_speech_objc.o"   # not kr_speech.o: that is kr_speech.c's
OBJS+=("$WORK/kr_speech_objc.o")
# Only Kodi's entry points are exported: Kodi has its own FFmpeg, these copies stay private to the framework.
printf '_kodi_airplay_show\n_kodi_airplay_open\n_kodi_airplay_play\n_kodi_airplay_state\n_kodi_airplay_close\n_kodi_airplay_message\n_kodi_airplay_log\n_kodi_airplay_subtitles\n_kodi_background_keep\n_kodi_background_state\n_kodi_airplay_prepare\n_kodi_airplay_probe\n_kodi_airplay_prepare_streams\n_kodi_airplay_prepare_keep_image_subs\n_kodi_airplay_prepare_keep_dvd_subs\n_kodi_airplay_prepare_to\n_kodi_airplay_verify\n_kodi_airplay_prepare_hdr\n_kodi_airplay_probe_ex\n_kodi_airplay_prepare_audio_languages\n_kodi_airplay_prepare_background\n_kodi_airplay_prepare_subtitle_languages\n_kodi_airplay_prepare_marks\n_kodi_airplay_prepare_resume\n_kodi_airplay_start_at\n_kodi_airplay_serve\n_kodi_airplay_serve_segmented\n_kodi_airplay_sdr_for_hdr\n' > "$WORK/exports"
printf '_kodi_http_copy_max\n_kodi_http_copy_streams\n_kodi_http_copy\n_kodi_http_reads\n_kodi_airplay_serve_copy\n_kodi_airplay_network\n_kodi_airplay_settings\n_kodi_airplay_active\n_kodi_airplay_health\n_kodi_airplay_startup_budget\n_kodi_http_send\n' >> "$WORK/exports"
printf '_kodi_airplay_prepare_upscale\n_kodi_airplay_upscale_support\n_kodi_airplay_upscale_model\n_kodi_device_state\n' >> "$WORK/exports"   # r48
printf '_kodi_speech_words\n_kodi_speech_authorize\n_kodi_speech_state\n' >> "$WORK/exports"   # ISSUE-347 (r62)
printf '_kodi_thumbs_open\n_kodi_thumbs_open2\n_kodi_thumbs_frame\n_kodi_thumbs_fill\n_kodi_thumbs_stop\n_kodi_thumbs_resume\n_kodi_thumbs_close\n' >> "$WORK/exports"   # r74: the seek bar's preview strip session (kr_thumbs.c)
xcrun --sdk iphoneos clang -arch arm64 -isysroot "$SDK" -miphoneos-version-min=$MIN_IOS -fobjc-arc -O2 -dynamiclib \
  -install_name @rpath/KodiAirPlay.framework/KodiAirPlay -framework UIKit -framework AVKit -framework AVFoundation -framework CoreGraphics -framework CoreMedia \
  -framework VideoToolbox -framework CoreVideo -framework CoreText -framework Metal -framework Speech \
  -I"$REMUX/src" -Wl,-exported_symbols_list,"$WORK/exports" \
  -o "$FW/KodiAirPlay" "$WORK/KodiAirPlay.m" "${OBJS[@]}" \
  "$ASS/lib/libass.a" "$ASS/lib/libharfbuzz.a" "$ASS/lib/libfribidi.a" "$ASS/lib/libfreetype.a" -lc++ \
  "$FF/lib/libavformat.a" "$FF/lib/libavcodec.a" "$FF/lib/libdav1d.a" "$FF/lib/libswscale.a" "$FF/lib/libswresample.a" "$FF/lib/libavutil.a" \
  -framework Security -framework CoreFoundation -lz -liconv
cp "$REMUX/THIRD-PARTY-NOTICES" "$FW/THIRD-PARTY-NOTICES"; cp "$FF/FFMPEG-CONFIG.txt" "$FW/FFMPEG-CONFIG.txt"
cp "$REMUX/LICENSE-LGPL-2.1" "$FW/LICENSE-LGPL-2.1"
cp "$ASS/LIBASS-CONFIG.txt" "$FW/LIBASS-CONFIG.txt"
cp "$FF/DAV1D-CONFIG.txt" "$FF/DAV1D-LICENSE.txt" "$FF/ffmpeg-mov-pts.patch" "$FW/"
cp "$FF/ffmpeg-dovi-padding.patch" "$FF/ffmpeg-mov-trun-cts.patch" "$FF/ffmpeg-mkv-skip-attachments.patch" "$FW/"
cat > "$FW/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>KodiAirPlay</string>
<key>CFBundleIdentifier</key><string>org.kodi-ios.airplay</string>
<key>CFBundleName</key><string>KodiAirPlay</string>
<key>CFBundlePackageType</key><string>FMWK</string>
<key>CFBundleShortVersionString</key><string>1.0</string>
<key>CFBundleVersion</key><string>1</string>
<key>CFBundleSupportedPlatforms</key><array><string>iPhoneOS</string></array>
<key>MinimumOSVersion</key><string>$MIN_IOS</string>
</dict></plist>
PLIST
nm -gU "$FW/KodiAirPlay" | grep -E ' _kodi_(airplay_(show|open|play|state|close|message|log|network|settings|active|subtitles|prepare|probe|prepare_streams|prepare_keep_image_subs|prepare_keep_dvd_subs|prepare_to|verify|prepare_hdr|probe_ex|prepare_audio_languages|prepare_background|prepare_subtitle_languages|prepare_marks|prepare_resume)|background_(keep|state))$'
# r14: prepare_streams is what tells the setup add-on it may stream from Drive instead of downloading first.
# r15: prepare_keep_image_subs keeps Blu-ray picture subtitles in .sup files beside the MP4 (Interstellar, build 160).
[[ "$(nm -gU "$FW/KodiAirPlay" | grep -cE ' _kodi_(airplay_(show|open|play|state|close|message|log|network|settings|active|subtitles|prepare|probe|prepare_streams|prepare_keep_image_subs|prepare_keep_dvd_subs|prepare_to|verify|prepare_hdr|probe_ex|prepare_audio_languages|prepare_background|prepare_subtitle_languages|prepare_marks|prepare_resume|start_at|serve|serve_segmented)|background_(keep|state))$')" == 30 ]] || { echo 'missing exports' >&2; exit 1; }
# ISSUE-161: r44 defined these but did not export them, so the controller fell back to 60 s and lost the health log.
nm -gU "$FW/KodiAirPlay" | grep -E ' _kodi_(airplay_(health|startup_budget)|http_send)$'
[[ "$(nm -gU "$FW/KodiAirPlay" | grep -cE ' _kodi_(airplay_(health|startup_budget)|http_send)$')" == 3 ]] || { echo 'startup budget/health/http_send not exported' >&2; exit 1; }
! nm -gU "$FW/KodiAirPlay" | grep -E ' _(av|avformat|avcodec|swr|sws|kr|gm|ass|FT|hb|fribidi)_' || { echo 'FFmpeg symbols exported: they would clash with Kodi (libass too)' >&2; exit 1; }
# r10: libass and the burn-in path are linked in (private).
[[ "$(nm "$FW/KodiAirPlay" | grep -cE ' [tT] _(ass_render_frame|kr_subs_blend|kr_video_burn|kr_remux_set_subtitles|hb_shape|FT_Init_FreeType|fribidi_get_par_embedding_levels_ex)$')" == 7 ]] || { echo 'r10 libass burn-in missing' >&2; exit 1; }
# r8: the per-receiver picture and the TV's segment count are linked in (private to the framework, not exported).
[[ "$(nm "$FW/KodiAirPlay" | grep -cE ' [tT] _kr_remux_(third_party_receiver|served_external|compat_clients)$')" == 3 ]] || { echo 'r8 remuxer missing' >&2; exit 1; }
[[ "$(nm "$FW/KodiAirPlay" | grep -cE ' [tT] _(kr_dovi_convert|kr_source_set_interrupt|kr_video_subtitle_scan_end)$')" == 3 ]] || { echo 'AirPlay RPU/seek source fixes missing' >&2; exit 1; }
# r48: the upscaler's entry points are exported and Apple's super resolution classes are linked (weakly, iOS 26+).
nm -gU "$FW/KodiAirPlay" | grep -E ' _kodi_(airplay_(prepare_upscale|upscale_support|upscale_model)|device_state)$'
[[ "$(nm -gU "$FW/KodiAirPlay" | grep -cE ' _kodi_(airplay_(prepare_upscale|upscale_support|upscale_model)|device_state)$')" == 4 ]] || { echo 'r48 upscale exports missing' >&2; exit 1; }
nm -m "$FW/KodiAirPlay" | grep -E '_OBJC_CLASS_\$_VT(LowLatency)?SuperResolutionScaler(Configuration|Parameters)'
[[ "$(nm -m "$FW/KodiAirPlay" | grep -E 'weak external _OBJC_CLASS_\$_VT(SuperResolutionScalerConfiguration|SuperResolutionScalerParameters|LowLatencySuperResolutionScalerConfiguration|LowLatencySuperResolutionScalerParameters|FrameProcessor|FrameProcessorFrame)' | wc -l | tr -d ' ')" -ge 6 ]] || { echo 'r48 super resolution classes not weak-linked' >&2; exit 1; }
[[ "$(nm "$FW/KodiAirPlay" | grep -cE ' [tT] _(kr_upscale_open|kr_upscale_frame|kr_video_set_upscale)$')" == 3 ]] || { echo 'r48 upscaler not linked' >&2; exit 1; }
# ISSUE-347 (r62): the speech check's entry points are exported and its sound reader is linked (private).
nm -gU "$FW/KodiAirPlay" | grep -E ' _kodi_speech_(words|authorize|state)$'
[[ "$(nm -gU "$FW/KodiAirPlay" | grep -cE ' _kodi_speech_(words|authorize|state)$')" == 3 ]] || { echo 'speech check exports missing' >&2; exit 1; }
[[ "$(nm "$FW/KodiAirPlay" | grep -cE ' [tT] _kr_speech_pcm$')" == 1 ]] || { echo 'speech sound reader not linked' >&2; exit 1; }
# r74: the preview strip's session entry points are exported and its picture maker is linked (private).
nm -gU "$FW/KodiAirPlay" | grep -E ' _kodi_thumbs_(open|open2|frame|fill|stop|resume|close)$'
[[ "$(nm -gU "$FW/KodiAirPlay" | grep -cE ' _kodi_thumbs_(open|open2|frame|fill|stop|resume|close)$')" == 7 ]] || { echo 'preview strip exports missing' >&2; exit 1; }
[[ "$(nm "$FW/KodiAirPlay" | grep -cE ' [tT] _kr_thumbs_(open|frame|fill)$')" == 3 ]] || { echo 'preview strip maker not linked' >&2; exit 1; }
# r7: the picture bridge needs Apple's hardware H.264 encoder in this FFmpeg.
grep -q -- '--enable-encoder=h264_videotoolbox' "$FF/FFMPEG-CONFIG.txt" || { echo 'FFmpeg built without h264_videotoolbox' >&2; exit 1; }
lipo -info "$FW/KodiAirPlay"
(cd "$OUT" && zip -qry KodiAirPlay.framework.zip KodiAirPlay.framework && shasum -a 256 KodiAirPlay.framework.zip | tee KodiAirPlay.framework.zip.sha256)
