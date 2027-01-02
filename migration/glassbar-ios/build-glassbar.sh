#!/usr/bin/env bash
# Builds KodiGlassBar.framework: the portrait tab bar (Home, Movies, TV, Library, Search) as a native iOS view.
# Kodi draws its skin with OpenGL and cannot blur or refract what is behind a control; this bar uses Apple's own
# Liquid Glass (UIGlassEffect, iOS 26), with a glass lens that slides to the chosen tab, and the system frosted
# material on older iOS. The setup add-on loads it with ctypes (resources/lib/glassbar.py): kodi_glassbar_show,
# kodi_glassbar_select and kodi_glassbar_take_tap. UIGlassEffect is looked up at run time, so any Xcode builds it.
# r3: the Search page's field as a native iOS search field at the top of the screen (kodi_search_show, _focus, _take,
# _set): typing happens in iOS's own keyboard while Kodi lists the results under it as you type (searchbar.py).
# r5: Kodi itself can drive the bar (Kodi executable r22, xbmc/application/Application.cpp): it dlopens this
# framework when its frame loop starts, calls kodi_glassbar_set_native_owner(1) and then show/select/take_tap from
# its own thread, so the bar is up as Home opens instead of when Python starts (2-4.5 s later on the phone). The
# setup add-on reads kodi_glassbar_native_owner() and then leaves the bar alone (no second owner). The first show
# appears at once, without the fade.
# r7: the iPhone Files picker for "Install from zip file" (kodi_pick_zip, kodi_pick_take; addon_zip.py). Written on Linux and NOT yet
# compiled or run anywhere: the first macOS build is its first test.
# r8: real iPhone notifications (kodi_notify_ask, kodi_notify_status, kodi_notify_post, kodi_notify_cancel; native_notify.py): Python hands the app a title, a text
# and the time to show it, and iOS shows it (a banner on the lock screen and in Notification Center) even while Kodi is closed. Written on Linux and NOT yet
# compiled or run anywhere: the first macOS build is its first test.
# r9: open a link in Safari (kodi_open_url; native_open.py): the Google Drive sign-in dialog's "Open link" button, because a QR code cannot be scanned by the phone that shows it.
# r10: three to six tabs from a tab-id layout (kodi_glassbar_set_tabs("home,movies,live,tv,library,search"); DEC-082): Live sits between Movies and TV and
# switched-off tabs are left out. select/take_tap use the position in the current layout. Never called = the five r9 tabs, so an older Kodi executable
# (which never calls it) behaves exactly as before. Written on Linux and NOT yet compiled or run anywhere: the first macOS build is its first test.
# r11: a Sports tab (kIds "sports", 3 to 7 tabs) and kodi_glassbar_knows.
# Usage: build-glassbar.sh OUT_DIR
set -euo pipefail
[[ "$(uname -s)" == Darwin ]] || { echo 'BLOCKED: macOS with the iPhoneOS SDK is required.' >&2; exit 2; }
OUT="$(mkdir -p "${1:?output directory}" && cd "$1" && pwd)"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/kodi-glassbar.XXXXXX")"
MIN_IOS=14.0
SDK="$(xcrun --sdk iphoneos --show-sdk-path)"
cat > "$WORK/KodiGlassBar.m" <<'OBJC'
#import <UIKit/UIKit.h>
#import <objc/message.h>
#import <stdatomic.h>
#import <UserNotifications/UserNotifications.h>

// r10: every tab the bar knows, by id (ios_tabs.PHONE_ALL order). A layout is a list of these ids; the default is the five r9 tabs.
static const char *const kIds[] = {"home", "movies", "live", "sports", "tv", "library", "search"};
static NSString *const kTitles[] = {@"Home", @"Movies", @"Live", @"Sports", @"TV", @"Library", @"Search"};
static NSString *const kSymbols[] = {@"house.fill", @"film.fill", @"antenna.radiowaves.left.and.right", @"sportscourt.fill", @"tv.fill", @"square.stack.fill", @"magnifyingglass"};
static const NSInteger kAll = 7;
static NSInteger layoutIds[7] = {0, 1, 4, 5, 6, -1, -1}; // main thread only: indices into kIds, in bar order
static NSInteger layoutCount = 5;
static atomic_int pendingTap = -1;
static atomic_int nativeOwner = 0; // r5: 1 once the Kodi executable drives the bar

// Apple's Liquid Glass when the system has it (iOS 26), otherwise the frosted chrome material.
static UIVisualEffect *glassEffect(BOOL interactive) {
    Class glass = NSClassFromString(@"UIGlassEffect");
    if (glass && [glass respondsToSelector:@selector(effectWithStyle:)]) {
        UIVisualEffect *effect = ((id (*)(id, SEL, NSInteger))objc_msgSend)(glass, @selector(effectWithStyle:), 0);
        if (interactive && [effect respondsToSelector:@selector(setInteractive:)])
            ((void (*)(id, SEL, BOOL))objc_msgSend)(effect, @selector(setInteractive:), YES);
        return effect;
    }
    return [UIBlurEffect effectWithStyle:UIBlurEffectStyleSystemChromeMaterialDark];
}

static BOOL hasGlass(void) { return NSClassFromString(@"UIGlassEffect") != nil; }

