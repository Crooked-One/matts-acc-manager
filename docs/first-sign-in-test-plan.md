# First sign-in: QA test plan

For an AI agent checking an implementation of [first-sign-in-design.md](first-sign-in-design.md) (issue [#75](https://github.com/Crooked-One/matts-acc-manager/issues/75)). "§" refers to its sections, "UX" to [first-sign-in-ux.md](first-sign-in-ux.md), which has the texts and the requirements UX-1 to UX-14 and R1 to R16.

## 1. Start and stop the test copy

```bash
python3 docs/qa_server.py start ""    # http://127.0.0.1:8390, sign in with admin / admin
python3 docs/qa_server.py stop
```

`restart` loads backend changes. `reset ""` restores the test data. `clean` stops it and deletes `.qa/`.

- **The copy starts with a stored password, admin / admin, and opens the app.** Delete `.qa/data/auth.json` to make the first sign-in required. No restart is needed. Run `reset ""` to get back.
- Use `127.0.0.1`, not `localhost`, which shares its login cookie with the dev server.
- Report problems; do not fix them. Do not edit app code or `./data`. Do not run `test_auth_flow.py`.
- One agent per checkout at a time. Run `clean` when finished.
- Groups D to F need Node 22 or newer and no packages. They run the real pages with [qa_page.js](qa_page.js). Without Node, mark them NOT RUN.

**Test data:** the base data. Passwords typed by the checks start with `SECRET-`, except the short ones, and must never appear in a log or an answer. [first_sign_in.sh](qa_fixtures/first_sign_in.sh) has the shell helpers.

## 2. Check first

- **While the login is admin / admin, a signed-in session can do three things and no more** (A1 to A4). The reason for the issue.
- **The change ends every other session, and they stay ended after a restart** (A6 to A8). None of their requests gets through while it is saved (H).
- **A damaged `auth.json` is never taken as missing** (C1 to C5). Otherwise anyone could get in with admin / admin.
- **A failed write leaves everything as it was and says why in the container log** (B3 to B5, B7).

## 3. Command-line tests

```bash
python3 docs/qa_run.py checks docs/first-sign-in-test-plan.md
```

Then run the tests of the other areas the change impacts, if any.

`test_auth.py` covers every route and rule of the server, simultaneous changes, requests at every step of the change, the order of the two writes and failures between them. The checks below use a real process, real files and the real pages.

### A. The forced change on the running server

A2 asks for every address that the app itself lists. A3 repeats the requests that would do harm, with a body that is valid.

```sh
python3 docs/qa_server.py reset "" >/dev/null && . .qa/env.sh && . docs/qa_fixtures/first_sign_in.sh
q "$U/openapi.json" > .qa/openapi.json
rm .qa/data/auth.json
t "A1 signing in leads to the new page" "/new-password /new-password" "$(signin one admin admin) $(signin two admin admin)"
t "A1 it is the new page" "200 1" "$(to one /new-password) $(as one $U/new-password | grep -c '<h1>Choose a new password</h1>')"
before=$(state)

python3 - > .qa/routes.txt <<'PY'
import json, re
for path, methods in json.load(open(".qa/openapi.json"))["paths"].items():
    for method in methods:
        if path not in ("/login", "/logout", "/new-password", "/api/auth/first-password"):
            print(method.upper(), re.sub(r"\{.*?\}", "event", path))
PY
t "A2 the app lists its addresses" yes "$([ "$(wc -l < .qa/routes.txt)" -gt 25 ] && echo yes)"
open=""
while read -r method path; do
  got=$(to one "$path" -X "$method" -H 'Content-Type: application/json' -d '{}')
  case "$path" in /api/*) want=401 ;; *) want="303 /new-password" ;; esac
  [ "$got" = "$want" ] || open="$open $method $path: $got;"
done < .qa/routes.txt
t "A2 every address is refused" "" "$open"
for path in / /docs /openapi.json /nothing /login; do t "A2 $path leads to the new page" "303 /new-password" "$(to one $path)"; done

send() { _m=$1; _p=$2; shift 2; to one "$_p" -X "$_m" "$@"; }
J='Content-Type: application/json'
t "A3 save a file" 401 "$(send PUT /api/config/bop -H "$J" -d '{"data":{"entries":[]}}')"
t "A3 apply a preset" 401 "$(send POST /api/presets/source/apply -H "$J" -d '{}')"
t "A3 delete a preset" 401 "$(send DELETE /api/presets/source)"
t "A3 save a preset" 401 "$(send POST /api/presets -H "$J" -d '{"name":"new","configs":{}}')"
t "A3 restart the game server" 401 "$(send POST /api/docker -H "$J" -d '{"action":"restart"}')"
t "A3 the Account tab's change" 401 "$(send POST /api/auth/password -H "$J" -d '{"current_password":"admin","new_password":"SECRET-tab","confirm_password":"SECRET-tab"}')"
t "A4 no file changed and no Docker request" "$before" "$(state)"
t "A4 without a session: sign-in page, 401" "303 /login 303 /login 401" "$(to none /) $(to none /new-password) $(to none /api/config)"

as two "$U/logout" -o /dev/null
t "A5 signed out" "303 /login" "$(to two /)"
t "A5 the next sign-in asks again" /new-password "$(signin two admin admin)"

t "A6 four characters are enough" '{"ok":true} 200' "$(first one abcd)"
pid=$(cat .qa/app.pid)
for when in "at once" "after a restart"; do
  t "A6 the app opens, $when" "200 200" "$(to one /) $(to one /api/config)"
  t "A6 the new page is over, $when" "303 /" "$(to one /new-password)"
  t "A7 the other session is refused, $when" "303 /login 401" "$(to two /) $(to two /api/config)"
  t "A7 it cannot change the password, $when" '{"detail":"Not authenticated"} 401' "$(first two SECRET-two)"
  t "A8 admin / admin is refused, $when" "/login?error=1" "$(signin three admin admin)"
  t "A8 the new password works, $when" / "$(signin three admin abcd)"
  [ "$when" = "at once" ] && restart
done
t "A8 it was another process" no "$([ "$pid" = "$(cat .qa/app.pid)" ] && echo yes || echo no)"

t "A9 another password from the same browser does not count" '{"detail":"The password was not changed"} 409' "$(first one SECRET-late)"
t "A9 the same one again opens the app" '{"ok":true} 200' "$(first one abcd)"
t "A9 only the first is stored" "/login?error=1 /" "$(signin three admin SECRET-late) $(signin three admin abcd)"
t "A9 the change is logged once" 1 "$(grep -c 'admin | changed account password' "$MANAGER_LOG")"

rm .qa/data/auth.json
t "A10 file deleted: asked again without a restart" "303 /new-password 401" "$(to one /) $(to one /api/config)"
t "A10 the old password is gone, admin / admin works" "/login?error=1 /new-password" "$(signin three admin abcd) $(signin three admin admin)"
```

### B. Rules, variables, simultaneous changes and a folder that cannot be written

```sh
python3 docs/qa_server.py start "" >/dev/null; . .qa/env.sh; . docs/qa_fixtures/first_sign_in.sh; fresh
trap 'chmod 755 .qa/data' EXIT
restart ACC_AUTH_USER=other ACC_AUTH_PASS=SECRET-env
t "B1 the variables are set for the process, and have no effect" "/login?error=1 /login?error=1 /new-password" \
  "$(signin one other SECRET-env) $(signin one admin SECRET-env) $(signin one admin admin)"

before=$(state)
t "B2 the two differ" '{"detail":"New password and confirmation do not match"} 422' "$(first one SECRET-a SECRET-b)"
t "B2 too short" '{"detail":"New password must be at least 4 characters"} 422' "$(first one abc)"
t "B2 admin" '{"detail":"New password must be different from the current one"} 422' "$(first one admin)"
t "B2 nothing changed" "$before" "$(state)"

signin two admin admin >/dev/null
before=$(state)
chmod 555 .qa/data
t "B3 a folder that cannot be written" "$SOMETHING_WRONG 500" "$(first one SECRET-first)"
t "B4 the reason is in the container log" 1 "$(grep -c 'The password was not changed, because a file in .*/data could not be written: .*Permission denied' "$APP_LOG")"
t "B5 still required, for both sessions" "303 /new-password 303 /new-password" "$(to one /) $(to two /)"
t "B5 no file changed" "$before" "$(state)"
t "B5 admin / admin still works" /new-password "$(signin three admin admin)"
chmod 755 .qa/data

# Four browsers at the same moment, each with its own password.
for n in 1 2 3 4; do signin s$n admin admin >/dev/null; done
for n in 1 2 3 4; do first s$n SECRET-s$n > .qa/s$n.txt & done; wait
won=$(grep -l ' 200$' .qa/s[1-4].txt | sed 's/.*s\([1-4]\).txt/\1/')
t "B6 one of four simultaneous changes counts" 1 "$(echo $won | wc -w | tr -d ' ')"
opens=""; for n in 1 2 3 4; do [ "$(signin three admin SECRET-s$n)" = / ] && opens="$opens$n"; done
t "B6 its password is the one that works" "$won" "$opens"
in=""; for n in 1 2 3 4; do [ "$(to s$n /)" = 200 ] && in="$in$n"; done
t "B6 its browser is the one that is signed in" "$won" "$in"

chmod 555 .qa/data
t "B7 Account tab, a folder that cannot be written" "$SOMETHING_WRONG 500" "$(change s$won SECRET-s$won SECRET-tab)"
chmod 755 .qa/data
t "B7 the old password still works" "/ /login?error=1" "$(signin three admin SECRET-s$won) $(signin three admin SECRET-tab)"
t "B7 the reason is in the container log" 2 "$(grep -c 'The password was not changed, because' "$APP_LOG")"
t "B7 changed after that" "{\"ok\":true,\"user\":\"admin\"} 200" "$(change s$won SECRET-s$won SECRET-tab)"

t "B8 both logs were written" "yes 2" "$([ -s "$APP_LOG" ] && echo yes) $(grep -c 'changed account password' "$MANAGER_LOG")"
t "B8 no password in a log or a data file" "" "$(grep -rl 'SECRET-[a-z]' "$APP_LOG" .qa/data --include='*.log' --include='auth.json*' --include='sessions.json*')"
t "B8 no temporary files left" "" "$(ls .qa/data | grep tmp)"
```

### C. A damaged password file

```sh
python3 docs/qa_server.py start "" >/dev/null; . .qa/env.sh; . docs/qa_fixtures/first_sign_in.sh; fresh
signin one admin admin >/dev/null
t "C1 required before" "303 /new-password" "$(to one /)"
printf '{' > .qa/data/auth.json
t "C1 damaged: the app opens for who is signed in, the new page does not" "200 303 /" "$(to one /) $(to one /new-password)"
t "C2 every sign-in is refused, with the usual answer" "/login?error=1 /login?error=1" "$(signin two admin admin) $(signin two admin SECRET-x)"
t "C3 the forced change gives the generic text" "$SOMETHING_WRONG 500" "$(first one SECRET-first)"
t "C3 so does the Account tab" "$SOMETHING_WRONG 500" "$(change one admin SECRET-tab)"
t "C4 the file is left alone" "{" "$(cat .qa/data/auth.json)"
t "C4 the message, once for all of these" 1 "$(grep -cF "The password file $QA/data/auth.json cannot be read or is incomplete, so every sign-in is refused. Delete the file to reset the login to admin / admin, then sign in and choose a new password straight away." "$APP_LOG")"
restart
t "C5 the same after a restart" "/login?error=1 200 303 /" "$(signin two admin admin) $(to one /) $(to one /new-password)"
t "C5 the message again: at the start, and at the first refused sign-in after it" 3 "$(grep -c 'cannot be read or is incomplete' "$APP_LOG")"
rm .qa/data/auth.json
t "C6 deleting it is the way back" "/new-password 303 /new-password" "$(signin two admin admin) $(to one /)"
t "C7 no password in the container log" "" "$(grep 'SECRET-' "$APP_LOG")"
```

### D. The new page

The page is run with the session in `.qa/cookies.txt`, which stays signed in throughout. Each block starts without a stored password.

```sh
python3 docs/qa_server.py start "" >/dev/null; . .qa/env.sh; . docs/qa_fixtures/first_sign_in.sh; fresh
node docs/qa_page.js new-password.html <<'JS'
const GENERIC = "Something went wrong. Please try again, or check the container log.";
const [first, second, error, change, out] = ["#new", "#confirm", "#error", "#save", "#sign-out"].map($);
const label = (f) => $(`label[for="${f.id}"]`).textContent;

t("D1 title", "Choose a new password — Matt's ACC Manager", $("title").textContent);
t("D1 heading and text", ["Choose a new password", "The default password must be changed before you can continue."],
  [$("h1").textContent, $(".login-sub").textContent]);
t("D1 fields, top to bottom", ["New Password", "Confirm New Password"], [label(first), label(second)]);
t("D1 hint, tied to the first field", ["At least 4 characters", "new-hint"], [$("#new-hint").textContent, first.getAttribute("aria-describedby")]);
t("D1 buttons", ["Change Password", "Sign Out"], document.querySelectorAll("button").map((b) => b.textContent));
t("D1 no field for the current password", 2, document.querySelectorAll('input[type="password"]').length);
t("D1 both must be filled in", [true, true], [first, second].map((f) => f.getAttribute("required") !== null));
t("D1 focus starts in New Password", [first.id], document.querySelectorAll("[autofocus]").map((e) => e.id));
t("D1 no error yet", true, error.classList.contains("hidden"));
t("D2 for password managers", ["new-password", "new-password", "text", "admin"], [first.getAttribute("autocomplete"),
  second.getAttribute("autocomplete"), $('[autocomplete="username"]').getAttribute("type"), $('[autocomplete="username"]').value]);
t("D2 errors are announced", "alert", error.getAttribute("role"));

async function fails(id, a, b, text, focus) {
  document.activeElement = null;
  await submit({ new: a, confirm: b });
  t(`${id} text`, [text, false], [error.textContent, error.classList.contains("hidden")]);
  t(`${id} focus`, focus, document.activeElement?.id);
  t(`${id} what was typed stays`, [a, b], [first.value, second.value]);
  t(`${id} ready for another try`, [false, false, "Change Password"], [Boolean(change.disabled), Boolean(out.disabled), change.textContent]);
}
await fails("D3 the two differ", "SECRET-a", "SECRET-b", "New password and confirmation do not match", "confirm");
await fails("D3 they differ and are too short", "abc", "ab", "New password and confirmation do not match", "confirm");
await fails("D3 too short", "abc", "abc", "New password must be at least 4 characters", "new");
await fails("D3 admin", "admin", "admin", "New password must be different from the current one", "new");

const real = fetch;
const answer = (status, body) => { fetch = async () => ({ status, ok: false, json: async () => JSON.parse(body) }); };
offline = true;
await fails("D4 no answer", "SECRET-new", "SECRET-new", GENERIC, "save");
offline = false;
for (const [name, status, sent] of [["a proxy's 502", 502, "<html>Bad Gateway"], ["a server error", 500, "Internal Server Error"],
  ["a 422 that cannot be read", 422, "<html>"], ["a 422 with a list", 422, '{"detail":[{"msg":"x"}]}'], ["a proxy's 403", 403, "<html>"]]) {
  answer(status, sent);
  await fails(`D4 ${name}`, "SECRET-new", "SECRET-new", GENERIC, "save");
}
fetch = real;
t("D4 still on the page", true, location.href.endsWith("/"));

// A slow server, and a second press meanwhile.
const release = hold();
await submit();
t("D5 while saving", ["Saving…", true, true], [change.textContent, change.disabled, out.disabled]);
t("D5 the old error is gone", true, error.classList.contains("hidden"));
const sent = requests.length;
await submit();
out.click();
t("D5 pressing again does nothing", [sent, true], [requests.length, location.href.startsWith("http")]);
release();
await settle();
t("D6 the app opens", "/", location.href);
t("D6 no second press while it opens", [true, true], [change.disabled, out.disabled]);
JS
t "D6 the password is stored" / "$(signin one admin SECRET-new)"

rm -f .qa/data/auth.json
node docs/qa_page.js new-password.html <<'JS'
const real = fetch;
fetch = async (...a) => { await real(...a); throw new TypeError("Failed to fetch"); };
await submit({ new: "SECRET-lost", confirm: "SECRET-lost" });
t("D7 changed, but the answer was lost", "Something went wrong. Please try again, or check the container log.", $("#error").textContent);
fetch = real;
await submit();
t("D7 the same password again opens the app", "/", location.href);
JS
node docs/qa_page.js new-password.html <<'JS'
await submit({ new: "SECRET-other", confirm: "SECRET-other" });
t("D8 a second window with another password goes to the sign-in page", "/login?unchanged=1", location.href);
JS
t "D8 the first one counts" "/login?error=1 /" "$(signin one admin SECRET-other) $(signin one admin SECRET-lost)"

rm -f .qa/data/auth.json
node docs/qa_page.js new-password.html <<'JS'
$("#sign-out").click();
t("D9 Sign Out", "/logout", location.href);
await fetch("/logout");
await submit({ new: "SECRET-ended", confirm: "SECRET-ended" });
t("D10 the session has ended", "/login?unchanged=1", location.href);
JS
t "D10 nothing is changed" "/new-password no" "$(signin one admin admin) $([ -e .qa/data/auth.json ] && echo yes || echo no)"
```

### E. The sign-in page

```sh
python3 docs/qa_server.py start "" >/dev/null; . .qa/env.sh
for page in login.html 'login.html?error=1' 'login.html?unchanged=1'; do
  WANT=$page node docs/qa_page.js "$page" <<'JS'
const [, query = ""] = location.search.split("?");
const text = { "": null, "error=1": "Incorrect username or password.", "unchanged=1": "Your password was not changed. Please sign in again." }[query];
const box = $("#login-error");
t(`E1 message for "${query}"`, text, box.classList.contains("hidden") ? null : box.textContent);
t(`E2 hint for "${query}"`, "First time here, or was the login reset? Use admin / admin, then choose a new password.", $(".login-hint").textContent);
JS
done
```

### F. The app's page: tabs that were open, and the Account tab

```sh
python3 docs/qa_server.py reset "" >/dev/null && . .qa/env.sh && . docs/qa_fixtures/first_sign_in.sh
cp .qa/data/auth.json .qa/auth.keep
rm .qa/data/auth.json
node docs/qa_page.js <<'JS'
t("F1 a tab that asks for data goes to the sign-in page", "/login", location.href);
location.href = "";
await exportPreset({ file: "source.json", name: "source" });
t("F1 so does Export", "/login", location.href);
location.href = "";
await api("/api/docker", { method: "POST", body: JSON.stringify({ action: "restart" }) }).catch(() => {});
t("F1 so does Restart Server", "/login", location.href);
JS
t "F1 from there on to the new page" "303 /new-password" "$(to_page=$(q -o /dev/null -w '%{http_code} %{redirect_url}' $U/login); echo "$to_page" | sed "s|$U||")"
cp .qa/auth.keep .qa/data/auth.json

cat > .qa/account.js <<'JS'
const GENERIC = "Something went wrong. Please try again, or check the container log.";
const tab = await open("account");
const fields = tab.querySelectorAll('input[type="password"]');
const state = tab.querySelector(".save-bar .muted");
const here = location.href;
async function press(...values) {
  values.forEach((v, i) => edit(fields[i], v));
  $("#toast").textContent = "";
  button(tab, "Change Password").click();
  await settle();
}
async function refused(id, text, ...values) {
  await press(...values);
  t(`${id}: beside the button and as a toast`, ["⚠ " + text, "Password change failed: " + text, true],
    [state.textContent, $("#toast").textContent, $("#toast").classList.contains("err")]);
  t(`${id}: stays in the tab, with what was typed`, [here, values], [location.href, fields.map((f) => f.value)]);
}
JS
{ cat .qa/account.js; cat <<'JS'
t("F2 the fields", ["Current Password", "New Password", "Confirm New Password"], fields.map((f) => f.parentNode.querySelector("label").childNodes[0].textContent));
await refused("F2 wrong current password", "Current password is incorrect", "SECRET-no", "SECRET-new", "SECRET-new");
await refused("F2 wrong current password comes first", "Current password is incorrect", "SECRET-no", "abc", "x");
await refused("F3 the two differ", "New password and confirmation do not match", "admin", "admin", "x");
await refused("F3 too short", "New password must be at least 4 characters", "admin", "abc", "abc");
await refused("F3 admin", "The default password cannot be used", "admin", "admin", "admin");
offline = true;
await refused("F4 no answer", GENERIC, "admin", "SECRET-new", "SECRET-new");
offline = false;
const real = fetch;
for (const status of [403, 500, 502]) {
  fetch = async () => ({ status, ok: false, json: async () => JSON.parse("<html>") });
  await refused(`F4 a proxy's ${status}`, GENERIC, "admin", "SECRET-new", "SECRET-new");
}
fetch = real;
for (const [id, current, next] of [["F5 four characters", "admin", "abcd"], ["F5 the current password again", "abcd", "abcd"]]) {
  await press(current, next, next);
  t(`${id}: accepted`, ["Password Updated ✓", "Password changed", ["", "", ""]], [state.textContent, $("#toast").textContent, fields.map((f) => f.value)]);
}
t("F5 still signed in", "admin", (await api("/api/auth/me")).user);
// "Password Updated ✓" goes after a few seconds; an error stays, and no older timer removes it.
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const seen = () => [state.textContent, state.classList.contains("fading")];
await press("abcd", "abcd", "abcd");
await refused("F7 an error right after a success", "Current password is incorrect", "SECRET-no", "abcd", "abcd");
await sleep(4500);
t("F7 the error is still there", ["⚠ Current password is incorrect", false], seen());
edit(fields[0], "SECRET-typed");
t("F7 also after an edit", ["⚠ Current password is incorrect", false], seen());
const pressed = Date.now();
await press("abcd", "abcd", "abcd");
await sleep(2800);
t("F8 still there after about 3 seconds", ["Password Updated ✓", false], seen());
await sleep(Math.max(0, pressed + 5500 - Date.now()));
t("F8 then gone", ["", false], seen());
JS
} | node docs/qa_page.js
printf '{' > .qa/data/auth.json
{ cat .qa/account.js; echo 'await refused("F6 a damaged auth.json", GENERIC, "abcd", "SECRET-new", "SECRET-new");'; } | node docs/qa_page.js
cp .qa/auth.keep .qa/data/auth.json
```

### G. What is offered to someone installing it

```sh
python3 docs/qa_server.py start "" >/dev/null; . .qa/env.sh
t "G1 the app does not read the variables" "" "$(grep -rl 'ACC_AUTH_' app --include='*.py' --include='*.js' --include='*.html')"
python3 - > .qa/offered.txt <<'PY'
import re, xml.etree.ElementTree as ET
root = ET.parse("unraid/acc-server-manager.xml").getroot()
# The list of changes keeps its older entries.
print("template:", [e.tag for e in root.iter() if e.tag != "Changes" and "ACC_AUTH_" in " ".join([e.text or "", *e.attrib.values()])])
blocks = re.split(r"\n\s*\n|\n(?=\s*(?:- |\d\. |\|))", open("README.md").read())
print("README:", [b.strip()[:23] for b in blocks if "ACC_AUTH_" in b])
PY
t "G2 the template does not offer them" "template: []" "$(sed -n 1p .qa/offered.txt)"
t "G2 the README names them only for updates and as a cause of a refused password" "README: ['**Updating from a versi', '- **The right password ']" "$(sed -n 2p .qa/offered.txt)"
```

### H. A session that keeps sending while it is ended

[ended_session.py](qa_fixtures/ended_session.py) signs in twice, lets one session send without pause on some connections, and changes the password with the other. Every request of the first must be refused. This depends on timing, so a run that passes proves little by itself: `test_auth.py` has the same without luck. For a thorough run after a change to `app/auth.py` or the middleware, use `python3 docs/qa_fixtures/ended_session.py 200 1 2 4` with a running copy, then `reset ""`.

```sh
python3 docs/qa_server.py start "" >/dev/null; . .qa/env.sh; . docs/qa_fixtures/first_sign_in.sh; fresh
python3 docs/qa_fixtures/ended_session.py 20 2 4 > .qa/ended.txt 2>/dev/null
for n in 2 4; do
  t "H1 nothing got through on $n connections" "$n connections: got through in 0 of 20 changes, 0 restarts" "$(grep "^$n " .qa/ended.txt)"
