# First sign-in: technical design

Status: approved by the user on 2026-12-23. Written against commit `c95ec6a` on 2026-12-23. Covers [#75](https://github.com/Crooked-One/matts-acc-manager/issues/75).

It delivers [first-sign-in-ux.md](first-sign-in-ux.md), which is approved and which this document calls "the UX". Texts, states and the requirements UX-1 to UX-14 and R1 to R16 are defined there and are not repeated here. Test plan: [first-sign-in-test-plan.md](first-sign-in-test-plan.md).

Reviewed: 2026-12-26, trimmed. Sections keep their numbers. The code, the tests and the other sections are in git: `git show f0772af:docs/first-sign-in-design.md`.

## 1. Summary

While `<data>/auth.json` is missing, the login is admin / admin and a session can do three things: open the new page, change the password, sign out. The middleware that already checks for a session checks this too, on every request. The change writes `auth.json`, renames the session to admin and ends all others, in one step under a lock.

What never happens:

- A request other than those three reaches its route while the login is admin / admin.
- A session that the change ended comes back, not even after a restart or a failed write.
- A session that is being ended gets a request through while the change is saved.
- Someone gets a session with admin / admin while that password is being replaced.
- A password reaches a log, an answer or an address.

**Out of scope:** as in the UX, and the version number.

## 2. Decisions

What the user decides is in the UX, section 9. These are all by the design.

| Topic | Decision | Alternative, and why not |
| --- | --- | --- |
| How the app knows | It looks on each request whether `auth.json` is there. About 1 µs | Remember it in memory. Deleting the file would then need a restart, which the UX rules out. Reading the file each time gives the same answer for about 12 µs |
| Missing or damaged | Missing is what `_persisted()` already calls missing: "no such file" and "not a folder". Every other error, such as no permission, means that there is a file | A second definition. If the two differ, a damaged file could open the new page and be overwritten |
| Answer to refused API requests | 401, as without a session | 403. It fits the meaning better, but a tab with the old `app.js` would stay in the app and show errors. On a 401 every version of the page, including `exportPreset()`, opens `/login`, and `/login` leads on to the new page. No page code is needed for UX-9 |
| The change has a route of its own | `POST /api/auth/first-password` | The Account tab's route without a current password. A bug in its condition would let any session set a password without knowing the old one. The Account tab's route is refused while required, like all others |
| Order of the two writes | Both new contents are written to the disk first. Then `sessions.json` is replaced, then `auth.json` | Password first. If the app stops or fails in between, the ended sessions come back at the next restart. With this order, the worst case is that others have to sign in again with admin / admin |
| Tie sessions to the password | No | Store a mark in `auth.json` and in each session, so that one write does both. It closes the remaining gap, but changes both file formats for a case that ends well anyway |
| Session after the change | Keeps its token | A new token. If the answer is lost, the browser has only the old one, and sending the same password again could not open the app (UX-6) |
| The same password sent again | Accepted only with a valid session, and only if it is the stored password. Nothing is written | Remember the last request. It would be lost at a restart |
| Simultaneous requests | One lock in `AuthManager`, also held while signing in. Uvicorn runs one process | A lock for the change only. A sign-in with admin / admin that was checked just before the change would get its session just after it |
| Requests during the change | They do not wait. The middleware asks one question, `access()`: first whether a change is required, then whether this session is the one that stays (`_staying`), then whether it exists. The other sessions leave memory only after both files are written | Remove the other sessions from memory before writing, and put them back after a failure. It needs the same order of questions, now in the middleware. While a change fails, others would briefly count as signed out: they would get the sign-in page, and a Sign Out at that moment would be lost. Asking under the lock would hold up all requests while the disk writes |
| How the page sends | `fetch()` with JSON | A plain form. What was typed would be gone after an error, "Saving…" would need a script anyway, and other pages could send it (4.4) |
| Where signing in leads | Straight to `/new-password` while required | To `/`, which leads there too. A browser may still hold a copy of `/` from before the update and show it without asking. Signing in would then lead back to signing in |
| Wrong Current Password | 403 instead of 401 | Leave 401 and make an exception in `api()`. Tabs with the old `app.js` would still jump |
| Password file cannot be read or written | 500 with the generic text, for both routes | Today's 409 with a longer text. The UX replaces it |

## 3. Data

`auth.json` and `sessions.json` keep their format, so going back to an older version works. `sessions.json` is now replaced as a whole, as `auth.json` already was, because a disk that is full in the middle of writing must not end sessions.

| Request | Body |
| --- | --- |
| `POST /api/auth/first-password` | `new_password`, `confirm_password` |

| Situation | Status | Answer | The page |
| --- | --- | --- | --- |
| Changed, or the same password again from a valid session | 200 | `{"ok": true}` | Opens `/` |
| A rule is broken | 422 | `detail` is the text of UX 5.1 | Shows it |
| Someone was faster, with another password | 409 | `detail` | Opens `/login?unchanged=1` |
| No session, or it has ended | 401 | `Not authenticated` | Opens `/login?unchanged=1` |
| A file cannot be written, or `auth.json` became damaged | 500 | `detail` is the generic text | Shows the generic text |
| Anything else, or no answer | | | Shows the generic text |

The rules are checked before the rest, so a second window with two different entries first hears that they differ.

`POST /api/auth/password` (Account tab): 403 for a wrong current password, then 422 for the rules, 500 as above. The rest is as before.

| Page | Signed out | Signed in, required | Signed in, not required |
| --- | --- | --- | --- |
| `/login` | Sign-in page | To `/new-password` | Sign-in page, as today |
| `/new-password` | To `/login` | New page | To `/` |
| Any other page, also `/docs` and unknown ones | To `/login` | To `/new-password` | As today |
| `/api/…` | 401 | 401, except the change | As today |
| `/static/…` | Served | Served | Served |

## 4. Backend

### 4.1 `app/auth.py`

`must_change_password()` is asked on each request. `set_first_password()` is the change. `access()` is what the middleware asks on each request, also during the change. `sign_in()` checks the password and starts the session as one step. `_write()` replaces the code that `set_password()` had for itself.

If the second replace in `set_first_password()` fails, `_save_sessions()` puts the other sessions back into the file. In memory they were never gone, under their own names, the submitting one included. Should that fail as well, they are gone after the next restart, and people sign in again with admin / admin.

What a request gets while the change runs. The submitting session is A, any other is B:

| Moment | `access()` | A | B |
| --- | --- | --- | --- |
| Until `auth.json` is replaced | Change required | Only the three paths | Only the three paths |
| `auth.json` replaced, sessions still in memory | Not required, `_staying` is A | The app | Refused, as signed out |
| Sessions replaced, `_staying` cleared | Not required | The app | Refused, as signed out |
| After a failure at any step | Change required | As before the change | As before the change |

A sign-in, a sign-out or a second change waits for the lock. After a failure it then goes on as if there had been no first change.

### 4.3 The container log

| Failure | Log line | How often |
| --- | --- | --- |
| A file cannot be written | "The password was not changed, because a file in *folder* could not be written: *system error*" | Every time. Only signed-in users can cause it |
| `auth.json` is damaged | The text of UX 5.6 | At the start, then at most every 10 minutes, for sign-ins and changes together, as today (R10) |
| Any other error in the server | Uvicorn's own report, as today. The page shows the generic text | Every time |

A system error names a cause and sometimes a file. The password is never part of it: it is hashed before a file is opened, and only the hash is written.

### 4.4 Requests from other sites

- `SameSite=Lax` keeps the cookie out of every `POST` from another site.
- It does not help against another page on the same host with another port, such as a second container: to a browser that is the same site. Such a page cannot send `application/json` without asking first, and the app does not allow it. A body with any other type, or with none, gets 422. `test_only_json_is_accepted` covers this.
- Signing in from another site is possible, as today, but not the change that would have to follow.

**Traps**

- `main.auth` and everything that uses it must keep `auth.json` missing and damaged apart. Never use `exists()` for this: it answers "no" to errors that mean "damaged".
- `log.exception()` or `%r` of a request body would put a password into the log. Log the `OSError` only.
- In `access()`, ask whether a change is required before anything about the session. In `set_first_password()`, set `_staying` before the write and clear it after the sessions are replaced. Any other order lets an ended session in for a moment. A route that only `session_user()` protects would have the same gap, so leave that to the middleware.
- 401 means "not signed in" to `app.js`. No route may use it for anything else.
- The page is also served as `/static/new-password.html`, like the other two pages. The form does nothing there that it would not do at its own address, since the server decides.

## 5. Frontend

### 5.1 New page

- **Focus after an error:** the server's text is shown as it is. The page only decides that "the two differ" leads to the second field, by comparing what it sent.
- **Password managers:** the hidden text field with "admin" tells them the username. It must stay `type="text"`, because they ignore `type="hidden"`.
- **Back:** three things work together. `location.replace()` takes the page out of the history. `no-store` makes the browser ask the server, which leads to the app. `pageshow` covers browsers that bring back a page from memory without asking. If a form is still open elsewhere, the server refuses it.

### 5.2 Sign-in page, styles and Account tab

An answer with a status but no text of its own, such as a proxy's 403, reaches this code as "HTTP 403". It gets the generic text too, whatever the status.

`.login-card button` also makes the sign-in button 44px high on a phone. It is slightly lower today.

### 5.3 Tabs that were open before

| Tab | What happens at its next request |
| --- | --- |
| Any `api()` call, also in the old `app.js` | 401, `/login`, `/new-password` |
| Export, which calls `fetch()` itself | The same: it has its own check for 401 |
| An answer that `app.js` catches, such as `loadAccount()` | `api()` has already left the page |
| The browser has a copy of the old `/login` | It shows the sign-in page. Signing in leads to the new page. The UX allows this |
| Old Account tab, not required, wrong current password | The message appears, because the server no longer answers 401 |

From now on `/` and `/login` are sent with `no-cache`, so later versions do not have this problem. `NoCacheStatic` does that for the files already.

## 9. Existing issues nearby

- **A very long password locks the user out.** The sign-in form accepts 8,192 bytes, while a password change has no upper limit. It takes thousands of characters. Deleting `auth.json` helps.
- **Signing in and a wrong password hold up all other requests** for the time of one hash, about 30 to 100 ms, because `login_submit()` is `async` and does the work itself. The lock adds the time of a password change to that, once per installation.
- **Some damaged `sessions.json` files stop the app from starting:** text that is not UTF-8, or an `expires` that is not a number. `_load_sessions()` expects neither. Other damage only means signing in again.
- **`/logout` is a link**, so another site can sign the user out.
