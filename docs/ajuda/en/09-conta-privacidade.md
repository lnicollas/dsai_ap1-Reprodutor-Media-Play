# Account and privacy

## Preferences
In **⚙️ Settings → Preferences**: language, start page, tracks per page, theme (Classic, Dark,
Light, High contrast or Sepia), text size, reduce motion, restore the last queue and confirm
before clearing the queue.

## Security
- **Change password** asks for the current password.
- **Activity log** lists sign-ins, imports, deletions and backups of the account.
- **🔌 Navidrome** adds, tests and removes a connection to your own server. Use public
  HTTPS only, with no credentials in the URL. The password is encrypted on the server
  only when `MEDIA_PLAY_CREDENTIAL_KEY` is configured; select **Save in this account**
  and confirm **Yes, require credential key** to persist it. None of it appears in the
  browser, in backups or in logs.
- **🗑 Delete account** removes the account and all its data; it cannot be undone.

## Backup
**Data and backup** shows the space used and creates a zip with library, playlists, history,
lyrics, covers and settings (audio files are optional). When restoring, choose **Merge** or
**Replace**. The file is checked before anything changes.

## What the server keeps
Only your account data, in a separate folder per user. Passwords are stored with PBKDF2. The app
does not send data to external services; radios and links are opened by your browser.
