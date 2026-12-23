# First sign-in: user experience

Status: proposal, waiting for the user. Written against commit `33a2d2a` on 2026-12-23. Covers [#75](https://github.com/Crooked-One/matts-acc-manager/issues/75).

**In short:** as long as the login is admin / admin, signing in opens a page that looks like the sign-in page and asks for a new password. Nothing else can be opened until it is changed. Then the app opens and never asks again. The login can no longer be set in the container settings.

**To decide, read sections 1 to 4.** The rest is reference for the technical design and the test plan. This document does not choose how it is built.

## 1. The problem

Someone installs the container, signs in with admin / admin and gets the whole app. Nothing mentions the password, so it often stays. Anyone who can reach the page can then change the settings and stop the game server. The other way to set a password, in the container settings, leaves it there as readable text.

It happens when there is no password file: on a new installation, after an update of an installation that only used the container settings, and after a password reset.

**The promise:** nobody uses the app while the login is admin / admin, and a password is only ever set in the app.

## 2. Today and in future

| Situation | Today | In future |
| --- | --- | --- |
| **New installation** | Sign in with admin / admin. The Dashboard opens | Sign in with admin / admin. The new page opens. Enter a password twice. The Dashboard opens |
| **Update, login was set in the container settings** | The name and password from the settings work | They are refused. Sign in with admin / admin, then as above. A browser that is still signed in goes straight to the new page. The username becomes admin |
| **Update, password was changed in the app before** | That name and password work | No change, and no question. Browsers stay signed in |
| **Forgotten password** | Delete `auth.json`, sign in with admin / admin or the container settings | Delete `auth.json`, sign in with admin / admin, choose a new password. No restart is needed |

## 3. The new page

```
+--------------------------------------------+
| [ACC]  Matt's ACC Manager                  |
|        Assetto Corsa Competizione          |
|                                            |
| Choose a new password                      |
| The login is still admin / admin, which    |
| everyone can look up. Choose your own      |
| password to open the app. Your username    |
| stays admin.                               |
|                                            |
| New Password                               |
| [________________________________________] |
| At least 4 characters                      |
| Confirm New Password                       |
| [________________________________________] |
|                                            |
| ( an error appears here, in a red box )    |
|                                            |
| [            Change Password             ] |
| [                Sign Out                ] |
+--------------------------------------------+
```

- **It does not ask for the current password.** The user typed it a moment ago, and everyone knows it, so asking would protect nothing.
- **Change Password** opens the app as after a normal sign-in. This browser stays signed in. All others are signed out.
- **Sign Out** goes to the sign-in page and changes nothing. The next sign-in asks again.

Every state can be seen in the mock-up, `.claude/run/ux-mockup.html` (local, not in git).

## 4. Open questions

The rest of this document assumes the recommended answers.

**Question 1. May "admin" ever be chosen as a password again?** The issue only says that the new password must differ from the current one. Example: you choose "monza24" on the new page. A week later someone sets the password back to "admin" in the Account tab. It differs from "monza24", so it would be accepted, and the default login works again.

- **A. Refuse "admin" everywhere (recommended).** The Account tab answers: "“admin” is the default password. Choose another one". Installations that already stored "admin" are left alone.
- B. Only compare with the current password. The example above is possible.
- C. As A, and also show the new page to installations that stored "admin" earlier. This closes the last gap, but goes against "an existing password file is never asked".

**Question 2. How long must a password be?** Today it is 4 characters, so "1234" would be accepted on the new page.

- **A. Keep 4 (recommended).** The issue does not ask for more, and many of these servers are only reachable at home.
- B. At least 8, on the new page and in the Account tab. Better for a server that can be reached from the internet, because sign-in attempts are not limited. Existing shorter passwords keep working.

**Question 3. Fix a fault in the Account tab along with this?** Enter a wrong Current Password there and select Change Password: the browser jumps to the sign-in page without a word, although you are still signed in. The message "Current password is incorrect" exists but is never seen.

- **A. Fix it here (recommended).** This change adds new refusals to the same form, and testing them meets the fault. The user then stays in the tab and sees the message.
- B. Make it a separate issue. The new refusals work, and only this one keeps jumping.

---

# Reference

## 5. Texts and states

### 5.1 New page

The page title is "Choose a new password — Matt's ACC Manager". One error at a time is shown, the first that applies. What was typed stays in the fields.

| Case | Error | Focus goes to |
| --- | --- | --- |
| A field is empty | The browser's own message, as on the sign-in page | That field |
| The two differ | New password and confirmation do not match | Confirm New Password |
| Too short | New password must be at least 4 characters | New Password |
| It is "admin" | New password must be different from the current one | New Password |
| It could not be written | The password could not be saved, so nothing has changed. Check that the data folder is writable and has free space, then try again. | Change Password |
| No answer | The server did not answer. Check that the container is running, then try again. | Change Password |
| The file became damaged in the meantime | The password file auth.json cannot be read. Delete it from the data folder to reset the login, then change the password again. *(today's text)* | Change Password |

While saving, the main button says "Saving…" and both buttons are disabled. There is no success message: the app opening is the confirmation.

### 5.2 Sign-in page

- The hint becomes: "First time here, or was the login reset? Use **admin** / **admin**, then choose a new password." It is always shown, as today, so it does not tell strangers whether the default login works.
- New message in the red box, only after a change that did not count: "Your new password was not saved, because you were signed out or the password was already changed in another window. Sign in with the current password."

### 5.3 Account tab

Layout and labels stay. A wrong Current Password is reported first (question 3). Then come the errors of 5.1, in that order and shown as today, next to the button and as a red toast. Two texts are new here:

- "New password must be different from the current one"
- "“admin” is the default password. Choose another one", if "admin" is not the current one (question 1)

A failed write shows the text from 5.1 instead of today's "HTTP 500".

### 5.4 Password fields

Password fields are white in the otherwise dark app, on the sign-in page and in the Account tab, because their style was never set. The new page would show two of them. All get the look of the other fields.

### 5.5 Focus, keyboard, password managers, screen reader, phone

- The page opens with the focus in New Password. Tab order: New Password, Confirm New Password, Change Password, Sign Out. Enter in a field is Change Password.
- A password manager must be able to offer a new password for both fields and to save it for the username admin.
- A screen reader hears the page title and the field labels, "At least 4 characters" with the first field, and each error when it appears.
- At 760px and below the buttons are at least 44px high and the fields use 16px text, so that a phone does not zoom in. Nothing scrolls sideways at 320px.

### 5.6 Container log

The message for a damaged file becomes: "The password file *path* cannot be read or is incomplete, so every sign-in is refused. Delete the file to reset the login to admin / admin, then sign in and choose a new password straight away."

If the password cannot be written, the log says why, for example "No space left on device". The manager log keeps its line "changed account password".

### 5.7 README

| Place | New text |
| --- | --- |
| Container settings for a manual install | The line with the two variables goes |
| First steps, 1 and 2 | "1. Open `http://<unraid-ip>:8383` and sign in with `admin` / `admin`. 2. Choose a new password when asked. Do this straight after installing: until then, anyone who can reach the page can do it instead of you." |
| Authentication, list | "**First sign-in:** `admin` / `admin`. The app then asks for a new password and opens only after that." "**Change the password later** in the **Account** tab. It is stored hashed (PBKDF2-SHA256) in `<data>/auth.json`, so it survives container updates." "Sessions live in an HttpOnly cookie and last 30 days. They survive a restart or an update of the container." |
| Authentication, reset | "To reset a forgotten password, delete `<data>/auth.json`. Then sign in with `admin` / `admin` and choose a new password straight away: until you do, anyone who can reach the page can do it instead of you." |
| Authentication, new paragraph | "**Updating from a version with `ACC_AUTH_USER` and `ACC_AUTH_PASS`:** they no longer have any effect, so remove them from the container settings. If you never changed the password in the app, the login is `admin` / `admin` after the update. To keep your login instead, change the password in the **Account** tab before you update." |
| Run locally | After "sign in with `admin` / `admin`" add "and choose a new password" |
| Table of variables | Both rows go |
| Troubleshooting, forgotten password | "delete `<appdata>/auth.json`, sign in with `admin` / `admin` and choose a new password straight away." |
| Troubleshooting, right password refused | Add: "If the password was set with `ACC_AUTH_PASS`, see **Authentication**: that variable is no longer used." |

**Correction:** the README says that restarting the container means signing in again. That is wrong. Sessions survive a restart, as the Account tab says. Confirmed on the test copy.

### 5.8 Unraid template

- The fields "Login username" and "Login password" go. A container that is already installed may keep them in its own settings, where they do nothing.
- In the description, "built-in sign-in (default admin/admin, changeable in the Account tab)" becomes "built-in sign-in (first sign-in with admin/admin, then you choose your own password)".
- Older entries in the list of changes stay. A new entry belongs to the next release.

## 6. Every place where it can come up

"Required" means that the login is still admin / admin.

| Place | Behaviour |
| --- | --- |
| Any address of the app while required, also `/#account` or an unknown one | The new page. After the change the app opens on its usual tab, not on that address |
| API requests while required | Refused, and nothing is read, changed or restarted. Only changing the password and signing out work |
| Sign-in page while signed in and required | The new page |
| Address of the new page when not required | Signed in: the app. Signed out: the sign-in page |
| A tab that was open when it became required, for example after an update | The next request leads to the new page. On the Dashboard with automatic refresh that is within seconds, elsewhere at the next save or button. This includes a tab that still runs the app from before the update. It may ask to sign in again first |
| A browser signed in under a name from the container settings | The same. The login becomes admin with the new password, not the old name |
| Unsaved edits in such a tab | Lost, as with an expired login today. That is [#9](https://github.com/Crooked-One/matts-acc-manager/issues/9), and it can only happen once per reset |
| A second browser, after the change in the first | Signed out: its next request leads to the sign-in page |
| Two windows on the new page, both submit | The first one counts. The second changes nothing and goes to the sign-in page with the message from 5.2. This holds in the same browser too |
| Double click or Enter twice | One change, and the app opens. The same after "The server did not answer" if the first try had arrived: sending the same password again opens the app |
| Session ended while on the new page | Submitting leads to the sign-in page with the message from 5.2. Nothing is changed |
| Back button after the change | Never a form that still works. The app opens |
| Reload of the new page | An empty form |
| Restart of the container before the change | Still required |
| The password file cannot be written | 5.1. The change stays required, the other browsers stay signed in, admin / admin still works. The app cannot be used until the folder is writable. It could not save settings then either |
| A damaged password file | Every sign-in is refused, with the usual message. The new page does not open for it. Browsers that are signed in keep working, as today |
| Account tab, password changed there | Other browsers stay signed in, as today. The issue ends them only for the forced change |

## 7. What must not change

| # | Behaviour | Source |
| --- | --- | --- |
| R1 | Without a session only the sign-in page and its files are served. Pages lead to the sign-in page, API requests get 401 | `AuthMiddleware`, `test_auth.py` |
| R2 | A wrong name or password says "Incorrect username or password.", without the reason | `login.html`, `login_submit()` |
| R3 | Sign-in accepts only a small, plain form | `_login_fields()`, v0.3.2 |
| R4 | Spaces around the name are ignored, but not around the password | `test_auth.py` |
| R5 | A password may hold any characters, accents too | #64, `test_auth.py` |
| R6 | A stored name other than admin keeps working, with its password | `verify()` |
| R7 | A session lasts 30 days and survives a restart | `auth.py`, `test_auth.py` |
| R8 | Signing out ends only this session, for good | `test_auth.py` |
| R9 | A damaged password file refuses every sign-in and is never replaced or taken as missing | #65 |
| R10 | Its log message shows none of the contents and appears at most every 10 minutes | `verify()`, `test_auth.py` |
| R11 | An interrupted or failed change leaves the old password working | #65, `set_password()` |
| R12 | A refused change changes nothing, and no answer repeats a password | `change_password()`, `request_not_valid()` |
| R13 | Passwords are stored only as a hash and appear in no log | `test_auth.py` |
| R14 | Signing in works even if sessions cannot be stored | `_save_sessions()`, `test_auth.py` |
| R15 | Changing the password in the Account tab keeps this browser signed in, clears the fields and says "Password changed" | `loadAccount()` |
| R16 | An expired login in the app leads to the sign-in page | R16 of [stale-save-ux.md](stale-save-ux.md), `api()` |

## 8. Approaches

| | What the user gets | What it costs |
| --- | --- | --- |
| **A. A page of its own, like the sign-in page (recommended)** | One clear step between signing in and the app. Works well on a phone | One more page to maintain |
| B. The app opens with a dialog on top that cannot be closed | The app is visible behind it | Behind it everything is empty or shows errors, because the server refuses all data. It looks broken |
| C. The app opens on the Account tab, all other tabs locked | The user learns where the password is changed | The menu and Restart Server are there but do not work. It asks for the current password again |

## 9. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| Start with admin / admin, forced change, enforced by the server, sign-out possible | Yes | User, in the issue |
| New password differs from the current one | Yes | User, in the issue |
| The forced change ends all other sessions | Yes | User, in the issue |
| The two variables are removed and ignored, and their login is not moved over | Yes | User, in the issue |
| Deleting `auth.json` resets the login | Stays | User, in the issue |
| A page of its own (section 8) | Yes | UX, proposed |
| Current password on the new page | Not asked | UX, proposed |
| "Must be different" also in the Account tab | Yes. One rule in both places | UX, proposed |
| Browsers still signed in when a change becomes required | Go to the new page and are not signed out first. The page explains what happened, while the sign-in page would only refuse the old password | UX, proposed |
| Unsaved edits in an open tab | Lost, left to #9 | UX, proposed |
| Variables that are still set | Nothing in the app or the log mentions them. The README does | UX, proposed |
| Password fields get the dark look everywhere | Yes. Otherwise the new page either looks odd or differs from the sign-in page | UX, proposed |
| "admin" as a password, minimum length, fault in the Account tab | Questions 1 to 3 | **Open** |

## 10. Requirements for the technical design

| # | Requirement |
| --- | --- |
| UX-1 | The app must be able to tell on every request that the login is still admin / admin. A missing password file means yes. An existing one, damaged or not, means no |
| UX-2 | While required, a signed-in user can only see the new page, change the password and sign out. Everything else is refused by the server and has no effect |
| UX-3 | After the change the app opens, and the question does not return after a restart or an update. After deleting `auth.json` it returns without a restart |
| UX-4 | The change always results in the login admin with the new password, whatever name the session had |
| UX-5 | A successful forced change ends every other session, also after a restart, and keeps this one. A failed one ends none |
| UX-6 | Of several submissions only the first can change the password. A later one with another password is never reported as saved. Repeating the same one from the same browser opens the app |
| UX-7 | The new page and the Account tab apply the same rules for a new password. The server checks them |
| UX-8 | A failed write gives the message in 5.1, leaves everything as it was and puts the reason in the container log |
| UX-9 | A tab that was open before the update or the reset reaches the new page or the sign-in page at its next request. It does not stay in the app with errors |
| UX-10 | Back and reload never bring back a working form after the change |
| UX-11 | `ACC_AUTH_USER` and `ACC_AUTH_PASS` have no effect, and no text in the app, the README or the template offers them |
| UX-12 | A wrong Current Password in the Account tab shows "Current password is incorrect" there, and the user stays in the tab (question 3) |
| UX-13 | Texts, focus, keyboard, password managers, screen reader and phone behaviour are as in section 5 |
| UX-14 | Everything in section 7 still holds |

**For the design to cover as well:** the test copy, `test_auth.py` and `test_auth_flow.py` rely on admin / admin or the variables. The notes in `CLAUDE.md` and the test plans that name this login must stay true.

**Out of scope:** moving an old login over, changing the username in the app, limiting sign-in attempts, ending other sessions after a change in the Account tab, showing or rating the typed password, and #9.
