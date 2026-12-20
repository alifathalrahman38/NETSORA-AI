# NETSORA AI — Android upload-key setup

A signed Google Play AAB requires a keystore and four GitHub Actions secrets.
The repository does not contain the keystore or its passwords. Generate the
upload key on a trusted computer and keep an encrypted offline backup.

## 1. Generate the upload keystore locally

Install a JDK (Java 17 or newer), then run:

```bash
keytool -genkeypair -v -keystore netsora-upload.jks -keyalg RSA -keysize 4096 -validity 10000 -alias netsora-upload
```

Choose strong passwords when prompted. Do not put passwords in the command
line, source code, repository, or chat. Keep the JKS file and passwords in a
secure offline backup. Losing this upload key can complicate future updates.

## 2. Prepare the Base64 value

Linux/macOS:

```bash
base64 -w 0 netsora-upload.jks > ANDROID_KEYSTORE_BASE64.txt
```

macOS (if `-w` is unsupported):

```bash
base64 < netsora-upload.jks | tr -d '\n' > ANDROID_KEYSTORE_BASE64.txt
```

Windows PowerShell:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes("netsora-upload.jks")) | Set-Content -NoNewline ANDROID_KEYSTORE_BASE64.txt
```

## 3. Add four repository Actions secrets

Open **Settings → Secrets and variables → Actions → New repository secret**:

| Secret | Value |
| --- | --- |
| `ANDROID_KEYSTORE_BASE64` | Entire content of `ANDROID_KEYSTORE_BASE64.txt` |
| `ANDROID_KEYSTORE_PASSWORD` | Keystore password chosen above |
| `ANDROID_KEY_ALIAS` | `netsora-upload` |
| `ANDROID_KEY_PASSWORD` | Key password chosen above |

Do not paste these values into a chat, issue, commit, or workflow file. Do not
upload the keystore or Base64 file to this repository.

## 4. Build the signed Google Play AAB

After saving all four secrets:

1. Open **Actions → NETSORA Android and Windows Agent Builds**.
2. Choose **Run workflow** on branch `main`.
3. Wait for the `android-play-bundle` job to finish successfully.
4. Download the `NETSORA-AI-Google-Play-AAB` artifact from that run.

The workflow validates the keystore and alias before building. If validation
fails, verify the four secret values.

## Important

This is an **upload key**, not the Google Play app-signing key. Enable Google
Play App Signing in Play Console and retain a secure offline backup of the
upload keystore. A successful AAB build does not mean Play has approved the
app; complete the store listing, privacy/data-safety declarations, and
required testing before production release.