done
```

### Behaviour that must not change

| UX | Checked by |
| --- | --- |
| R1 | `test_auth.py`; A4 |
| R2, R4, R5, R7, R8, R10, R13, R14 | `test_auth.py`; R10 also C4, R13 also B8 and C7 |
| R3 | `test_auth.py`, the tests that send a file, a large body and other types to `/login` |
| R6 | `test_auth.py`, whose stored name is not admin |
| R9 | `test_auth.py`; C1 to C5 |
| R11, R12 | `test_auth.py`; B2 to B5, B7 |
| R15 | F5 |
| R16 | F4 of [stale-save-test-plan.md](stale-save-test-plan.md), D6 of [apply-dialog-test-plan.md](apply-dialog-test-plan.md), F1 |

### M. After a damaged sessions.json, in a real browser

Issue #76. The steps are in [sessions_damaged.py](qa_steps/sessions_damaged.py); [qa_browser.py](qa_browser.py) says what they need. They restart the test copy.

```sh
python3 docs/qa_server.py reset "" >/dev/null && python3 docs/qa_browser.py sessions_damaged
```

## 4. Browser tests

Only what the command line cannot show. Run `reset ""` first and keep the Browser pane visible. "Required" means: delete `.qa/data/auth.json`. Passwords for these steps: `qa-pass-1`, `qa-pass-2`. For a second browser use another host name for the same copy: a cookie belongs to its host, so `http://localhost:8390` is a second browser if no dev server is in use, and otherwise a private window.

