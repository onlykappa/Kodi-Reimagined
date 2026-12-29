<div align="center">

# Kodi Reimagined

### Kodi with a new face and its own sources built in. Nothing to hunt down, nothing to piece together.

**Windows is out now (Version 1.4).** iPhone is in the works. Android comes after it.

[Download for Windows](https://github.com/onlykappa/Kodi-Reimagined/releases/tag/windows-239) · [How it works](#how-it-works) · [Features](#features) · [Install](#install) · [Questions](#questions) · [Report a bug](#report-a-bug)

![License](https://img.shields.io/github/license/onlykappa/Kodi-Reimagined)

<br>

<img src="https://github.com/onlykappa/Kodi-Reimagined/releases/download/windows-239/1-home.png" width="860" alt="The Home page of Kodi Reimagined on Windows, with a big picture on top and rows of films below">

<sub>Kodi Reimagined on Windows. Titles shown are public catalogue entries; nothing here comes from a real account.</sub>

</div>

---

## What it is

Kodi Reimagined is a customized **Kodi** with its own design, page by page, made for the screen you hold. You pick a film, a show, a game or a channel, and it plays. The app finds the places to play it from by itself, so there is no add-on to install and no list to keep up.

It is free. On Windows you do not need an account to start.

| | Where it stands today |
| --- | --- |
| **Windows** | **Version 1.4**, public. Wide pages for mouse, keyboard and touch. [Get it](https://github.com/onlykappa/Kodi-Reimagined/releases/tag/windows-239). |
| **iPhone** | The public release is still the first one (Version 1, build 1373). A new iPhone app is in the works. |
| **Android** | Comes after the new iPhone app. |

No dates, no promises. On phones, P2P is not there yet: **coming later**.

## How it works

1. **Pick something.** A film, an episode, a live channel or a game, from pages built for the couch and the desk.
2. **The app finds it.** It searches its own list of places, called **Providers**, and offers the qualities it found. One tap can choose for you.
3. **If one place fails, it tries the next.** A site that is down or refuses the app is skipped, and the **Providers** page tells you which and why.
4. **It keeps itself in shape.** When a place keeps failing, the app quietly tries to repair it, never during a film.

Optional accounts make it faster. A debrid account (AllDebrid, TorBox, Real-Debrid or Premiumize) gives quick starts. Trakt personalizes Home. Google Drive keeps downloads. None of them is needed for Live TV, Sports or, on Windows, P2P.

## Not a generic Kodi build

Most Kodi builds are a skin plus a pile of add-ons that you install, sign in to and keep working yourself. Kodi Reimagined is built the other way round.

| | A generic Kodi build | Kodi Reimagined |
| --- | --- | --- |
| **Look** | One skin for every screen | Its own pages for each screen: wide for Windows, portrait for iPhone |
| **Finding something to watch** | You install and maintain add-ons | The app searches by itself. No add-on to install |
| **When something breaks** | You hunt for which add-on died | The **Providers** page shows every place the app looks, what works and why not. **Repair** tries again |
| **Sign-ins** | Add-on by add-on | One short checklist, each sign-in is a code. Skip any step and it comes back later as a card on Home |
| **Live TV and Sports** | Another add-on | Built in: free channels and a page for every game |
| **P2P** | Another add-on, any network | Bundled engine, only while a VPN carries the traffic |
| **Updates** | Manual | One installer that installs over the old version and keeps your settings and sign-ins |

## Features

### The core, from Version 1

- **Streaming.** Pick a title, pick a quality (or let one tap choose), and it plays.
- **Downloading.** Save films and whole seasons. Library shows what is ready, what is downloading and what is next.
- **Live TV.** Free channels from Pluto, Plex, Samsung, Roku, Tubi and more, plus your own IPTV playlists. If one source fails, the app tries the next.
- **Sports.** Live and upcoming games from ESPN: Live Now, a page per game, reminders and league filters.
- **P2P on Windows.** Stream and download straight from peers with the built-in Elementum engine, with no account. It runs only while a VPN carries the traffic.
- **Debrid, if you want it.** AllDebrid, TorBox, Real-Debrid or Premiumize for faster starts.
- **AirPlay.** Send the player to your TV and control it from the app. Still **experimental**: errors may happen.

### New in Version 1.4 (Windows)

- **Home, Movies, TV and Live, all new.** Cleaner rows, with the menu right in the middle.
- **Sports gets its own tab.** Game day is one press away.
- **A whole new Providers page.** Every place the app looks, what works and what does not, with an honest reason. **Check all** goes through every provider and counts along.
- **It repairs itself.** When a site keeps failing, Kodi quietly tries to fix it, never during a film.
- **It remembers links.** Your link history grows as you search. The page shows the total, and it only goes up.
- **Meet the cast.** Pick an actor for their story, best work and films.
- **Arrow keys on the new pages and in the player.** A ring shows where you are.
- **A player for the couch.** A ring on every button and a thicker bar. Trailers open in their own window.
- **A cleaner show page.** One season bar, Play always there, whole descriptions.
- **Fast.** On our test PC, a show with 40 seasons opened in under three seconds.

<table>
<tr>
<td width="50%" align="center"><img src="https://github.com/onlykappa/Kodi-Reimagined/releases/download/windows-239/2-sports.png" alt="The Sports tab: games on now, upcoming games and leagues"><br><sub><b>The Sports tab</b></sub></td>
<td width="50%" align="center"><img src="https://github.com/onlykappa/Kodi-Reimagined/releases/download/windows-239/3-providers.png" alt="The Providers page: how many providers work, and why the others do not"><br><sub><b>The Providers page</b></sub></td>
</tr>
<tr>
<td colspan="2" align="center"><img src="https://github.com/onlykappa/Kodi-Reimagined/releases/download/windows-239/4-actor.png" width="640" alt="An actor page with a short story and best known films"><br><sub><b>An actor page</b></sub></td>
</tr>
</table>

<details>
<summary><b>More details: streaming, P2P, downloading, Live TV, Sports</b></summary>
<br>

**Streaming.** Tap a film or episode and the app asks how you would like to watch, then shows the qualities to pick from. A title you downloaded once opens straight from its copy.

**P2P (Windows).** With no debrid account, Stream and Download use peers through the bundled Elementum engine. P2P only starts while a VPN carries the traffic, and the engine is bound to the VPN connection so your home address is not shared. It is slower to start than debrid.

**Downloading.** **Download** on a film, or **Download Season** on a show. On Windows it is saved to your PC. More in [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md).

**Live TV.** For you, Local, Sports, News and More, with an Edit page to choose what shows. Local news follows the area you type in. Add your own playlists; yours rank first. ABC, CBS, NBC, Fox, CNN, ESPN and similar channels are not free outside their own apps, so they are not here. Free alternatives are listed under their own names (ABC News Live, CBS News 24/7, NBC News NOW, NFL Channel).

**Sports.** Each game page lists the sources found for that exact game (same league, both teams, start time). If one will not open, try another. Set a reminder before a game starts.

**Providers.** Torrent, Sports, Hosted file and Live TV providers each have their own list. A site that is down, one that refuses the app and one that just does not have the test title are told apart. **Link history** shows what was found and where, and can check links again.

</details>

## Install

### Windows

Needs Windows 10 or 11, 64-bit. Free.

1. Download **Kodi-Reimagined-Setup-x64.exe** from the [Version 1.4 release](https://github.com/onlykappa/Kodi-Reimagined/releases/tag/windows-239). The release page also lists the installer's SHA-256.
2. Run it. The installer is unsigned, so Windows SmartScreen warns you: choose **More info**, then **Run anyway**.
3. Version 1.4 installs over Version 1.3 and keeps your settings and sign-ins. Later updates install over the old version the same way.
4. For P2P, turn on your VPN first.

### iPhone and Android

The new iPhone app is in the works, and Android comes after it.

<details>
<summary><b>The first iPhone release (Version 1) is still available</b></summary>
<br>

Needs iOS 15.4 or later. Free.

1. Download the Version 1 IPA from the [iPhone release](https://github.com/onlykappa/Kodi-Reimagined/releases/tag/build-1373). It is **unsigned** on purpose.
2. Install it with **SideStore**: tap **+**, choose the file and wait for it to sign and install.
3. Open the app and let first-launch setup finish.

On iPhone, streaming and downloading need an AllDebrid or TorBox account. Live TV and Sports need no account. P2P is not there: coming later.

Apps signed with a free Apple account expire after seven days. SideStore can refresh them in the background once it is set up with its pairing file. If it has already expired, open SideStore and refresh.

</details>

## First start

A short **Set up Kodi** checklist lets you sign in to only what you want. Each sign-in is a short **code**: open the link, enter the code, and the step gets a green tick. Anything you skip comes back later as a card on Home.

| Service | Needed for |
| --- | --- |
| **AllDebrid, TorBox, Real-Debrid or Premiumize** | Faster starts. Optional on Windows |
| **Google Drive** | Your download library. Optional |
| **Trakt** | A personalized Home. Optional |
| **Notifications** | Sports and new-episode alerts. Optional |

Live TV and Sports work without signing in to anything. On Windows, P2P streaming and downloading do too.

## Questions

<details>
<summary><b>Windows says it protected my PC.</b></summary>

That is SmartScreen, because the installer is not signed. Choose **More info**, then **Run anyway**.
</details>

<details>
<summary><b>Do I need a debrid account?</b></summary>

On Windows, no: P2P streams and downloads without an account (use a VPN). A debrid account only makes starts faster. Live TV and Sports need no account.
</details>

<details>
<summary><b>A site on the Providers page says it is down, or "recheck".</b></summary>

Some sports and torrent sites are down or refuse the app, and the page says which. Use **Repair**: it tries again, looks for a new address and tells you what it did. A few torrent sites can say Working and still have nothing to play.
</details>

<details>
<summary><b>A live channel will not play.</b></summary>

The app tries the channel's other sources for you. If none start within about 30 seconds you get a message, and a channel that keeps failing is hidden for a day.
</details>

<details>
<summary><b>Where is ESPN, CNN or HBO?</b></summary>

Those channels are not free outside their own apps, so they are not included. Free alternatives are listed under their own names.
</details>

<details>
<summary><b>Is AirPlay working?</b></summary>

It is still experimental. Errors may happen.
</details>

<details>
<summary><b>I updated from 1.3 and something I used is gone.</b></summary>

Prism, POV, Otaku, Jacktook and Magneto no longer come with the app. If you update from 1.3, POV can still be there: you can turn it off or remove it under Add-ons. If you used a debrid key in 1.3, make a new one after updating.
</details>

## Report a bug

1. In the app, open **Settings → Reimagined settings → Export diagnostic log**.
2. Use the folder the message names to find the `.log`.
3. [Open an issue](https://github.com/onlykappa/Kodi-Reimagined/issues/new): say what you pressed, what you expected and what happened, and drag the `.log` in (zip it if it is over 25 MB).
4. **Read the log first.** Common passwords and tokens are hidden, but not everything can be caught, and this repo is public.

On the first iPhone release, the log is in **Files → On My iPhone → Kodi → Kodi Logs**.

## Known in Version 1.4

- Some sports and torrent sites are down or refuse the app. The Providers page shows which.
- Picking another trailer while one is failing can freeze the app. Pressing Back in the very first moment of opening a trailer leaves its window loading: press Back again.
- AirPlay is still experimental.

What is next: [ROADMAP.md](ROADMAP.md). All known issues: [docs/ISSUES.md](docs/ISSUES.md).

## Your content, your responsibility

Kodi Reimagined is a **player**. It ships no movies, shows, sports or subscriptions. You choose what you connect (Google Drive, a debrid service, Trakt), under those services' own terms. Live TV lists are public streams from third parties and can change at any time. The app does not bypass logins, DRM or region limits. Copyright and licensing where you live are your responsibility; if you use P2P or torrent sources, use a VPN (on Windows the app requires one for P2P). Not affiliated with or endorsed by Kodi, Apple, ESPN or any service named here.

## Credits and license

Built on [Kodi](https://kodi.tv) (GPL-2.0-or-later) and a skin originally based on Arctic Fuse. Sports data from ESPN. Channel lists from [BuddyChewChew/app-m3u-generator](https://github.com/BuddyChewChew/app-m3u-generator) and [iptv-org](https://github.com/iptv-org/iptv), guides from [i.mjh.nz](https://i.mjh.nz). Bundled add-ons keep their own licenses.

The project's own code is under the [GNU GPL v2](LICENSE). Built with AI coding agents; their rules and logs are open in [docs/ai](docs/ai/README.md). The privacy notice is at [docs/privacy.html](docs/privacy.html).
