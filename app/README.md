# scorillion app (iOS + Android)

The game in `../site` wrapped with [Capacitor](https://capacitorjs.com) so it can go on the App Store and Google Play.

## what the app adds on top of the website
- **plays offline**: the whole game ships inside the app. When there's signal it pulls the latest data from scorillion.io, so the daily game matches the site and the weekly data refresh reaches the app without an App Store update.
- **daily reminder** (menu > REMINDER): a 10 AM nudge, skipped on days you already played, with your streak in it.
- **share sheet**: "SHARE RESULT" opens the phone's share menu (iMessage, IG, etc.) instead of copy-paste.
- **haptics**: a buzz on every answer, a big one for a 🐐.
- **home screen widget** ("play scorillion", **not in 1.0**: it showed up all black in TestFlight on Dec 16, so the app no longer embeds it until it's fixed for 1.1; to turn it back on, re-add `ScorillionWidget.appex` to the App target's Embed Foundation Extensions phase and its target dependency): a small square with the goat, PLAY SCORILLION and "game #N is live". Once you've played, it shows your score and a countdown to the next game (midnight ET). iOS: `ios/App/ScorillionWidget` (WidgetKit) + `App/WidgetPlugin.swift`; Android: `ScorillionWidget.java` + `WidgetPlugin.java`. The game sends today's date + score through `APP.widget()` in `index.html`.
- portrait-locked, full-screen, pixel goat icon and dark splash.

## what the app leaves out
- **the past-games archive** (and its Stripe paywall, email sign-in and "PLAY PAST GAMES" links). Apple and Google don't allow selling it through Stripe inside an app, so it stays website-only. `index.html` hides it when `APP.native`, and `scripts/copy-web.mjs` strips the links and stops the build if a Stripe or archive link sneaks into another page.
- ads (AdSense) and Google Analytics.

The website also became an installable home-screen app (`site/manifest.webmanifest`, `site/sw.js`), and `site/privacy.html` is the privacy policy the stores ask for.

## when to ship an app update
Data updates (the weekly refresh, new prompts in `site/data`) reach the app on their own.
Changes to the game code in `site/index.html` (rules, slate logic, new screens) only reach the app after a new build.
If slate logic changes, ship the app update the same day, or the app and the site could serve different daily games.

## build it (on a Mac)
Needs Node 24+, Xcode (free, Mac App Store), and for Android, Android Studio.

    cd app
    npm install
    npm run ios        # copies site/ into the app, then opens Xcode
    npm run android    # same, opens Android Studio

In Xcode: pick the **App** target > Signing & Capabilities > Team = your Apple Developer account. Then Product > Archive > Distribute App > App Store Connect.
Do the same for the **ScorillionWidget** target (same Team). Both targets use the App Group `group.io.scorillion.app`; with "Automatically manage signing" on, Xcode registers it for you the first time.
Before each new upload, bump the version on both targets (General > Version / Build).

Icons: `python3 app/scripts/make_icons.py` (from the repo root) redraws them from the pixel goat, then `npm run icons` fills the iOS and Android icon sets.

The **App builds** GitHub Action checks that both apps compile on every PR that touches `site/` or `app/`, and attaches a debug Android APK you can install on an Android phone to test.

## store listing basics
- name: Scorillion · bundle id: `io.scorillion.app` · category: Games > Trivia (secondary: Sports)
- privacy policy: https://scorillion.io/privacy.html · support: https://scorillion.io
- App Privacy answers (App Store Connect): collects **Gameplay Content** and a **User ID** (the random anonymous player id), used for **App Functionality** and **Analytics**, **not linked** to identity, **no tracking**.
- age rating: no objectionable content (4+)
- uses no encryption beyond HTTPS (already declared in Info.plist, so no export question)
