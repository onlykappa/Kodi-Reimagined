# Provider archive rights and notice inventory

Date: 2026-11-24. Scope: 28 archive inputs in `migration/provider-fallback/source-lock.json`, retrieved from the existing private release and matched against the current SHA256 lock. The separately licensed Otaku mapping database is outside this archive review. This is a filename/metadata inventory and targeted header review, not a file-by-file rights clearance or legal opinion. A manifest declaration does not establish rights to individual images or bundled third-party code. Counts are archive members by image filename extension; they do not identify owners or licenses.

| Package | Manifest license text | License/notice filenames found | Image files |
| --- | --- | --- | ---: |
| plugin.video.jacktook | GPL-2.0-only | `plugin.video.jacktook/LICENSE` | 51 |
| plugin.video.pov | GNU GENERAL PUBLIC LICENSE. Version 3, 29 June 2007 | None found | 84 |
| script.module.magneto | GNU GENERAL PUBLIC LICENSE. Version 3, 29 June 2007 | None found | 19 |
| plugin.video.otaku | GPL-3.0 | None found | 42 |
| context.otaku | GPL-3.0 | None found | 441 |
| plugin.video.prism | GNU GENERAL PUBLIC LICENSE. Version 3, 29 June 2007 | None found | 394 |
| context.prism | GNU GENERAL PUBLIC LICENSE. Version 3, 29 June 2007 | None found | 4 |
| plugin.video.thecrew | GNU GENERAL PUBLIC LICENSE. Version 3, 29 June 2007 | None found | 8 |
| script.module.thecrew | GNU GENERAL PUBLIC LICENSE. Version 3, 29 June 2007 | None found | 2 |
| script.module.resolveurl | None found | None found | 15 |
| script.module.requests | Apache-2.0 | `script.module.requests/LICENSE.txt` | 1 |
| script.module.routing | GPL-3.0 | `script.module.routing/LICENSE.txt` | 1 |
| script.module.beautifulsoup4 | MIT | `script.module.beautifulsoup4/LICENSE.txt` | 1 |
| script.module.pyqrcode | BSD-3-Clause | `script.module.pyqrcode/LICENSE.md` | 1 |
| script.module.unidecode | GPL-2.0-or-later | `script.module.unidecode/LICENSE.txt` | 1 |
| script.module.myconnpy | GPLv2 | `script.module.myconnpy/LICENSE.txt` | 1 |
| script.module.simplejson | MIT | `script.module.simplejson/LICENSE.txt` | 1 |
| script.module.six | MIT | `script.module.six/LICENSE.txt` | 1 |
| script.module.inputstreamhelper | MIT | `script.module.inputstreamhelper/LICENSE.txt` | 1 |
| script.module.kodi-six | GPL v.3 | `script.module.kodi-six/LICENSE.txt` | 1 |
| script.module.certifi | MPL-2.0 | `script.module.certifi/LICENSE.txt` | 1 |
| script.module.chardet | LGPL-2.1 | `script.module.chardet/LICENSE.txt` | 1 |
| script.module.idna | BSD-3-Clause | `script.module.idna/LICENSE.txt` | 1 |
| script.module.urllib3 | MIT | `script.module.urllib3/LICENSE.txt` | 1 |
| script.module.soupsieve | MIT | `script.module.soupsieve/LICENSE.txt` | 1 |
| script.thecrew.artwork | GNU GENERAL PUBLIC LICENSE. Version 3, 29 June 2007 | None found | 436 |
| repository.loop | None found | None found | 2 |
| prism-a4k | None found | `a4kScrapers-3ef39b8a0a185a3c9f1127a2b44f99f830299e2a/LICENSE`; `a4kScrapers-3ef39b8a0a185a3c9f1127a2b44f99f830299e2a/providerModules/a4kScrapers/third_party/aws_requests_auth/LICENSE` | 0 |

## Targeted findings and decisions still needed

