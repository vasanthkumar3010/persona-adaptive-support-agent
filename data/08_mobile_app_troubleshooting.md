# Mobile App Troubleshooting

## Section: App Crashes on Launch
If the mobile app crashes immediately on launch, first ensure the app is updated to the latest version from the App Store or Play Store, since crash fixes are shipped frequently. If the crash persists after updating, uninstalling and reinstalling the app resolves most launch crashes caused by corrupted local cache.

## Section: Push Notifications Not Working
Push notifications require the app to have notification permissions enabled at the OS level (Settings > Notifications on iOS, App Info > Notifications on Android). Notifications also stop working if the device has been offline for more than 30 days, requiring the app to be reopened once to re-register the device token.

## Section: Offline Mode Limitations
The mobile app supports limited offline mode: previously loaded data can be viewed, but new entries created offline are queued and only sync once connectivity is restored. Offline changes older than 7 days without sync may be discarded to prevent stale data conflicts.

## Section: Mobile vs Desktop Feature Parity
Some advanced features, including bulk editing and custom report builder, are currently desktop-only and not available on mobile due to UI complexity constraints. There is no committed timeline for mobile parity on these specific features.
