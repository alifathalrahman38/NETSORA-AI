# NETSORA AI — Android APK signing (direct installation)

NETSORA AI is distributed directly as an Android APK. This project does not build or upload a Google Play AAB.

## Create a private signing key on your own computer

Install JDK 17 or newer, then run:

```bash
keytool -genkeypair -v -keystore netsora-upload.jks -keyalg RSA -keysize 4096 -validity 10000 -alias netsora-upload
```

Keep the keystore and both passwords in a secure offline backup. Do not send them in chat or commit them to GitHub.

## Add GitHub Actions secrets

Open Settings → Secrets and variables → Actions and add:

| Secret | Value |
|---|---|
| ANDROID_KEYSTORE_BASE64 | Base64-encoded contents of netsora-upload.jks |
| ANDROID_KEYSTORE_PASSWORD | Keystore password |
| ANDROID_KEY_ALIAS | netsora-upload |
| ANDROID_KEY_PASSWORD | Key password |

Windows PowerShell to create the Base64 text:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("netsora-upload.jks")) | Set-Content -NoNewline ANDROID_KEYSTORE_BASE64.txt
```

## Build the direct-install APK

1. Open Actions → NETSORA Android and Windows Agent Builds.
2. Choose Run workflow on main.
3. Wait for the android-signed-apk job.
4. Download NETSORA-AI-Android-release-APK.

The workflow produces a signed APK only. It does not create an AAB or publish anything to Google Play. The regular push workflow continues to produce a debug APK for quick testing.