- **POV and Magneto:** current archive hashes are owner-selected private release bytes, not the unavailable original commit's verified bytes. The archived manifests declare GPL v3, but neither package includes a separate license or notice file. Magneto's `lib/magneto/modules/dom_parser.py` credits Parsedom authors without separate terms. The 84 POV images and 19 Magneto images lack established per-image provenance. Source origin, modifications, complete corresponding source and artwork rights remain unverified; do not present the archive label as upstream authorship proof.
- **Jacktook:** the archive contains a top-level GPL license but also vendors five Segno files with Lars Heuer copyright/BSD headers and a reported Segno version of 1.6.6. No separate Segno license was found in that archive. All five files differ from the corresponding files at Segno tag 1.6.6 (commit `9b67a3f2914be966c35dd8f00bef19d01b9ec68e`); this is not a claim that the upstream tag is the exact source of the modifications. The upstream tag's BSD text has been added as a separate notice and will be staged by the existing license-text mechanism. The bundled headers retain their own copyright years. Verify the exact origin and changes to the vendored files and review the 51 images separately.
- **Otaku:** the add-on's bundled `resources/lib/ui/pyaes/__init__.py` retains Richard Moore's MIT copyright and permission text; the installer copies retained archive files. The 42 add-on images and 441 context images have no established individual rights in this inventory. Separate mapping database terms remain unresolved and are tracked separately.
- **Prism/a4kScrapers:** the a4k archive contains an MIT license and an additional BSD notice under `providerModules/a4kScrapers/third_party/aws_requests_auth/LICENSE`; the existing selective installer retains both. Its bundled pyparsing file contains an MIT notice, while the bundled cloudscraper subtree lacks an identified separate license file in this scan. Its exact source/version and license need review. Prism's 394 images and context add-on's four images need individual provenance review.
- **Crew/ResolveURL/Loop:** Crew manifests declare GPL v3; `script.module.resolveurl/lib/resolveurl/__init__.py` has a GPL-3-or-later header despite no manifest license text. The Crew artwork package alone contains 436 images and no discovered license/notice filename: its GPL manifest does not settle rights to those images. Loop's small repository package has no manifest license text or notice file found. Identify the owners and terms of included artwork and Loop source before claiming redistribution clearance.
- **Supporting modules:** the inventory lists embedded license files as evidence, not a determination that every embedded file is covered by that text. For reused preexisting add-ons, the installer keeps the preexisting version and its contents rather than copying the locked archive, so any distribution notice audit must also inspect the actual staged copy.

Before a redistribution-ready claim, trace each applicable source and image to an identifiable licensor and terms, retain required notices in the actual distributed package, establish corresponding source for modified copyleft components, and exclude or replace material whose terms cannot be established. The user selected POV/Magneto for use pending review; that selection does not establish third-party rights. No archive or image was newly published by this review.

## Cloudscraper notice follow-up (2026-11-25)

The a4kScrapers vendored cloudscraper declares `__version__ = '1.2.60'`. The upstream 1.2.60 tag resolves to commit `d54abb0fac5743eb7122debe9807eec541613a0b` and its LICENSE is MIT (VeNoMouS and Anorov). Comparing archive members with that exact upstream tree found 10 identical files, 10 differing files, and two not present at the compared paths, including a separately MIT-noticed pyparsing file. The upstream MIT text is retained and staged through the existing notice mechanism; these differences do not establish the origin or license of every added or modified file. Exact modification provenance and complete third-party/image review remain open.

## POV/Magneto comparison with a later upstream revision (2026-11-25)

The current public `kodifitzwell/repo` revision `be015323985841219da1b0147f16d3fca5b14447` provides Magneto 6.11.01. Its archive SHA256 is `2170ee5670c27fc75ddd0ba4677112cfd2a924b56379de1e97fd44de69cb83bc`, distinct from both the missing original archive and the owner-selected private archive. A path-by-path comparison of decompressed regular file bytes found all **54 paths and contents identical** to the selected private archive. This establishes file-content equivalence with that later upstream package, not ZIP identity, the missing commit's contents, or the rights to each embedded file or image. Retain the original and selected hashes in the lock.

That later revision contains POV 6.11.04, not the selected 6.11.03. Its archive SHA256 is `830a09f6340e03084bec3f19b2d941342a18484699572c3704fe09cc021aa0b2`. A file comparison found 194 identical paths, 13 changed paths, one path only in the later package and three paths only in the selected package. This is a cross-version comparison, not an identification of the selected archive's exact original source. The missing original POV commit is still unavailable. Neither comparison establishes individual artwork rights or complete corresponding-source provenance.