static void makeCapsule(UIVisualEffectView *view, CGFloat height) {
    Class corners = NSClassFromString(@"UICornerConfiguration");
    if (corners && [corners respondsToSelector:@selector(capsuleConfiguration)] &&
        [view respondsToSelector:@selector(setCornerConfiguration:)]) {
        id capsule = ((id (*)(id, SEL))objc_msgSend)(corners, @selector(capsuleConfiguration));
        ((void (*)(id, SEL, id))objc_msgSend)(view, @selector(setCornerConfiguration:), capsule);
    } else {
        view.layer.cornerRadius = height / 2;
        view.layer.cornerCurve = kCACornerCurveContinuous;
        view.clipsToBounds = YES;
    }
}

@interface KodiGlassBar : UIView
@property (nonatomic) NSInteger selected;
@end

@implementation KodiGlassBar {
    UIVisualEffectView *_background;
    UIVisualEffectView *_lens;
    UIView *_lensTint;
    NSMutableArray<UIImageView *> *_icons;
    NSMutableArray<UILabel *> *_labels;
    BOOL _dragging;
    NSInteger _ids[7];   // r10: kIds index of each slot
    NSInteger _count;    // r10: tabs shown
}

- (instancetype)initWithFrame:(CGRect)frame {
    if (!(self = [super initWithFrame:frame])) return nil;
    _selected = 0;
    _count = layoutCount;
    for (NSInteger i = 0; i < kAll; i++) _ids[i] = layoutIds[i];
    _background = [[UIVisualEffectView alloc] initWithEffect:glassEffect(NO)];
    [self addSubview:_background];
    if (!hasGlass()) {
        _background.layer.borderWidth = 0.5;
        _background.layer.borderColor = [UIColor colorWithWhite:1 alpha:0.18].CGColor;
    }
    _lens = [[UIVisualEffectView alloc] initWithEffect:glassEffect(YES)];
    _lens.userInteractionEnabled = NO;
    _lensTint = [[UIView alloc] init];
    _lensTint.backgroundColor = [UIColor colorWithWhite:hasGlass() ? 0.0 : 1.0 alpha:hasGlass() ? 0.28 : 0.12];
    _lensTint.userInteractionEnabled = NO;
    [_background.contentView addSubview:_lensTint];
    [_background.contentView addSubview:_lens];
    _icons = [NSMutableArray array];
    _labels = [NSMutableArray array];
    UIImageSymbolConfiguration *config = [UIImageSymbolConfiguration configurationWithPointSize:21 weight:UIImageSymbolWeightSemibold];
    for (NSInteger i = 0; i < kAll; i++) { // one view pair per known tab (indexed by kIds); the layout hides and places them
        UIImageView *icon = [[UIImageView alloc] initWithImage:[UIImage systemImageNamed:kSymbols[i] withConfiguration:config]];
        icon.contentMode = UIViewContentModeScaleAspectFit;
        UILabel *label = [[UILabel alloc] init];
        label.text = kTitles[i];
        label.font = [UIFont systemFontOfSize:10.5 weight:UIFontWeightSemibold];
        label.textAlignment = NSTextAlignmentCenter;
        [_background.contentView addSubview:icon];
        [_background.contentView addSubview:label];
        [_icons addObject:icon];
        [_labels addObject:label];
    }
    UILongPressGestureRecognizer *touch = [[UILongPressGestureRecognizer alloc] initWithTarget:self action:@selector(touched:)];
    touch.minimumPressDuration = 0;
    [self addGestureRecognizer:touch];
    self.layer.shadowColor = UIColor.blackColor.CGColor;
    self.layer.shadowOpacity = 0.35;
    self.layer.shadowRadius = 18;
    self.layer.shadowOffset = CGSizeMake(0, 6);
    return self;
}

// r2: the bar owns the whole strip from just above the glass to the bottom edge of the screen, edge to edge, like
// iOS's own tab bar. Kodi draws its rows behind and around the capsule (14 pt each side, the home indicator area
// below), so a tap that missed the glass by a little opened the Continue Watching item under it. A touch in the
// strip picks the tab under the finger's x (clamped to the end tabs) and never reaches Kodi.
- (BOOL)pointInside:(CGPoint)point withEvent:(UIEvent *)event {
    if ([super pointInside:point withEvent:event]) return YES;
    UIView *window = self.window;
    if (!window || self.hidden || self.alpha < 0.01) return NO;
    CGPoint inWindow = [self convertPoint:point toView:window];
    CGFloat top = CGRectGetMinY([self convertRect:self.bounds toView:window]) - 12;
    return inWindow.y >= top && inWindow.y <= CGRectGetMaxY(window.bounds) &&
           inWindow.x >= CGRectGetMinX(window.bounds) && inWindow.x <= CGRectGetMaxX(window.bounds);
}

- (CGFloat)tabWidth { return (self.bounds.size.width - 8) / MAX(_count, 1); }

// r10: position of tab `tab` (a kIds index) in the layout, -1 when it is not shown.
- (NSInteger)slotOf:(NSInteger)tab {
    for (NSInteger s = 0; s < _count; s++) if (_ids[s] == tab) return s;
    return -1;
}

// r10: show these tabs (kIds indices) in this order; the selection stays on the same tab if it is still there.
- (void)setLayout:(const NSInteger *)ids count:(NSInteger)count {
    NSInteger current = (_selected >= 0 && _selected < _count) ? _ids[_selected] : -1;
    _count = count;
    for (NSInteger i = 0; i < count; i++) _ids[i] = ids[i];
    NSInteger slot = current >= 0 ? [self slotOf:current] : -1;
    _selected = slot >= 0 ? slot : 0;
    [self setNeedsLayout];
}

