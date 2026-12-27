# Vrlin Desktop

A native Windows client written in C, using classic Win32 controls and WinHTTP. No browser engine, WebView2, PHP runtime, Node.js or framework is required. The server remains the existing Vrlin PHP API.

## Build and run (Windows 10/11)

Extract the ZIP. Install either:

- MinGW-w64 (GCC + windres; e.g. MSYS2 UCRT64), with its bin directory on PATH; or
- Visual Studio 2022 Build Tools with the Desktop development with C++ workload. Open the **x64 Native Tools Command Prompt** and run build.bat from the extracted folder.

Then run:

    build.bat

It creates Vrlin.exe beside the source. Run Vrlin.exe. Run test.bat if you also want to test the bundled JSON parser.

From a MinGW-w64 terminal you can alternatively compile directly:

    windres vrlin.rc -O coff -o vrlin-res.o
    gcc -std=c11 -O2 -municode -mwindows vrlin.c vrlin-res.o -o Vrlin.exe -lwinhttp -lcomctl32 -lcomdlg32 -lshell32 -lgdi32 -luser32

## API integration

The request path is https://vrlin.co/?api=ACTION. The code uses the same host you specified, upgrading HTTP to HTTPS to protect credentials, cookies and posts. Change HOST/ORIGIN only if the service's domain changes. HTTPS is required; certificate checks and normal operating-system proxy handling remain enabled. The app deliberately refuses redirects so that login credentials cannot be reposted to another endpoint.

The attached api.php was inspected locally and the native client uses the public endpoints defined there:
- GET: me, get_posts (viewer, user, page), get_post (viewer, post_id), get_user (user_id), get_scheduled_posts, is_following (check_id), get_vector_count (user_id), get_followers, get_following.
- Form POST: login (username, password, avatar), logout, set_theme (theme), add_post (content, scheduled_at), add_canvas_post (content, canvas_code), edit_post (post_id, content), delete_post (post_id), toggle_like (post_id), add_comment (post_id, text), delete_comment (comment_id), follow (follow_id), unfollow (unfollow_id), remove_follower (unfollow_id), update_avatar_url (avatar), add_impression (post_id).
- Multipart POST: add_post (image, content, optional scheduled_at), update_avatar (avatar).

The API authenticates modifications from its PHP session cookie. WinHTTP's built-in cookie management is used across requests within a process; viewer is sent for reads but is not treated as authentication. The app does not save passwords or cookies to disk. Login may be needed after restarting. The existing server's login endpoint creates an account if the username does not exist.

## Interface

- Newsfeed and profile feed, page buttons, page-number jump, refresh, Ctrl+Left/Right.
- Select a post to read it; double-click to open the single-post feed and register an impression. Double-click a comment to read the full text.
- Login/logout, own profile, profiles by ID, followers/following, remove connections, follow/unfollow, profile vector count.
- New posts, attachment upload, scheduled publishing (Sofia time), scheduled-post list, edit/delete, likes, comments, comment deletion.
- Canvas posting from the Posts menu, avatar uploads, avatar URLs, random DiceBear avatar, light/dark theme.
- Browser access to media, embedded videos, Canvas and other Vrlin services; copy profile/post links from Posts menu.
- Background HTTP worker; the UI remains responsive while requests are in progress. One request at a time avoids accidental duplicate writes. HTTP status and API errors shown in the status area/dialogs, with response sizes limited and upload sizes capped at 64 MiB (server may enforce a smaller limit).

## Scope and testing

This is a native port of the main social-network workflow, not an exact reproduction of the HTML layout. In-line images/avatars/video/Canvas editing/rendering, browser swipe/gesture navigation, analytics, persistent browser-based caching and plugins are not recreated. Media and the other Vrlin sections open in the system browser; the browser has its own separate login session. The native app currently keeps the displayed page in memory and requests new pages from the API.

The JSON parser has been tested with Linux GCC plus AddressSanitizer and UndefinedBehaviorSanitizer, including UTF-8/escaped Unicode, nested lists, malformed JSON, booleans and numeric strings. API action strings and request methods were compared against the supplied PHP file. A Windows compiler/runtime was not available during creation, so the Windows build and UI integration have not been executed. No live account or server mutations were attempted. Build on Windows and test with your own account before production distribution.

## Files

- vrlin.c: all Win32 UI, asynchronous API, upload, cookie handling and app logic.
- json.h: small standalone JSON reader.
- vrlin.rc / vrlin.manifest: modern common-control manifest.
- build.bat: Windows build script for MinGW-w64 or Visual Studio.
- test_json.c / test.bat: parser tests.