A targeted Pillow metadata scan of PNG/JPEG/GIF/WebP members found artist/copyright/license-like metadata keys in 2 of 436 Crew artwork images and none of the 441 Otaku context, 394 Prism, 84 POV, or 19 Magneto images checked. The two Crew entries had EXIF artist fields but no terms established by this scan. This only checks a limited set of metadata keys; missing metadata does not prove no rights or identify a licensor, and IPTC/XMP, attribution elsewhere, and actual licensing require independent review. The two image paths are `script.thecrew.artwork/resources/fanart/tabletennis_fanart.jpg` and `script.thecrew.artwork/resources/media/thecrew/waste.png`.

A follow-up Python AST comparison of the five bundled Segno files against upstream 1.6.6, with module/class/function docstrings removed, found `consts.py` structurally identical and the other four structurally different. This is a limited structural comparison, not a semantic or license audit; it reinforces that the vendored files must not be described as an unmodified copy of that tag.

## Hosted file sites (added 2026-12-24)

`hosted_sources.py` reads public pages of a free file site (4KHDHub) and the file hosts it links to. It uses no account, token or cookie, does not solve or bypass a challenge page, and contacts public https addresses only. The site's content is release-group copies with no licence; whether to offer it is the owner's decision (DEC-HOST-001). Third-party code: none copied. The page shapes and the gate's decoding steps were read from Sootio (`sooti/sootio-stremio-addon`, Apache-2.0; its LICENSE says Apache-2.0 while its package file says MIT) and checked on live pages. The two Nuvio plugin repos that mention 2Peckle have no licence and PenguPlay is closed; none of them is used.

## Outside fallback server: sooti.info (added 2026-12-25)

`stremio_source.py` can ask one outside server, `https://sooti.info`, as the last resort of the free route. Sir accepted this dependency on 2026-12-25 and decided it stays on for 1.3; a release still needs Sir's approval.

**When it is asked.** Only after a press of Play, and only when all of these hold: no debrid service is signed in (a service switched off on the Accounts page still counts as signed in), P2P is off, our own sources (4KHDHub, then the Internet Archive) found nothing, and more than 2 seconds of the 30-second search remain. If the sign-in or the P2P switch cannot be read, it is not asked. Nothing is asked at start-up, from a title page or in the background, and there are no retries.

**What is sent.** One request for a film or episode by its IMDb id (with season and episode numbers for a show). Where a play carries only the TMDb id (Continue Watching, Next Episode), the app first asks TMDb (`api.themoviedb.org`, with the TMDb Helper's key, as for other title details) for the film's or the show's IMDb id, by that TMDb id and never by title, at most 4 seconds, and only when the server is about to be asked; the answer is kept in the app's TMDb cache. With no IMDb id the server is not asked. The server therefore sees the user's IP address and which title was asked for. No account, key or cookie is sent. The request carries the same desktop-browser User-Agent as our other page requests. Each file address it returns is then checked from the user's device (User-Agent `KodiReimagined`) and, if played, streamed from the host that holds it, which also sees the IP address.

**What is switched on.** Only its Internet Archive configuration (`httpInternetArchive`), with no debrid key and no proxy. It overlaps with our own Internet Archive source (`archive_sources.py`): it is another chance of finding a playable file, not additional films, and it is not Sootio's full provider catalogue.

**What is not known or promised.** It is one developer's shared server. No third-party terms were found published (that is not a permission, and not a prohibition). Its capacity and reliability are unknown, and there is no promise it stays up. Its first answer for a title has been seen to come back empty after about 7 seconds.

**Limits on our side.** At most 10 requests in 10 minutes from one installation. A refusal or a rate limit (from the server or a file host it names) rests it for the time the answer asks for, up to 24 hours, else 15 minutes; this is kept across restarts in `stremio_limits.json` in the app's data folder, which holds times only. A server that is down, slow or answers badly ends in the ordinary "nothing found".

**Rights.** The files are what the Internet Archive serves: items their uploaders say they may share. An item can still be wrongly uploaded, and this project has not checked rights title by title. No Sootio code is copied.