- (CGRect)lensFrameAt:(CGFloat)centerX {
    CGFloat w = [self tabWidth] + 6, h = self.bounds.size.height - 8;
    CGFloat x = MIN(MAX(centerX - w / 2, 4), self.bounds.size.width - 4 - w);
    return CGRectMake(x, 4, w, h);
}

- (void)layoutSubviews {
    [super layoutSubviews];
    _background.frame = self.bounds;
    makeCapsule(_background, self.bounds.size.height);
    CGFloat tab = [self tabWidth];
    for (NSInteger i = 0; i < kAll; i++) {
        NSInteger slot = [self slotOf:i];
        _icons[i].hidden = _labels[i].hidden = slot < 0;
        if (slot < 0) continue;
        CGFloat x = 4 + slot * tab;
        _icons[i].frame = CGRectMake(x + (tab - 28) / 2, 9, 28, 26);
        _labels[i].frame = CGRectMake(x, 37, tab, 16);
    }
    if (!_dragging) [self placeLensAt:4 + (_selected + 0.5) * tab];
    [self updateColors];
}

- (void)placeLensAt:(CGFloat)centerX {
    // bounds + center, not frame: the lens may be scaled while the finger is down.
    CGRect frame = [self lensFrameAt:centerX];
    CGPoint center = CGPointMake(CGRectGetMidX(frame), CGRectGetMidY(frame));
    _lens.bounds = _lensTint.bounds = CGRectMake(0, 0, frame.size.width, frame.size.height);
    _lens.center = _lensTint.center = center;
    makeCapsule(_lens, frame.size.height);
    _lensTint.layer.cornerRadius = frame.size.height / 2;
    _lensTint.layer.cornerCurve = kCACornerCurveContinuous;
}

- (void)updateColors {
    for (NSInteger i = 0; i < kAll; i++) {
        UIColor *color = [self slotOf:i] == _selected ? UIColor.systemBlueColor : UIColor.whiteColor;
        _icons[i].tintColor = color;
        _labels[i].textColor = color;
    }
}

- (void)setSelected:(NSInteger)selected {
    if (selected < 0 || selected >= _count || selected == _selected) return;
    _selected = selected;
    [self updateColors];
    [UIView animateWithDuration:0.45 delay:0 usingSpringWithDamping:0.78 initialSpringVelocity:0.4
                        options:UIViewAnimationOptionBeginFromCurrentState
                     animations:^{ [self placeLensAt:4 + (selected + 0.5) * [self tabWidth]]; } completion:nil];
}

// Touch down lifts the lens (it grows a little, like iOS's tab bar), dragging slides it, lifting picks a tab.
- (void)touched:(UILongPressGestureRecognizer *)gesture {
    CGFloat x = [gesture locationInView:self].x;
    NSInteger index = MIN(MAX((NSInteger)((x - 4) / [self tabWidth]), 0), _count - 1);
    UIGestureRecognizerState state = gesture.state;
    if (state == UIGestureRecognizerStateBegan) {
        _dragging = YES;
        [UIView animateWithDuration:0.25 delay:0 usingSpringWithDamping:0.7 initialSpringVelocity:0.5
                            options:UIViewAnimationOptionBeginFromCurrentState animations:^{
            [self placeLensAt:x];
            self->_lens.transform = CGAffineTransformMakeScale(1.12, 1.18);
            self->_lensTint.transform = self->_lens.transform;
        } completion:nil];
    } else if (state == UIGestureRecognizerStateChanged) {
        [self placeLensAt:x];
    } else if (state == UIGestureRecognizerStateEnded) {
        _dragging = NO;
        [[UISelectionFeedbackGenerator new] selectionChanged];
        _selected = index;
        [self updateColors];
        [UIView animateWithDuration:0.45 delay:0 usingSpringWithDamping:0.72 initialSpringVelocity:0.6
                            options:UIViewAnimationOptionBeginFromCurrentState animations:^{
            self->_lens.transform = CGAffineTransformIdentity;
            self->_lensTint.transform = CGAffineTransformIdentity;
            [self placeLensAt:4 + (index + 0.5) * [self tabWidth]];
        } completion:nil];
        atomic_store(&pendingTap, (int)index);
    } else if (state == UIGestureRecognizerStateCancelled || state == UIGestureRecognizerStateFailed) {
        _dragging = NO;
        [UIView animateWithDuration:0.3 animations:^{
            self->_lens.transform = CGAffineTransformIdentity;
            self->_lensTint.transform = CGAffineTransformIdentity;
            [self placeLensAt:4 + (self->_selected + 0.5) * [self tabWidth]];
        }];
    }
}
@end

static KodiGlassBar *bar;

static UIWindow *kodiWindow(void) {
    for (UIScene *scene in UIApplication.sharedApplication.connectedScenes) {
        if (![scene isKindOfClass:UIWindowScene.class]) continue;
        for (UIWindow *window in ((UIWindowScene *)scene).windows)
            if (window.isKeyWindow) return window;
    }
    return UIApplication.sharedApplication.windows.firstObject;
}