Before W5 and W6, read `history.length` and note it: the pane's own Back button is what counts.

| ID | Do this | Expected |
| --- | --- | --- |
| W1 | Required. Sign in with admin / admin at desktop width | The new page of UX 3: brand, heading, text, two fields with the hint under the first, Change Password in red, Sign Out below it. The fields are dark, like Username on the sign-in page. `document.activeElement.id` is `new` |
| W2 | Look at it at 760, 375 and 320px (`resize_window`). Measure both buttons and the font size of the fields. Submit `abc` twice and look again with the error showing | Buttons at least 44px high, fields 16px. The error is a red box between the fields and the buttons. `document.documentElement.scrollWidth` is not larger than `innerWidth` |
| W3 | The same three widths and desktop for the sign-in page, also at `/login?unchanged=1` | Password is as dark as Username. Hint and message as in UX 5.2. No sideways scrolling. The button is at least 44px high at 760px and below |
| W4 | `reset ""`, sign in, open Account at the same widths | The three password fields look like the text fields on the Server tab. Layout as before |
| W5 | Required, reload. Press Tab from the first field to the end. Then press Enter in New Password with both fields empty, with only the first filled, and with both `abc` | Order: New Password, Confirm New Password, Change Password, Sign Out. The browser's own message at the first empty field, and no request. Then "New password must be at least 4 characters" with the focus in New Password and `abc` still in both |
| W6 | Type `qa-pass-1` in both and press Enter | The Dashboard opens. No other question |
| W7 | Press Back, twice if possible. Then open `/new-password` by address, and reload | Never a form that works: the app, or the sign-in page if the history leads there. The address opens the app |
| W8 | Required, open `/`. Type something in both fields and reload | The new page with empty fields |
| W9 | Press Sign Out. Sign in with admin / admin | The sign-in page without a message. Then the new page again |
| W10 | Required. Open the new page in two tabs of the same browser. Change to `qa-pass-1` in the first, then to `qa-pass-2` in the second | The app opens in the first. The second goes to the sign-in page with "Your password was not changed. Please sign in again.", and `qa-pass-1` signs in |
| W11 | Required, with the app open in one browser and signed in at a second. Change the password in the second, then use the first | The first goes to the sign-in page at the next click that needs a request. On the Dashboard it stays and says "You are signed out. …" (changed by issue #51) |
| W12 | `reset ""`, sign in, open the Dashboard with automatic refresh on. Delete `auth.json` and wait | (changed by issue #51) The page stays, and Connected drivers says "You are signed out. …" with **Sign In** within 10 seconds. It opens the new page in another browser tab. From the Race tab with an unsaved edit, the new page appears at Save |
| W13 | `reset ""`, Account tab: a wrong Current Password, then the right one with `qa-pass-1` | "Current password is incorrect" beside the button and as a red toast, and the tab stays. Then "Password Updated ✓", empty fields, still signed in |
| W14 | Required. `chmod 555 .qa/data`, try to change the password, `chmod 755 .qa/data`, press Change Password again | The generic message, with the focus on Change Password and what was typed still there. Then the app opens |
| W15 | Read the accessibility tree of the new page, and the console messages of the whole run | Title, both labels, "At least 4 characters" as the description of the first field, and the error as an alert. No console errors apart from refused requests |

## 5. What this plan cannot cover

- What a password manager offers and saves, and what a screen reader says. D2 and W15 check what they rely on.
- Safari, Firefox and a real phone.
- The image on a real Unraid server, and an update of an installed container that still has the variables.
- A power failure between the two writes. `test_auth.py` checks their order.

## 6. Report

Report in your reply: the commit tested, PASS / FAIL / NOT RUN per ID, steps and evidence for each failure, and a verdict. Put longer notes in `.claude/run/qa.md`, because `clean` deletes `.qa/`. Do not record results in this plan. Blockers: anything in groups A and H, a damaged file that lets someone in, a password in a log, and a form that still works after the change.
