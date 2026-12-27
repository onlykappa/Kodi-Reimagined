# Windows shared-backend regression gate

Run `.github/workflows/windows-regression.yml` through PR checks or workflow_dispatch
on `feature/windows-desktop`. Jobs use Python 3.11 on Windows and Linux, isolated
processes for existing test scripts, synthetic accounts and fake HTTP services.
No private accounts, extra test framework or duplicated media backend are needed.

| Existing suite | Checks | Coverage |
| --- | ---: | --- |
| test_private_file.py | 4 | Account persistence, failure cleanup, actual OS permissions |
| test_file_lock.py | 4 | Concurrent profile updates and lock release |
| test_prepare_downloads.py | 62 | Preparation state and recovery fixtures |
| test_debrid_drive.py | 75 | Drive download queue, copying and recovery |
| test_episode_watch.py | 37 | Episode tracking and selection integration |
| test_drive_upload_pieces.py | 2 | Upload-piece behavior |
| test_debrid_token.py | 13 | Token mirroring, unavailable profile, reader timing |
| test_debrid_account.py | 20 | Sign-in, sign-out and service health |
| test_torbox.py | 39 | TorBox API, accounts and routing |
| test_torbox_downloads.py | 12 | TorBox download pipeline |
| test_prepare_accounts.py | 4 | Preparation account ownership |
| test_account_switch.py | 3 | Account switching |
| test_elementum_cloud.py | 18 | Selected-source interception and queue routing |
| test_drive_accounts_page.py | 9 | Existing account properties and entry wiring |
| test_drive_target.py | 9 | Download-account selection and removal |
| test_download_e2e.py | 8 | Simulated download pipeline, retries and duplicates |
| **Total per OS** | **319** | **Fixture regression evidence** |

The Linux job also runs `python -B scripts/check_project.py`. Changes to test
scripts now trigger the gate. Each OS completes independently if the other fails;
job timeout is 15 minutes. Failures and fixes stay in docs/ISSUES.md.

These tests do not validate Windows Kodi startup, rendering, actual authentication
in a browser, native codecs or Elementum execution, live-provider availability,
installer/portable artifacts, performance, or actual iOS device behavior. Those
acceptance tasks remain on WINDOWS-ROADMAP.md.

## Verified result

[Run 48397532973](https://github.com/onlykappa/Kodi-Ios/actions/runs/48397532973)
passed both jobs at commit 83d4316d on 2026-12-09: 319 checks per OS and Linux
project scanner. Previous fresh-runner cache leakage and its repair are retained
in docs/ISSUES.md. No real accounts or media were used.
