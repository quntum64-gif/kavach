# DocuShield AI — Firebase Authentication & Deployment Setup Guide

DocuShield AI authenticates users server-side in Python via the **Firebase Auth REST API** (`identitytoolkit.googleapis.com`), keeping all API keys and service account credentials off the browser.

---

## 1. Enable Email/Password in Firebase Console

1. Open [Firebase Console](https://console.firebase.google.com/) and select your project (e.g., `kavach-49285`).
2. Navigate to **Build -> Authentication**.
3. Click **Get started** (if first-time setup).
4. Open the **Sign-in method** tab, click **Email/Password**, toggle **Enable** on, and click **Save**.
5. *(Optional)* To also enable Google Sign-In later, enable **Google** under Sign-in method and note your Web OAuth Client ID.

---

## 2. Copy Your Firebase Web API Key

1. In Firebase Console, click the **gear icon** next to *Project Overview* -> **Project settings**.
2. Under the **General** tab, scroll to **Your project** -> **Web API Key** (looks like `AIzaSy...`).
3. Copy this key. Never commit it directly to Git.

---

## 3. Local Development Setup (`.streamlit/secrets.toml`)

Create `.streamlit/secrets.toml` (already ignored by `.gitignore`) with your real values:

```toml
# Firebase Authentication (server-side Python only)
FIREBASE_WEB_API_KEY = "AIzaSyYOUR_FIREBASE_WEB_API_KEY_HERE"

# Firestore & Storage service account JSON path (or inline JSON)
FIREBASE_CREDENTIALS_PATH = "firebase-key.json"
FIREBASE_STORAGE_BUCKET = "your-project-id.appspot.com"

# Optional controls
ALLOW_DEMO_USER = "true"
SESSION_TIMEOUT_MINUTES = "30"
```

Alternatively, copy `.env.example` to `.env` and fill in the same variables.

---

## 4. Render Production Deployment Steps

1. Open your Render Web Service Dashboard (`Environment` tab).
2. Add the following **Environment Variables**:
   - `FIREBASE_WEB_API_KEY` = `AIzaSy...` (your copied Web API Key)
   - `ALLOW_DEMO_USER` = `false` (set to `true` only if judges/reviewers need a read-only demo login button)
   - `SESSION_TIMEOUT_MINUTES` = `30`
   - `FIREBASE_STORAGE_BUCKET` = `your-project-id.appspot.com`
3. Under **Secret Files**, upload your Firebase Admin SDK key as `/etc/secrets/firebase-key.json` (automatically discovered by `FirebaseService`), or pass its full JSON as `FIREBASE_SERVICE_ACCOUNT_JSON`.
4. Click **Save Changes** -> **Manual Deploy** (or push to `main`).