static KodiGlassBar *ensureBar(void) {
    UIWindow *window = kodiWindow();
    if (!window) return nil;
    if (!bar) {
        bar = [[KodiGlassBar alloc] initWithFrame:CGRectZero];
        bar.translatesAutoresizingMaskIntoConstraints = NO;
        bar.hidden = YES;
        bar.alpha = 0;
    }
    if (bar.superview != window) {
        [bar removeFromSuperview];
        [window addSubview:bar];
        UILayoutGuide *safe = window.safeAreaLayoutGuide;
        NSLayoutConstraint *width = [bar.widthAnchor constraintEqualToAnchor:safe.widthAnchor constant:-28];
        width.priority = UILayoutPriorityDefaultHigh;
        [NSLayoutConstraint activateConstraints:@[
            [bar.centerXAnchor constraintEqualToAnchor:safe.centerXAnchor],
            [bar.bottomAnchor constraintEqualToAnchor:safe.bottomAnchor constant:-4],
            [bar.heightAnchor constraintEqualToConstant:62],
            [bar.widthAnchor constraintLessThanOrEqualToConstant:390],
            width,
        ]];
    }
    [window bringSubviewToFront:bar];
    return bar;
}

// Shows (1) or hides (0) the bar with a short fade. Safe to call from any thread.
__attribute__((visibility("default"))) void kodi_glassbar_show(int visible) {
    dispatch_async(dispatch_get_main_queue(), ^{
        static BOOL everShown = NO;
        KodiGlassBar *view = ensureBar();
        if (!view) return;
        if (visible && !everShown) {
            // r5: at launch the bar is there with Home's first frame, not faded in after it.
            everShown = YES;
            view.hidden = NO;
            view.alpha = 1;
            return;
        }
        if (visible) view.hidden = NO;
        [UIView animateWithDuration:0.2 animations:^{ view.alpha = visible ? 1 : 0; }
                         completion:^(BOOL done) { if (!visible && done) view.hidden = YES; }];
    });
}

// Marks the tab of the page Kodi is showing: its position in the current layout (the default five: 0 Home, 1 Movies, 2 TV, 3 Library, 4 Search).
__attribute__((visibility("default"))) void kodi_glassbar_select(int index) {
    dispatch_async(dispatch_get_main_queue(), ^{ ensureBar().selected = index; });
}

// The tab the owner last tapped, once (-1 if none since the previous call).
__attribute__((visibility("default"))) int kodi_glassbar_take_tap(void) {
    return atomic_exchange(&pendingTap, -1);
}

// r10: sets the tabs, a comma-separated list of ids from home, movies, live, tv, library, search (3 to 6 of them, in bar order). Unknown or repeated ids are
// skipped; fewer than 2 valid ids leaves the layout as it was. select and take_tap then count positions in this list. Returns the number of tabs now shown.
__attribute__((visibility("default"))) int kodi_glassbar_set_tabs(const char *csv) {
    NSMutableArray<NSNumber *> *picked = [NSMutableArray array];
    for (NSString *part in [[NSString stringWithUTF8String:csv ?: ""] componentsSeparatedByString:@","]) {
        NSString *id_ = [part stringByTrimmingCharactersInSet:NSCharacterSet.whitespaceCharacterSet];
        for (NSInteger i = 0; i < kAll; i++)
            if ([id_ isEqualToString:@(kIds[i])] && ![picked containsObject:@(i)]) { [picked addObject:@(i)]; break; }
    }
    if (picked.count < 2) return -1;
    NSArray<NSNumber *> *tabs = [picked copy];
    dispatch_async(dispatch_get_main_queue(), ^{
        NSInteger ids[7];
        NSInteger count = (NSInteger)tabs.count;
        for (NSInteger i = 0; i < count; i++) { ids[i] = tabs[i].integerValue; layoutIds[i] = ids[i]; }
        layoutCount = count;
        if (bar) [bar setLayout:ids count:count];
    });
    return (int)tabs.count;
}

// r11: 1 when the bar has this tab id. A caller asks before it puts a tab newer than r10 in a layout: a skipped id would shift every position after it.
__attribute__((visibility("default"))) int kodi_glassbar_knows(const char *id_) {
    for (NSInteger i = 0; i < kAll; i++)
        if (id_ && strcmp(id_, kIds[i]) == 0) return 1;
    return 0;
}

// r5: the Kodi executable claims the bar (1) before driving it; the setup add-on then only keeps the Search field.
__attribute__((visibility("default"))) void kodi_glassbar_set_native_owner(int owner) {
    atomic_store(&nativeOwner, owner ? 1 : 0);
}

// r5: 1 when the Kodi executable drives the bar, 0 when the setup add-on must (older Kodi executable).
__attribute__((visibility("default"))) int kodi_glassbar_native_owner(void) {
    return atomic_load(&nativeOwner);
}

// ---- r3: Search page field ----------------------------------------------------------------------------------------
// A dark band across the top of the screen with a rounded search field (magnifier, clear button) and a round X
// button, as in the Apple TV app. Python reads what was typed with kodi_search_take() and lists the results below.
enum { SearchChanged = 1, SearchSubmitted = 2, SearchClosed = 4 };
static UIView *searchBand;
static UITextField *searchField;
static NSLayoutConstraint *searchTop, *settingsSearchTop, *searchBottom;
static int searchContext=0;
static NSString *searchText = @"";
static atomic_int searchEvents = 0;

