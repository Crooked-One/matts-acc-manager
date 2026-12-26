# First sign-in: user experience

Status: approved by the user on 2026-12-23, with the changes listed in section 4. Written against commit `33a2d2a` on 2026-12-23. Covers [#75](https://github.com/Crooked-One/matts-acc-manager/issues/75).

**In short:** as long as the login is admin / admin, signing in opens a page that looks like the sign-in page and asks for a new password. Nothing else can be opened until it is changed. Then the app opens and never asks again. The login can no longer be set in the container settings.

Reviewed: 2026-12-26, trimmed. Sections keep their numbers. The drawing in section 3, the other sections and the other UX numbers are in git: `git show c95ec6a:docs/first-sign-in-ux.md`.

## 1. The problem

Before #75, someone who installed the container signed in with admin / admin and got the whole app. Nothing mentioned the password, so it often stayed. Anyone who could reach the page could then change the settings and stop the game server. The other way to set a password, in the container settings, left it there as readable text.

It happens when there is no password file: on a new installation, after an update of an installation that only used the container settings, and after a password reset.

**The promise:** nobody uses the app while the login is admin / admin, and a password is only ever set in the app.

## 3. The new page

Like the sign-in page: the brand (Matt's ACC Manager, Assetto Corsa Competizione), the heading "Choose a new password", the text "The default password must be changed before you can continue.", the fields New Password, with "At least 4 characters" under it, and Confirm New Password, a red box for an error, Change Password in red and Sign Out below it.

- **It does not ask for the current password.** The user typed it a moment ago, and everyone knows it, so asking would protect nothing.
- **Change Password** opens the app as after a normal sign-in. This browser stays signed in. All others are signed out.
- **Sign Out** goes to the sign-in page and changes nothing. The next sign-in asks again.

## 4. What the user decided

- **The text on the new page** says only that the default password must be changed. It does not explain why.
- **Errors about the password itself are specific:** the two differ, too short, same as the current one. **Every other failure gets one generic message**, and the reason goes to the container log.
- **Only "admin" is blocked** as a new password, on the new page and in the Account tab. There is no other comparison: entering the current password again in the Account tab is accepted, as today. Installations that already stored "admin" are left alone.
- **The minimum length stays 4 characters.** This is a hobby app, and a weak password is the user's own choice.
- **The fault in the Account tab is fixed here:** a wrong Current Password led to the sign-in page without a word, although the user was still signed in. Now the user stays in the tab and sees "Current password is incorrect".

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
| Anything else: the file cannot be written, the file became damaged in the meantime, no answer from the server | Something went wrong. Please try again, or check the container log. | Change Password |

While saving, the main button says "Saving…" and both buttons are disabled. There is no success message: the app opening is the confirmation.

### 5.2 Sign-in page

- The hint becomes: "First time here, or was the login reset? Use **admin** / **admin**, then choose a new password." It is always shown, as today, so it does not tell strangers whether the default login works.
- New message in the red box, only after a change that did not count: "Your password was not changed. Please sign in again."

### 5.3 Account tab

Layout and labels stay. A wrong Current Password is reported first, as "Current password is incorrect". Then come the errors of 5.1, in that order and shown as today, next to the button and as a red toast. Two things differ from 5.1:

- "admin" gets the text "The default password cannot be used", because it need not be the current one.
- There is no check that the new password differs from the current one.

### 5.5 Focus, keyboard, password managers, screen reader, phone

- The page opens with the focus in New Password. Tab order: New Password, Confirm New Password, Change Password, Sign Out. Enter in a field is Change Password.
- A password manager must be able to offer a new password for both fields and to save it for the username admin.
- A screen reader hears the page title and the field labels, "At least 4 characters" with the first field, and each error when it appears.
- At 760px and below the buttons are at least 44px high and the fields use 16px text, so that a phone does not zoom in. Nothing scrolls sideways at 320px.

### 5.6 Container log

The message for a damaged file becomes: "The password file *path* cannot be read or is incomplete, so every sign-in is refused. Delete the file to reset the login to admin / admin, then sign in and choose a new password straight away."

Every failure that shows the generic message puts its reason in the log, for example "No space left on device" or the message above. The exception is a server that cannot be reached: it may have nothing to log. The manager log keeps its line "changed account password".

### 5.8 Unraid template

- The template has no fields for the login. A container that is already installed may keep them in its own settings, where they do nothing.
- Older entries in the list of changes stay, also the one that names the two variables. A new entry belongs to the next release.

## 6. Every place where it can come up

"Required" means that the login is still admin / admin.

| Place | Behaviour |
| --- | --- |
| Update of an installation whose password was changed in the app | No change, and no question. That name and password work. Browsers stay signed in |
| Update of an installation whose login was only set in the container settings | The name and password from the settings are refused. Sign in with admin / admin and choose a new password. The username becomes admin. To keep the old login, change the password in the Account tab before updating |
| Required, on a page that others can reach | Until the password is changed, anyone who can reach the page can change it instead of the owner. The README says to do it straight after installing or a reset |
| Any address of the app while required, also `/#account` or an unknown one | The new page. After the change the app opens on its usual tab, not on that address |
| API requests while required | Refused, and nothing is read, changed or restarted. Only changing the password and signing out work |
| Sign-in page while signed in and required | The new page |
| Address of the new page when not required | Signed in: the app. Signed out: the sign-in page |
| A tab that was open when it became required, for example after an update | The next save or button leads to the new page. Since #51, what the Dashboard asks for by itself does not leave the page: it says that you are signed out and offers Sign In. This includes a tab that still runs the app from before the update. It may ask to sign in again first |
| A browser signed in under a name from the container settings | The same. The login becomes admin with the new password, not the old name |
| Unsaved edits in such a tab | Lost, as with an expired login today. That is [#9](https://github.com/Crooked-One/matts-acc-manager/issues/9), and it can only happen once per reset |
| A second browser, after the change in the first | Signed out: its next request leads to the sign-in page |
| Two windows on the new page, both submit | The first one counts. The second changes nothing and goes to the sign-in page with the message from 5.2. This holds in the same browser too |
| Double click or Enter twice | One change, and the app opens. The same after the generic message, if there was no answer but the first try had arrived: sending the same password again opens the app |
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
| R8 | Signing out ends only this session, for good (not yet when the data folder cannot be written: [#89](https://github.com/Crooked-One/matts-acc-manager/issues/89)) | `test_auth.py` |
| R9 | A damaged password file refuses every sign-in and is never replaced or taken as missing | #65 |
| R10 | Its log message shows none of the contents and appears at most every 10 minutes | `verify()`, `test_auth.py` |
| R11 | An interrupted or failed change leaves the old password working | #65, `set_password()` |
| R12 | A refused change changes nothing, and no answer repeats a password | `change_password()`, `request_not_valid()` |
| R13 | Passwords are stored only as a hash and appear in no log | `test_auth.py` |
| R14 | Signing in works even if sessions cannot be stored | `_save_sessions()`, `test_auth.py` |
| R15 | Changing the password in the Account tab keeps this browser signed in, clears the fields and says "Password changed" | `loadAccount()` |
| R16 | An expired login in the app leads to the sign-in page. Since #51, a request that no click asked for only fails | R16 of [stale-save-ux.md](stale-save-ux.md), `api()` |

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
| New password differs from the current one | On the new page, where the current one is "admin". Elsewhere only "admin" is refused | User |
| The forced change ends all other sessions | Yes | User, in the issue |
| The two variables are removed and ignored, and their login is not moved over | Yes | User, in the issue |
| Deleting `auth.json` resets the login | Stays | User, in the issue |
| A page of its own (section 8) | Yes | UX, approved by the user |
| Current password on the new page | Not asked | UX, approved by the user |
| Browsers still signed in when a change becomes required | Go to the new page and are not signed out first. The page explains what happened, while the sign-in page would only refuse the old password | UX, approved by the user |
| Unsaved edits in an open tab | Lost, left to #9 | UX, approved by the user |
| Variables that are still set | Nothing in the app or the log mentions them. The README does | UX, approved by the user |
| Password fields get the dark look everywhere | Yes. Otherwise the new page either looks odd or differs from the sign-in page | UX, approved by the user |
| Text on the new page, generic message with the reason in the log, minimum of 4, Account tab fault | Section 4 | User |

## 10. Requirements for the technical design

| # | Requirement |
| --- | --- |
| UX-1 | The app must be able to tell on every request that the login is still admin / admin. A missing password file means yes. An existing one, damaged or not, means no |
| UX-3 | After the change the app opens, and the question does not return after a restart or an update. After deleting `auth.json` it returns without a restart |
| UX-6 | Of several submissions only the first can change the password. A later one with another password is never reported as saved. Repeating the same one from the same browser opens the app |
| UX-9 | A tab that was open before the update or the reset reaches the new page or the sign-in page at its next request. It does not stay in the app with errors. Since #51, requests that no click asked for only say that you are signed out |
| UX-11 | `ACC_AUTH_USER` and `ACC_AUTH_PASS` have no effect, and no text in the app, the README or the template offers them |
| UX-14 | Everything in section 7 still holds |

**Out of scope:** moving an old login over, changing the username in the app, limiting sign-in attempts, ending other sessions after a change in the Account tab, showing or rating the typed password, and #9.
