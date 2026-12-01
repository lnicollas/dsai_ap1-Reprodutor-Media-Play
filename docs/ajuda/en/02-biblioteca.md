# Library

## Views
At the top of the Library, choose **List**, **Artists**, **Albums** or **Genres**. The last
three show a cover grid; click a group to see its tracks, play everything or add everything to
the queue. An artist page lists their albums; a genre page lists its artists.

## Filters and sorting
The List has filters for source, platform, format, artist, album, favorites, incomplete
metadata and **minimum rating**, and sorts by title, artist, album, duration, format or rating.

## Advanced search
The search box understands fields:

| Example | Meaning |
|---|---|
| `artist:"pink floyd"` | artist contains the phrase |
| `title:=intro` | title is exactly |
| `year:1990..1999` | year in the range |
| `dur:<3:30` | shorter than 3 min 30 s |
| `plays:>=5` | played 5 times or more |
| `rating:>=4` | 4 stars or more |
| `fav:yes` / `lyrics:yes` | favorite / has lyrics |
| `source:link` / `source:radio` / `source:navidrome` | only links, radios or Navidrome tracks |
| `-genre:rock` | excludes rock |
| `a OR b` | either one |

Syntax errors show where the problem is.

## Ratings and favorites
Each track has 1 to 5 stars and a **Favorite** button. Ratings are used to filter, sort, search
and build smart playlists.

## Edit tags
**✏️ Edit** writes title, artist, album, album artist, year, genre, track number and cover into
the file itself. The app reads the file back to check and restores the original if anything
fails. **🏷️ Batch edit tags** changes several tracks at once (empty fields stay as they are) and
can also apply one rating to all of them.

## Links and radios
In **📁 Import Audio** you can save links to services (Spotify, YouTube, Deezer…) and online
radios. Links open in the service; radios play in a separate player.

## Enrich with MusicBrainz
In **Enrich metadata (MusicBrainz)**, select a track and authorize the lookup. Only the
title, artist and identifiers are sent; never audio, local paths, passwords or tokens.
The search is optional and uses at most three attempts, a one-request-per-second limit
and a 24-hour cache per account.

Pick the recording and the release: album, year and cover follow the chosen release.
The cover is fetched only when you check **Include release cover**. Every field shows
its current and proposed value; check only the ones you want to apply. The app verifies
local file writes and records a revision. For external links, only library metadata changes.

**Metadata revisions** lets you undo an applied revision. If the file or metadata changed
afterwards, undo is refused so a newer edit is not overwritten. Revisions and cache are
private to the account, bounded and removable; deleting a revision ends undo without
changing the current library. Network failures are shown without modifying the library.

## Navidrome catalog
After saving a connection in **⚙️ Settings → Security**, the **🔌 Navidrome catalog**
panel appears in the Library. Choose **Artists**, **Albums** or **Tracks**; for tracks,
enter a search term. **Previous** and **Next** page through the catalog without loading
the whole library at once.

Select only the items you want and click **Import selected**. Importing creates local
references with a stable ID and **Navidrome** origin; importing again reuses the existing
references. Nothing is downloaded from or written to the remote server. In **Tracks**,
the preview lists additions, changes, removals and conflicts. Each category must be
checked explicitly; conflicts with local edits are never overwritten without their own
confirmation.

Removing the connection does not delete tracks, playlists or local files: it only clears
the link to the remote instance. The **Source → Navidrome** filter and smart playlist
rules by source/platform recognize these tracks.

## Remote playback
When the optional API is running, playback goes through an authenticated gateway: the
browser receives only a five-minute opaque token, never the URL, username, password or
Subsonic token. The gateway requires the same account and connection, forwards `Range`
requests accepted by the server and filters audio headers. Each response is capped at
30 MB and network failures appear as fixed messages without private details.

Set `MEDIA_PLAY_API_BASE_URL` on the Streamlit server (`http://127.0.0.1:8000` for a local
installation or a public HTTPS origin) and, if needed, `MEDIA_PLAY_CORS_ORIGINS` on the API.
If the API does not respond, the player warns and loads the audio straight from Navidrome,
also capped at 30 MB. The **▶ Play** button and the queue accept Navidrome tracks; external
links and radio stations still open in their services.