@interface KodiSearchHandler : NSObject <UITextFieldDelegate, UIGestureRecognizerDelegate>
@end

@implementation KodiSearchHandler
- (void)store:(NSString *)text {
    @synchronized (KodiSearchHandler.class) { searchText = [text copy] ?: @""; }
    atomic_fetch_or(&searchEvents, SearchChanged);
}
- (void)changed:(UITextField *)field { [self store:field.text]; }
- (BOOL)textFieldShouldReturn:(UITextField *)field {
    [field resignFirstResponder];
    atomic_fetch_or(&searchEvents, SearchSubmitted);
    return YES;
}
- (BOOL)textFieldShouldClear:(UITextField *)field {
    [self store:@""]; // the clear button sends no editing-changed event
    return YES;
}
- (void)closeTapped {
    searchField.text = @"";
    [self store:@""];
    [searchField resignFirstResponder];
    atomic_fetch_or(&searchEvents, SearchClosed);
}
// Dragging the results lowers the keyboard, as in iOS's own search pages.
- (void)dragged:(UIPanGestureRecognizer *)pan {
    if (pan.state == UIGestureRecognizerStateBegan) [searchField resignFirstResponder];
}
- (BOOL)gestureRecognizerShouldBegin:(UIGestureRecognizer *)gesture {
    return searchField.isFirstResponder && !searchBand.hidden;
}
- (BOOL)gestureRecognizer:(UIGestureRecognizer *)gesture shouldReceiveTouch:(UITouch *)touch {
    return ![touch.view isDescendantOfView:searchBand];
}
- (BOOL)gestureRecognizer:(UIGestureRecognizer *)gesture shouldRecognizeSimultaneouslyWithGestureRecognizer:(UIGestureRecognizer *)other {
    return YES;
}
@end

static KodiSearchHandler *searchHandler;

static UIView *ensureSearch(void) {
    UIWindow *window = kodiWindow();
    if (!window) return nil;
    if (!searchBand) {
        searchHandler = [KodiSearchHandler new];
        searchBand = [[UIView alloc] initWithFrame:CGRectZero];
        searchBand.translatesAutoresizingMaskIntoConstraints = NO;
        searchBand.backgroundColor = [UIColor colorWithWhite:0.07 alpha:1];
        searchBand.hidden = YES;

        searchField = [[UITextField alloc] initWithFrame:CGRectZero];
        searchField.translatesAutoresizingMaskIntoConstraints = NO;
        searchField.backgroundColor = [UIColor colorWithWhite:0.2 alpha:1];
        searchField.layer.cornerRadius = 23;
        searchField.layer.cornerCurve = kCACornerCurveContinuous;
        searchField.textColor = UIColor.whiteColor;
        searchField.tintColor = UIColor.systemBlueColor;
        searchField.font = [UIFont systemFontOfSize:19 weight:UIFontWeightMedium];
        searchField.attributedPlaceholder = [[NSAttributedString alloc] initWithString:@"Shows, Movies, and More"
            attributes:@{NSForegroundColorAttributeName: [UIColor colorWithWhite:0.55 alpha:1]}];
        searchField.returnKeyType = UIReturnKeySearch;
        searchField.keyboardAppearance = UIKeyboardAppearanceDark;
        searchField.autocorrectionType = UITextAutocorrectionTypeNo;
        searchField.autocapitalizationType = UITextAutocapitalizationTypeNone;
        searchField.clearButtonMode = UITextFieldViewModeWhileEditing;
        searchField.delegate = searchHandler;
        [searchField addTarget:searchHandler action:@selector(changed:) forControlEvents:UIControlEventEditingChanged];
        UIImageSymbolConfiguration *glyph = [UIImageSymbolConfiguration configurationWithPointSize:19 weight:UIImageSymbolWeightBold];
        UIImageView *magnifier = [[UIImageView alloc] initWithImage:[UIImage systemImageNamed:@"magnifyingglass" withConfiguration:glyph]];
        magnifier.tintColor = UIColor.whiteColor;
        magnifier.contentMode = UIViewContentModeCenter;
        // r4: the glyph in its own 56 pt slot (16 pt in from the edge, 12 pt before the text); as a bare left view it
        // sat on the field's edge and against the typed text (owner screenshot).
        magnifier.frame = CGRectMake(16, 0, 28, 46);
        UIView *slot = [[UIView alloc] initWithFrame:CGRectMake(0, 0, 56, 46)];
        slot.userInteractionEnabled = NO;
        [slot addSubview:magnifier];
        searchField.leftView = slot;
        searchField.leftViewMode = UITextFieldViewModeAlways;

        UIButton *close = [UIButton buttonWithType:UIButtonTypeSystem];
        close.translatesAutoresizingMaskIntoConstraints = NO;
        [close setImage:[UIImage systemImageNamed:@"xmark" withConfiguration:glyph] forState:UIControlStateNormal];
        close.tintColor = UIColor.whiteColor;
        close.backgroundColor = [UIColor colorWithWhite:0.2 alpha:1];
        close.layer.cornerRadius = 23;
        [close addTarget:searchHandler action:@selector(closeTapped) forControlEvents:UIControlEventTouchUpInside];

        [searchBand addSubview:searchField];
        [searchBand addSubview:close];
        [NSLayoutConstraint activateConstraints:@[
            [close.trailingAnchor constraintEqualToAnchor:searchBand.safeAreaLayoutGuide.trailingAnchor constant:-16],
            [close.widthAnchor constraintEqualToConstant:46], [close.heightAnchor constraintEqualToConstant:46],
            [close.centerYAnchor constraintEqualToAnchor:searchField.centerYAnchor],
            [searchField.leadingAnchor constraintEqualToAnchor:searchBand.safeAreaLayoutGuide.leadingAnchor constant:16],
            [searchField.trailingAnchor constraintEqualToAnchor:close.leadingAnchor constant:-10],
            [searchField.heightAnchor constraintEqualToConstant:46],
            [searchField.bottomAnchor constraintEqualToAnchor:searchBand.bottomAnchor constant:-10],
        ]];
    }
    if (searchBand.superview != window) {
        [searchBand removeFromSuperview];
        [window addSubview:searchBand];
        searchTop=[searchBand.topAnchor constraintEqualToAnchor:window.topAnchor];
        settingsSearchTop=[searchBand.topAnchor constraintEqualToAnchor:window.safeAreaLayoutGuide.topAnchor constant:116.5];
        searchBottom=[searchBand.bottomAnchor constraintEqualToAnchor:window.safeAreaLayoutGuide.topAnchor constant:60];
        [NSLayoutConstraint activateConstraints:@[
            searchContext?settingsSearchTop:searchTop,
            [searchBand.leadingAnchor constraintEqualToAnchor:window.leadingAnchor],
            [searchBand.trailingAnchor constraintEqualToAnchor:window.trailingAnchor],
            // The band ends 60 pt below the top of the safe area: the Search page starts its results under it.
            searchBottom,
        ]];
        UIPanGestureRecognizer *drag = [[UIPanGestureRecognizer alloc] initWithTarget:searchHandler action:@selector(dragged:)];
        drag.cancelsTouchesInView = NO;
        drag.delaysTouchesBegan = NO;
        drag.delaysTouchesEnded = NO;
        drag.delegate = searchHandler;
        [window addGestureRecognizer:drag];
    }
    [window bringSubviewToFront:searchBand];
    return searchBand;
}

