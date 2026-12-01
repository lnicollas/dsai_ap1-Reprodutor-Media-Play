# Playlists

## Manual
Create them in **🎵 Playlists**, add tracks from the Library and reorder or remove whenever you
like.

## Smart
Rules pick the tracks automatically:
- text (title, artist, album, genre), format, duration, favorite, incomplete metadata, source
  and platform;
- **rating**, **plays**, **last played** and **never played**.

Combine rules with **All (AND)** or **Any (OR)** and use **subgroups** to mix both, for
example: favorites **OR** (rock **AND** longer than 5 minutes).

## Import and export
Every playlist downloads as M3U, PLS or JSON. To import, upload one of those files; the **path
mapping** (`C:\Music => /home/me/Music`) helps when the playlist came from another computer.
Paths are only compared with the library, never opened.

## Transfer between sources
In **🎵 Playlists → Transferir playlist**, choose a manual/smart playlist or upload an
M3U/PLS/JSON file, then select a destination. Preview uses only tracks and links
**already in your library**; it cannot access or modify Spotify, YouTube or other providers.
Review each position by selecting a candidate or explicitly skipping it. Unmatched tracks
remain in the report. Once all positions are reviewed, applying creates a **new** playlist
in this account without replacing the original. CSV/JSON reports preserve repeated
positions; the resulting playlist includes each track ID once. Export the report or
the selected tracks as M3U, PLS or JSON. Plans stored on Community Cloud may disappear
after a restart; export your report and remove old plans if you reach the limit of 50.

## Navidrome
The **🔌 Navidrome playlists** panel appears in **🎵 Playlists** when a connection is
saved. It lists remote playlists page by page. **Import playlist** creates a local
playlist containing only tracks already imported from that instance, preserving remote
order. Positions whose track has not been imported stay recorded as pending; the app
never invents a substitute. Importing the same playlist again reuses the one created
before.

## Queue
- **Play next** and **Add to the end** do not interrupt the current song.
- Only upcoming tracks can be moved or removed.
- **🔀 Smart shuffle** avoids the same artist twice in a row and favors less played tracks.
- **BPM up/down** sorts by the tempo measured in the browser.
- **💾 Save queue as playlist** keeps the current order.
- The last queue comes back paused at the next sign-in (you can turn this off in Settings).
