<div align="center">

# Kodi Reimagined

### Kodi, rebuilt for iPhone and Windows. Your library. Your accounts. Any screen.

[![Version 1](https://img.shields.io/badge/Version-1-0a84ff)](https://github.com/onlykappa/Kodi-Reimagined/releases)
[![iPhone](https://img.shields.io/badge/iPhone-Version%201-0a84ff)](https://github.com/onlykappa/Kodi-Reimagined/releases/tag/build-1373)
[![Windows](https://img.shields.io/badge/Windows-Version%201-0a84ff)](https://github.com/onlykappa/Kodi-Reimagined/releases/tag/windows-201)
![iOS](https://img.shields.io/badge/iOS-15.4%2B-111827)
![Kodi](https://img.shields.io/badge/Kodi-21.3_Omega-1f9ce0)
[![CI](https://img.shields.io/github/actions/workflow/status/onlykappa/Kodi-Reimagined/import-review.yml?label=CI)](https://github.com/onlykappa/Kodi-Reimagined/actions/workflows/import-review.yml)

[![Watch the one-minute tour](docs/media/kodi-reimagined-v1-tour.jpg)](docs/media/kodi-reimagined-v1-tour.mp4)

<sub>▶ A one-minute tour of Version 1. Click to play.</sub>

### [Download Version 1](https://github.com/onlykappa/Kodi-Reimagined/releases)

[Install](#install) · [Features](#features) · [Setup](#first-launch) · [FAQ](#faq) · [Report a bug](#reporting-a-bug) · [Roadmap](ROADMAP.md)

</div>

---

> **Version 1 is here.** This is the first official release of Kodi Reimagined for iPhone and Windows. It's out of beta.

## What it is

A customized **Kodi 21.3** with its own skin for each screen:

- **iPhone:** a portrait, touch-first app with a native Liquid Glass tab bar. One unsigned IPA that sets itself up on first launch. **Works on iOS 15.4 and later.**
- **Windows:** a wide app for mouse, keyboard and touch, on 16:9, 16:10 and 3:2 screens. One installer that updates itself.

Free. **On Windows, accounts are optional:** P2P streaming and downloading, Live TV and Sports all work without signing in to anything. On iPhone, Live TV and Sports need no account; bring your own debrid account for movies and shows.

## Features

| Feature | What it does | iPhone | Windows |
| --- | --- | --- | --- |
| **Streaming** | Pick a title, pick a quality (or let one tap choose), and it plays. | AllDebrid or TorBox | **P2P, no account**, or AllDebrid / TorBox for faster starts |
| **Downloading** | Save movies and whole seasons. Library shows what's ready, what's downloading and what's next. | AllDebrid or TorBox | **P2P, no account**, or AllDebrid / TorBox |
| **Live TV** | Free channels from Pluto, Plex, Samsung, Roku, Tubi and more, plus your own IPTV playlists. If one source fails, the app tries the next. | No account | No account |
| **Sports** | Live and upcoming games from ESPN: Live Now, a page per game, reminders and league filters. | No account | No account |
| **AirPlay** | Send the player to your TV and control it from the app. | Yes | Yes |
| **P2P** | Stream and download straight from peers with the built-in Elementum engine. Runs only while a VPN carries the traffic, and is bound to the VPN connection. | In development | **Yes** |

<details>
<summary><b>iPhone and Windows, side by side</b></summary>
<br>

<table>
<tr>
<th width="26%">iPhone</th>
<th width="74%">Windows</th>
</tr>
<tr>
<td align="center"><img src="docs/images/live.png" width="210" alt="iPhone Live TV"><br><sub><b>Live TV</b></sub></td>
<td align="center"><img src="docs/images/win/live-for-you.png" width="640" alt="Windows Live TV"><br><sub><b>Live TV</b></sub></td>
</tr>
<tr>
<td align="center"><img src="docs/images/sports.png" width="210" alt="iPhone Sports"><br><sub><b>Sports</b></sub></td>
<td align="center"><img src="docs/images/win/sports-live-now.png" width="640" alt="Windows Sports, Live Now"><br><sub><b>Sports: Live Now</b></sub></td>
</tr>
<tr>
<td align="center"><img src="docs/images/settings.png" width="210" alt="iPhone Settings"><br><sub><b>Settings</b></sub></td>
<td align="center"><img src="docs/images/win/settings-windows.png" width="640" alt="Windows Settings"><br><sub><b>Settings</b></sub></td>
</tr>
<tr>
<td align="center"><img src="docs/images/home.png" width="210" alt="iPhone Home"><br><sub><b>Home</b></sub><br><br><img src="docs/images/library.png" width="210" alt="iPhone Library"><br><sub><b>Library status</b></sub></td>
<td align="center"><img src="docs/images/win/movie-details.png" width="640" alt="Windows movie page"><br><sub><b>Movie page</b></sub><br><br><img src="docs/images/win/sports-game.png" width="640" alt="Windows sports game page"><br><sub><b>Sports game page</b></sub></td>
</tr>
</table>

<sub>Design boards with made-up titles. The video above shows the real app.</sub>

| | iPhone | Windows |
| --- | --- | --- |
| **Layout** | Portrait, touch first, native tab bar | Wide top bar: Home, Movies, Live, TV, Library, Search |
| **Controls** | Tap and swipe | Mouse hover and click, right-click menu, arrow keys, touch |
| **Get it** | Unsigned IPA, install with SideStore | Installer |

</details>

<details>
<summary><b>More details: streaming, P2P, downloading, Live TV, Sports</b></summary>

**Streaming.** Tap a movie or episode and the app asks how you'd like to watch, then shows the qualities to pick from. A title you downloaded once opens straight from its copy. Sources are found by the app itself, with no add-on to install.

**P2P (Windows).** With no debrid account, Stream and Download use peers through the bundled Elementum engine. P2P only starts while a VPN carries the traffic, and the engine is bound to the VPN connection so your home address isn't shared. It's slower to start than debrid.

**Downloading.** **Download** on a movie, or **Download Season** on a show. On iPhone the file is fetched through your debrid account into your Google Drive (or Files), checked and prepared for Kodi and AirPlay, then shown as ready in Library. On Windows it's saved to your PC. More: [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md).

**Live TV.** For you, Local, Sports, News and More, with an Edit page to choose what shows. Local news follows the area you type in. Add your own playlists; yours rank first. ABC, CBS, NBC, Fox, CNN, ESPN and similar channels are not free outside their own apps, so they are not here. Free alternatives are listed under their own names (ABC News Live, CBS News 24/7, NBC News NOW, NFL Channel).

**Sports.** Each game page lists the sources found for that exact game (same league, both teams, start time). If one will not open, try another. Set a reminder before a game starts.

</details>

## Install

| Device | Requirement | Tested on | Cost |
| --- | --- | --- | --- |
| **iPhone** | iOS 15.4 or later | iOS 15.4 (iPhone 7) and iOS 27.0.1 (iPhone 16 Pro) | Free |
| **Windows** | Windows 10/11, x64 | A real PC | Free |

**iPhone**

1. Download the Version 1 IPA from [Releases](https://github.com/onlykappa/Kodi-Reimagined/releases/tag/build-1373). It is **unsigned** on purpose.
2. Install it with **SideStore**: tap **+**, choose the file and wait for it to sign and install.
3. Open the app and let first-launch setup finish. That's it.

**Windows**

1. Download `Kodi-Reimagined-Setup-x64.exe` from the [Version 1 release](https://github.com/onlykappa/Kodi-Reimagined/releases/tag/windows-201).
2. Run it. The installer is unsigned, so SmartScreen warns you: choose **More info**, then **Run anyway**.
3. Updates install over the old version and keep your accounts and library. **Check for updates** is inside the app.
4. For P2P, turn on your VPN first.

## First launch

A short **Set up Kodi** checklist lets you sign in to only what you want. Each sign-in is a short **code**: open the link, enter the code, and the step gets a green tick. Anything you skip comes back later as a card on Home.

| Service | Needed for |
| --- | --- |
| **AllDebrid or TorBox** | Streaming and downloading on iPhone (either one). Optional on Windows |
| **Google Drive** | Your download library (otherwise downloads stay in Files) |
| **Trakt** | A personalized Home (optional) |
| **Notifications** | Sports and new-episode alerts (optional) |

Live TV and Sports work without signing in to anything. On Windows, P2P streaming and downloading do too.

## FAQ

<details>
<summary><b>The app stopped opening after a week.</b></summary>

Apps signed with a free Apple account expire after seven days. SideStore can refresh them in the background once it is set up with its pairing file. If it has already expired, open SideStore and refresh.
</details>

<details>
<summary><b>The first launch looks frozen.</b></summary>

First launch installs the bundled add-ons and turns on the skin. Let it finish before closing the app.
</details>

<details>
<summary><b>Do I need AllDebrid or TorBox?</b></summary>

On iPhone, for streaming and downloading movies and shows, yes: either one. On Windows, no: P2P streams and downloads without an account (use a VPN). Live TV and Sports need no account on either.
</details>

<details>
<summary><b>A live channel will not play.</b></summary>

The app tries the channel's other sources for you. If none start within about 30 seconds you get a message, and a channel that keeps failing is hidden for a day.
</details>

<details>
<summary><b>Where is ESPN, CNN or HBO?</b></summary>

Those channels are not free outside their own apps, so they are not included. Free alternatives are listed under their own names.
</details>

## Status

- **Version 1** on iPhone and Windows (2026-12-21).
- Known issues and what's next: [ROADMAP.md](ROADMAP.md). Details: [docs/ISSUES.md](docs/ISSUES.md).
- Every change is built and tested by CI. Account state, tokens, logs and media are never committed.

## Reporting a bug

1. In the app, open **Settings → Export diagnostic log** (Windows: **Settings → Tools and help → Export diagnostic log**).
2. On iPhone, find it in **Files → On My iPhone → Kodi → Kodi Logs**. On Windows, use the folder the message names.
3. [Open an issue](https://github.com/onlykappa/Kodi-Reimagined/issues/new): say what you tapped, what you expected and what happened, and drag the `.log` in (zip it if it is over 25 MB).
4. **Read the log first.** Common passwords and tokens are hidden, but not everything can be caught, and this repo is public.

## Your content, your responsibility

Kodi Reimagined is a **player**. It ships no movies, shows, sports or subscriptions. You choose what you connect (Google Drive, AllDebrid, TorBox, Trakt), under those services' own terms. Live TV lists are public streams from third parties and can change at any time. The app does not bypass logins, DRM or region limits. Copyright and licensing where you live are your responsibility; if you use P2P or torrent sources, use a VPN (on Windows the app requires one for P2P). Not affiliated with or endorsed by Kodi, Apple, ESPN or any service named here.

## Credits and license

Built on [Kodi](https://kodi.tv) (GPL-2.0-or-later) and a skin originally based on Arctic Fuse. Sports data from ESPN. Channel lists from [BuddyChewChew/app-m3u-generator](https://github.com/BuddyChewChew/app-m3u-generator) and [iptv-org](https://github.com/iptv-org/iptv), guides from [i.mjh.nz](https://i.mjh.nz). Bundled add-ons keep their own licenses.

The project's own code is under the [GNU GPL v2](LICENSE). Built with AI coding agents; their rules and logs are open in [docs/ai](docs/ai/README.md).