// Shows (1) or hides (0) the Search page field; hiding also lowers the keyboard. Any thread.
__attribute__((visibility("default"))) void kodi_search_show(int visible) {
    dispatch_async(dispatch_get_main_queue(), ^{
        UIView *band = ensureSearch();
        if (!band) return;
        if (!visible) [searchField resignFirstResponder];
        band.hidden = !visible;
        if (visible) [band.window bringSubviewToFront:band];
    });
}

// r6: reuse the native field in Settings, below its large title, without Kodi's keyboard page.
__attribute__((visibility("default"))) void kodi_search_context(int context) {
    dispatch_async(dispatch_get_main_queue(), ^{
        if(!ensureSearch())return;
        searchContext=context?1:0;
        searchTop.active=NO;settingsSearchTop.active=NO;
        if(searchContext)settingsSearchTop.active=YES;else searchTop.active=YES;
        searchBottom.constant=searchContext?182.5:60;
        NSString *hint=searchContext?@"Search":@"Shows, Movies, and More";
        searchField.attributedPlaceholder=[[NSAttributedString alloc] initWithString:hint attributes:@{NSForegroundColorAttributeName:UIColor.secondaryLabelColor}];
        searchField.accessibilityLabel=searchContext?@"Search Settings":@"Search movies and shows";
        [searchBand.window layoutIfNeeded];
    });
}

// Raises (1) or lowers (0) the keyboard for the field. Any thread.
__attribute__((visibility("default"))) void kodi_search_focus(int on) {
    dispatch_async(dispatch_get_main_queue(), ^{
        if (!ensureSearch()) return;
        if (on && !searchBand.hidden) [searchField becomeFirstResponder];
        else [searchField resignFirstResponder];
    });
}

// Puts text in the field (a search to show again). Any thread.
__attribute__((visibility("default"))) void kodi_search_set(const char *text) {
    NSString *value = text ? [NSString stringWithUTF8String:text] : @"";
    dispatch_async(dispatch_get_main_queue(), ^{
        if (!ensureSearch()) return;
        searchField.text = value;
        @synchronized (KodiSearchHandler.class) { searchText = value ?: @""; }
    });
}

// What happened since the last call (1 text changed, 2 Search key, 4 X tapped; or-ed) and the field's text as UTF-8
// in buffer (cut to size - 1 bytes, always terminated). Any thread.
__attribute__((visibility("default"))) int kodi_search_take(char *buffer, int size) {
    int events = atomic_exchange(&searchEvents, 0);
    if (buffer && size > 0) {
        NSString *text;
        @synchronized (KodiSearchHandler.class) { text = searchText; }
        const char *utf8 = text.UTF8String ?: "";
        strncpy(buffer, utf8, (size_t)size - 1);
        buffer[size - 1] = 0;
    }
    return events;
}
// ---- r7: the iPhone Files picker, for "Install from zip file" ---------------------------------------------------------
// Python calls kodi_pick_zip() (the system document picker opens over Kodi) and then polls kodi_pick_take() for the answer:
// 0 still open, 1 a file was chosen (buffer holds the path of a COPY the app owns, in its temporary folder), 2 cancelled,
// -1 the copy failed. Import mode makes the system hand the app its own copy, so no security-scoped bookmark is kept.
static atomic_int pickState = 0;
static NSString *pickPath = @"";

