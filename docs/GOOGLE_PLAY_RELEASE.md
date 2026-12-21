# NETSORA AI — Google Play release checklist

## Build configuration
- Android application ID: `com.netsora.ai`
- Current project version: `2.5.10` (`versionCode 2510`)
- Minimum Android: API 23
- Target Android: API 36
- Play delivery format: signed Android App Bundle (`.aab`), not the debug APK.

## Signing — owner action required
The release workflow expects these GitHub Actions repository secrets:
- `ANDROID_KEYSTORE_BASE64`: base64-encoded upload keystore file.
- `ANDROID_KEYSTORE_PASSWORD`
- `ANDROID_KEY_ALIAS`
- `ANDROID_KEY_PASSWORD`

Keep a secure offline backup of the keystore and passwords. Never commit the keystore or passwords to the repository. If Play App Signing is used, this is the upload key, not Google's app-signing key. Do not replace an established upload key without following Google's reset process.

After the secrets are configured, run **NETSORA Android and Windows Agent Builds** manually from GitHub Actions. The `android-play-bundle` job will produce `NETSORA-AI-Google-Play-AAB`. The normal push build produces a debug APK only.

## Store listing and policy work still requiring owner confirmation
- Create/verify the Google Play developer account and app listing.
- Confirm the public developer name and support email.
- Review the published privacy policy at `https://alifathalrahman38.github.io/NETSORA-AI/privacy.html`.
- Complete the Play Console Data safety form based on the final app and all enabled Agent/controller integrations.
- Declare app access instructions and provide a reviewer demo account only if the app later requires one.
- Supply app icon, phone screenshots, short description, full description, and content rating answers.
- Complete any Play Console testing-track or new-account testing requirements shown in the account.
- Test the signed AAB on physical Android devices before production rollout.

## Technical release gates
- Verify API 36 behavior, including edge-to-edge layout and Android 16 device compatibility.
- Test discovery on real Wi-Fi routers and compare discovered IP/MAC/vendor/device role against router inventory.
- Test MikroTik RouterOS 6.49 and 7, UniFi, SNMPv3, and Windows Agent separately.
- Verify that local discovery and controller integrations do not expose credentials or inventory to an unintended remote endpoint.
- Verify data deletion/export behavior and privacy disclosures.

## Current limitation
The Android app currently loads its interface from GitHub Pages and uses a native Android bridge for local IPv4 discovery. RouterOS/UniFi/SNMP controller access depends on the separately installed NETSORA Agent. A passing CI build is not proof of real-school network validation or Play approval.
