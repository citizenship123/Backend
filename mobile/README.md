# Ilm AI mobile

Expo/React Native app for Android and iPhone. It uses the existing FastAPI backend and an API URL embedded at build time. The app needs a network connection.

## Run on a phone

```bash
cd mobile
npm ci
cp .env.example .env.local
npx expo start
```

Scan the Expo QR code with Expo Go. The default API URL points at the hosted Ilm AI backend; deploy this repository's `/auth/mobile/*` routes before signing in. For local API work, set `EXPO_PUBLIC_API_URL` to an HTTPS URL your phone can reach. `localhost` on a physical phone points at the phone, not the development computer.

## Build installable packages

```bash
npx eas-cli@latest login
npx eas-cli@latest build --platform android --profile preview
npx eas-cli@latest build --platform ios --profile preview
```

`preview` creates an Android APK and an internally distributed iPhone build. iPhone signing and device registration need an Apple Developer account. Use `--profile simulator` for an iOS Simulator build. Use `--profile production` for store builds after configuring signing, store accounts, privacy details, and release testing. Building and publishing are separate steps.

## Implemented flows

- Email sign-in and registration with refresh tokens in iOS Keychain / Android Keystore.
- Discover, search, join, create, and browse workspaces; owner/admin topics and member replies, including `#ilmai` requests.
- Personal AI chat and conversation history, document upload/list, quizzes, seven-day plans, and knowledge gaps.
- Uzbek, English, and Russian navigation labels.

The mobile app currently uses email/password access. Google sign-in, password-reset deep links, voice chat, document preview, and app-store publication need separate native setup. A successful Metro bundle is not a physical-device or store-release check.