@interface KodiPickHandler : NSObject <UIDocumentPickerDelegate>
@end

@implementation KodiPickHandler
- (void)documentPicker:(UIDocumentPickerViewController *)controller didPickDocumentsAtURLs:(NSArray<NSURL *> *)urls {
    NSURL *url = urls.firstObject;
    NSString *copy = nil;
    if (url) {
        BOOL scoped = [url startAccessingSecurityScopedResource];
        NSFileManager *files = NSFileManager.defaultManager;
        NSString *folder = [NSTemporaryDirectory() stringByAppendingPathComponent:@"kodi-zip-pick"];
        [files createDirectoryAtPath:folder withIntermediateDirectories:YES attributes:nil error:nil];
        NSString *destination = [folder stringByAppendingPathComponent:url.lastPathComponent];
        [files removeItemAtPath:destination error:nil];
        NSError *error = nil;
        if ([files copyItemAtURL:url toURL:[NSURL fileURLWithPath:destination] error:&error]) copy = destination;
        if (scoped) [url stopAccessingSecurityScopedResource];
    }
    if (copy) {
        @synchronized (KodiPickHandler.class) { pickPath = copy; }
        atomic_store(&pickState, 1);
    } else {
        atomic_store(&pickState, -1);
    }
}
- (void)documentPickerWasCancelled:(UIDocumentPickerViewController *)controller {
    atomic_store(&pickState, 2);
}
@end

static KodiPickHandler *pickHandler;

// Opens the Files picker for zip files. Any thread.
__attribute__((visibility("default"))) void kodi_pick_zip(void) {
    atomic_store(&pickState, 0);
    dispatch_async(dispatch_get_main_queue(), ^{
        UIWindow *window = kodiWindow();
        UIViewController *top = window.rootViewController;
        while (top.presentedViewController) top = top.presentedViewController;
        if (!top) { atomic_store(&pickState, -1); return; }
        if (!pickHandler) pickHandler = [KodiPickHandler new];
        // (initWithDocumentTypes:inMode: is deprecated from iOS 14 but still works and needs no extra framework.)
        UIDocumentPickerViewController *picker = [[UIDocumentPickerViewController alloc] initWithDocumentTypes:@[@"public.zip-archive"] inMode:UIDocumentPickerModeImport];
        picker.delegate = pickHandler;
        picker.allowsMultipleSelection = NO;
        [top presentViewController:picker animated:YES completion:nil];
    });
}

// The picker's answer (0 still open, 1 chosen, 2 cancelled, -1 failed) and, for 1, the file's path as UTF-8 in buffer. Any thread.
__attribute__((visibility("default"))) int kodi_pick_take(char *buffer, int size) {
    int state = atomic_load(&pickState);
    if (state == 1 && buffer && size > 0) {
        NSString *path;
        @synchronized (KodiPickHandler.class) { path = pickPath; }
        const char *utf8 = path.UTF8String ?: "";
        strncpy(buffer, utf8, (size_t)size - 1);
        buffer[size - 1] = 0;
    }
    if (state != 0) atomic_store(&pickState, 0);
    return state;
}

// ---- r8: real iPhone notifications ------------------------------------------------------------------------------------
// Python calls kodi_notify_ask() once (iOS shows its "Allow notifications" question the first time), reads the answer with
// kodi_notify_status() (0 not asked, 1 allowed, 2 refused, 3 asking) and posts with kodi_notify_post(id, title, text, epoch):
// epoch is the time to show it (seconds since 1970; 0 or the past means in a second). A post with an id that is already waiting
// replaces it; kodi_notify_cancel(id) removes it. iOS keeps what is waiting, so a notification still shows while Kodi is closed.
static atomic_int notifyState = 0;

@interface KodiNotifyHandler : NSObject <UNUserNotificationCenterDelegate>
@end

@implementation KodiNotifyHandler
// With Kodi open iOS shows nothing unless the app says so: show the banner and play the sound.
- (void)userNotificationCenter:(UNUserNotificationCenter *)center willPresentNotification:(UNNotification *)notification
         withCompletionHandler:(void (^)(UNNotificationPresentationOptions))completionHandler {
    completionHandler(UNNotificationPresentationOptionBanner | UNNotificationPresentationOptionList | UNNotificationPresentationOptionSound);
}
@end

static KodiNotifyHandler *notifyHandler;

static void kodiNotifyRefresh(void) {
    [UNUserNotificationCenter.currentNotificationCenter getNotificationSettingsWithCompletionHandler:^(UNNotificationSettings *settings) {
        UNAuthorizationStatus status = settings.authorizationStatus;
        if (status == UNAuthorizationStatusNotDetermined) { if (atomic_load(&notifyState) != 3) atomic_store(&notifyState, 0); }
        else if (status == UNAuthorizationStatusDenied) atomic_store(&notifyState, 2);
        else atomic_store(&notifyState, 1);
    }];
}

// Asks iOS for permission to show notifications (alert, sound, badge). Any thread; the answer is read with kodi_notify_status().
__attribute__((visibility("default"))) void kodi_notify_ask(void) {
    dispatch_async(dispatch_get_main_queue(), ^{
        UNUserNotificationCenter *center = UNUserNotificationCenter.currentNotificationCenter;
        if (!center.delegate) {   // Kodi sets none; do not take over one that is there
            if (!notifyHandler) notifyHandler = [KodiNotifyHandler new];
            center.delegate = notifyHandler;
        }
        atomic_store(&notifyState, 3);
        [center requestAuthorizationWithOptions:(UNAuthorizationOptionAlert | UNAuthorizationOptionSound | UNAuthorizationOptionBadge)
                              completionHandler:^(BOOL granted, NSError *error) {
            atomic_store(&notifyState, granted ? 1 : 2);
        }];
    });
}

