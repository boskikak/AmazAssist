# Changelog

## 1.0.0b — AmazAssist Bridge beta

- Renamed the Home Assistant add-on to AmazAssist Bridge.
- Changed the add-on directory and slug to `amazassist_bridge`.
- Updated service labels, documentation and release version to `1.0.0`.
- Removed the Polish installation guide; retained the Polish README.
- Preserved the existing audio processing, Home Assistant integration, authentication and TCP port `8765`.

## 1.1.0-beta2 — AmazAssist Bridge beta

- Added support for voice responses using Home Assistant TTS. The Bridge now makes spoken replies available as MP3 files for playback on compatible watches.

## 2027.1.0b — AmazAssist Bridge beta

### ⚠️ Breaking Changes

- The shared Bridge token is no longer supported, even for single-user setups.
- For each person, add a name and a long-lived token from their own Home Assistant account under `users` in Bridge. Paste the same token into **Home Assistant token** in Zepp.

### 🚀 New Features

- Voice commands now run under each user's Home Assistant account.
- Added conversation context for follow-up questions.
- Optional MQTT discovery adds a device per user with an Assist pipeline selector, status, last seen and processing times.

### ⚡ Improvements

- Reduced delays when sending recordings to Assist.
- Added timestamps and processing times to Bridge logs.
- **Total processing time** now measures time spent on the watch's *Processing* screen.

### 🐛 Bug Fixes

- Fixed missing processing times and incorrect `error` states after successful commands with fast replies.