// 0 not asked yet, 1 allowed, 2 refused (Settings > Notifications > Kodi), 3 the question is on screen. Any thread.
__attribute__((visibility("default"))) int kodi_notify_status(void) {
    kodiNotifyRefresh();
    return atomic_load(&notifyState);
}

// Shows a notification at `epoch`. Returns 1 when it was handed to iOS, -1 for a missing id or text. Any thread.
__attribute__((visibility("default"))) int kodi_notify_post(const char *identifier, const char *title, const char *text, double epoch) {
    if (!identifier || !identifier[0] || !title || !text) return -1;
    NSString *ident = [NSString stringWithUTF8String:identifier];
    NSString *head = [NSString stringWithUTF8String:title] ?: @"";
    NSString *body = [NSString stringWithUTF8String:text] ?: @"";
    double delay = epoch - [NSDate date].timeIntervalSince1970;
    if (delay < 1.0) delay = 1.0;
    dispatch_async(dispatch_get_main_queue(), ^{
        UNUserNotificationCenter *center = UNUserNotificationCenter.currentNotificationCenter;
        if (!center.delegate) {
            if (!notifyHandler) notifyHandler = [KodiNotifyHandler new];
            center.delegate = notifyHandler;
        }
        UNMutableNotificationContent *content = [UNMutableNotificationContent new];
        content.title = head;
        content.body = body;
        content.sound = UNNotificationSound.defaultSound;
        UNTimeIntervalNotificationTrigger *trigger = [UNTimeIntervalNotificationTrigger triggerWithTimeInterval:delay repeats:NO];
        UNNotificationRequest *request = [UNNotificationRequest requestWithIdentifier:ident content:content trigger:trigger];
        [center addNotificationRequest:request withCompletionHandler:nil];
    });
    return 1;
}

// Removes a waiting notification (and one already shown). Any thread.
__attribute__((visibility("default"))) void kodi_notify_cancel(const char *identifier) {
    if (!identifier || !identifier[0]) return;
    NSString *ident = [NSString stringWithUTF8String:identifier];
    dispatch_async(dispatch_get_main_queue(), ^{
        UNUserNotificationCenter *center = UNUserNotificationCenter.currentNotificationCenter;
        [center removePendingNotificationRequestsWithIdentifiers:@[ident]];
        [center removeDeliveredNotificationsWithIdentifiers:@[ident]];
    });
}

// ---- r9: open a link in Safari ----------------------------------------------------------------------------------------
// Python calls kodi_open_url(address) with an http or https address (the Google Drive sign-in page with its code in the address). Returns 1 when it was handed to iOS,
// -1 for anything else. Any thread. Kodi goes to the background while Safari is in front; coming back resumes it.
__attribute__((visibility("default"))) int kodi_open_url(const char *address) {
    if (!address || !address[0]) return -1;
    NSString *text = [NSString stringWithUTF8String:address];
    NSURL *url = text ? [NSURL URLWithString:text] : nil;
    if (!url || !([url.scheme isEqualToString:@"https"] || [url.scheme isEqualToString:@"http"])) return -1;
    dispatch_async(dispatch_get_main_queue(), ^{
        [UIApplication.sharedApplication openURL:url options:@{} completionHandler:nil];
    });
    return 1;
}

OBJC
FW="$OUT/KodiGlassBar.framework"; rm -rf "$FW"; mkdir -p "$FW"
xcrun --sdk iphoneos clang -arch arm64 -isysroot "$SDK" -miphoneos-version-min=$MIN_IOS -fobjc-arc -O2 -dynamiclib \
  -install_name @rpath/KodiGlassBar.framework/KodiGlassBar -framework UIKit -framework QuartzCore -framework CoreGraphics -framework UserNotifications \
  -o "$FW/KodiGlassBar" "$WORK/KodiGlassBar.m"
cat > "$FW/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>KodiGlassBar</string>
<key>CFBundleIdentifier</key><string>org.kodi-ios.glassbar</string>
<key>CFBundleName</key><string>KodiGlassBar</string>
<key>CFBundlePackageType</key><string>FMWK</string>
<key>CFBundleShortVersionString</key><string>1.0</string>
<key>CFBundleVersion</key><string>1</string>
<key>CFBundleSupportedPlatforms</key><array><string>iPhoneOS</string></array>
<key>MinimumOSVersion</key><string>$MIN_IOS</string>
</dict></plist>
PLIST
nm -gU "$FW/KodiGlassBar" | grep -E ' _kodi_(glassbar_(show|select|take_tap|set_native_owner|native_owner)|search_(show|focus|set|take|context)|pick_(zip|take)|notify_(ask|status|post|cancel)|open_url)$'
lipo -info "$FW/KodiGlassBar"
(cd "$OUT" && zip -qry KodiGlassBar.framework.zip KodiGlassBar.framework && shasum -a 256 KodiGlassBar.framework.zip | tee KodiGlassBar.framework.zip.sha256)
