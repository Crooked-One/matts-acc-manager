# Preset requests from other origins: technical design

Status: approved by the user on 2026-12-24. Written against commit `61c37bf` on 2026-12-24. Covers [#91](https://github.com/Crooked-One/matts-acc-manager/issues/91).

Test plan: `preset-origin-test-plan.md`, written after approval.

## 1. Summary

A web page on another origin, for example another port of the same host, can no longer apply, import, save, update or delete a preset with the session of someone who is signed in. The server answers 403 and changes nothing.

The app's own page keeps working directly and behind any reverse proxy, and so do scripts that send neither `Origin` nor `Sec-Fetch-Site`, such as `curl`.

**Visible change:** none in normal use. One new message can appear, once, to someone whose page was already open during the update and who uses a plain-http proxy that changes `Host` (section 4.3). Reloading the page solves it.

**Out of scope:** routes other than presets (section 4.4 lists what can reach them), the Dashboard issues #68, #30 and #51, and #90.

## 2. Decisions

| Topic | Decision | Alternatives, and why not | Decided by |
| --- | --- | --- | --- |
| Scope | Requests that change or apply presets | | User: "Block preset requests from other origins" |
| Routes | Every request under `/api/presets` except `GET`, `HEAD` and `OPTIONS`: apply, import, import check, save, update, delete | Only apply and import, as the issue requires: the check needs a list of routes instead of one rule, and saving a preset stays open on builds with an older FastAPI (section 4.4). Every route of the app: safer still and one condition shorter, but wider than was asked | Design, from the user's words |
| How another origin is recognised | `Sec-Fetch-Site`, then a header that only the app's page sends, then `Origin` against `Host` (section 4.1) | See section 4.2 | Design |
| Place | `AuthMiddleware`, after the check of the session | A dependency on each route: a new route could be added without it, and FastAPI reads an upload before it runs dependencies | Design |
| Answer | 403 with a text | 401 sends the page to `/login`. 400, 409 and 422 already have a meaning on these routes | Design |
| Log | Nothing in the manager log. The container log has uvicorn's usual line with 403 | A line per refusal: a hostile page could send thousands, and the log keeps 5,000 lines, so it could push out the history. Without a line, #90 (line breaks in the log) is not involved either | Design |
| Setting for trusted origins | None | A variable with the app's public address: something to set up, and no case needs it | Design |

## 3. What browsers and proxies send

All sources were read on 2026-12-24.

| Fact | Source |
| --- | --- |
| Cookies are shared by all ports of a host, and another port is the same site. So `SameSite=Lax` does not keep the session cookie out of the requests in the issue | [RFC 6265bis, sections 1 and 5.2](https://www.ietf.org/archive/id/draft-ietf-httpbis-rfc6265bis-20.txt) |
| `Sec-Fetch-Site` is `same-origin`, `same-site`, `cross-site`, or `none` for a navigation that the user started. It describes the addresses the browser sees, so a proxy that changes `Host` does not affect it | [Fetch Metadata, 2.3](https://w3c.github.io/webappsec-fetch-metadata/#sec-fetch-site-header) |
| It is sent only to a "potentially trustworthy" address: https, or localhost and `127.0.0.0/8`. **Over plain http to a LAN address, which is how the README tells people to open the app, no browser sends it** | [Fetch Metadata](https://w3c.github.io/webappsec-fetch-metadata/), [Secure Contexts, 3.1](https://www.w3.org/TR/secure-contexts/#is-origin-trustworthy) |
| Sent since Chrome 76, Firefox 90 and Safari 16.4 | [MDN data](https://github.com/mdn/browser-compat-data/blob/main/http/headers/Sec-Fetch-Site.json) |
| `Origin` is added to every request other than `GET` and `HEAD`, also to the own origin. It is `null` for a form on a page with the referrer policy `no-referrer`, and for an https page that posts to http, among others | [Fetch, "append a request Origin header"](https://fetch.spec.whatwg.org/#append-a-request-origin-header) |
| A script may send a header of its own to another origin only after the server agreed to it in a preflight. A form cannot send one. Without a preflight, a request can have only the types urlencoded, multipart and `text/plain`, or no type | [Fetch, CORS-safelisted request-header](https://fetch.spec.whatwg.org/#cors-safelisted-request-header), [OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html#employing-custom-request-headers-for-ajaxapi) |
| nginx sends `Host $proxy_host`, the address of the app, unless told otherwise. SWAG and this repo's sample use `$host`, which has no port | [nginx](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header), [SWAG](https://github.com/linuxserver/docker-swag/blob/master/root/defaults/nginx/proxy.conf.sample) |

**Where sources disagree:**

- Go's `CrossOriginProtection` says that `Sec-Fetch-Site` is "available in all browsers since 2023". That is the browser version only: the specification, MDN and OWASP all limit it to trustworthy addresses, as the [article behind the Go code](https://words.filippo.io/csrf/) does. The design follows the specification.
- Firefox did not add `Origin` to a POST at first. MDN says until version 70, [Mozilla's bug](https://bugzilla.mozilla.org/show_bug.cgi?id=446344) has 59 as its target. Either way it is a browser from before 2020 (section 4.5).

## 4. Backend

Apply with `python3 docs/qa_run.py apply docs/preset-origin-design.md`. It also makes the changes of section 5.

```python file=app/main.py
<<<<<<<
class AuthMiddleware(BaseHTTPMiddleware):
=======
_NOT_FROM_THIS_PAGE = ("The app could not tell that this request came from its own page. "
                       "Reload the page and try again.")


def _from_another_origin(request: Request) -> bool:
    """Whether a browser may have sent this for a page that is not this app's. A page on another
    port of the same host is the same site, so its requests carry the session cookie."""
    # The browser's own word for it. It leaves this out over plain http, except to localhost.
    site = request.headers.get("sec-fetch-site")
    if site:
        return site not in ("same-origin", "none")
    # Sent by api() in app.js. A browser asks this server before it lets another origin send
    # it, and the server never agrees. So this holds behind a proxy that changes Host too.
    if request.headers.get("x-acc-manager"):
        return False
    # A page opened before that header was added, or a script. Current browsers add Origin
    # to every POST, so a request without it is taken as coming from a script.
    origin = request.headers.get("origin")
    host = request.headers.get("host", "").lower()
    return origin is not None and origin.lower() not in (f"http://{host}", f"https://{host}")


class AuthMiddleware(BaseHTTPMiddleware):
>>>>>>>
<<<<<<<
    of the page answers that by opening /login, which leads on to the new page."""
=======
    of the page answers that by opening /login, which leads on to the new page.
    With a session, a request that changes presets or applies one must also come from
    the app's own page or from a script, not from a page of another origin."""
>>>>>>>
<<<<<<<
            detail, page = "The default password must be changed first", "/new-password"
        else:
=======
            detail, page = "The default password must be changed first", "/new-password"
        elif (path.startswith("/api/presets") and request.method not in ("GET", "HEAD", "OPTIONS")
              and _from_another_origin(request)):
            return JSONResponse({"detail": _NOT_FROM_THIS_PAGE}, status_code=403)
        else:
>>>>>>>
```

### 4.1 The rule

The first line that fits decides.

| The request has | Result |
| --- | --- |
| `Sec-Fetch-Site` `same-origin` or `none` | Allowed |
| `Sec-Fetch-Site` with anything else, such as `same-site` or `cross-site` | Refused, also with `X-ACC-Manager` |
| `X-ACC-Manager`, not empty | Allowed |
| No `Origin` | Allowed: a script |
| `Origin` equal to `http://` or `https://` plus `Host`, ignoring case | Allowed |
| Any other `Origin`, including `null` and an empty one | Refused |

An empty `Sec-Fetch-Site` counts as absent, so the later lines decide.

Without a session the answer is 401 as before, whatever the headers say.

### 4.2 Why three signals

Each one alone fails somewhere:

| Situation | Only `Sec-Fetch-Site` | Only `Origin` against `Host` | Only the header | All three |
| --- | --- | --- | --- | --- |
| Attack over plain http to a LAN address | **Not noticed** | Refused | Refused | Refused |
| Attack over https or on localhost | Refused | Refused | Refused | Refused |
| Attack with `Origin: null` | Refused if sent | Refused | Refused | Refused |
| Own page, no proxy | Works | Works | Works | Works |
| Own page, proxy ends TLS and changes `Host` | Works | **Refused** | Works | Works |
| Own page, plain-http proxy changes `Host` or drops its port | Works, unprotected | **Refused** | Works | Works |
| Own page in Safari before 16.4 | Works, unprotected | Works unless `Host` changes | Works | Works |
| Page that was open during the update | Works | Works unless `Host` changes | **Refused** | Works, except in the case in section 4.3 |
| `curl` and other scripts, older checks in `docs/` | Work | Work | **Refused** | Work |

`Sec-Fetch-Site` and `Origin` together, as in [Go's standard library](https://github.com/golang/go/blob/master/src/net/http/csrf.go), need no change to the page. They refuse the app's own page behind a plain-http proxy that changes `Host`, which is what nginx does by default. The issue asks for proxies to keep working, and the header costs one line.

**Not chosen either:**

- **A token in the page:** more code, and it breaks open pages and scripts in the same way as the header alone.
- **`SameSite=Strict`:** another port is still the same site.
- **Requiring a JSON content type:** the app's own import is multipart.
- **`X-Forwarded-Host`:** not every proxy sends it, and SWAG's has no port either.

### 4.3 A page that was already open during the update

It has no `X-ACC-Manager`. Apply and import still work directly, behind an https proxy with a current browser, and behind a proxy that passes `Host` with its port. They are refused only when all of this is true: plain http, and a proxy that changes `Host` or drops the port. The person then sees one of these, and reloading solves it:

| Action | Text |
| --- | --- |
| Apply | "Preset not applied", "The app could not tell that this request came from its own page. Reload the page and try again. No changes were made. The server was not restarted." |
| Import | "Import failed: The app could not tell that this request came from its own page. Reload the page and try again." |

### 4.4 What a page of another origin can reach

"Older FastAPI" means before 0.132.0 (February 2026), which read a body without a content type as JSON ([release notes](https://fastapi.tiangolo.com/release-notes/), [explanation](https://fastapi.tiangolo.com/advanced/strict-content-type/)). `requirements.txt` allows 0.110 and newer, so it depends on the day an image was built. A script can send such a body without a preflight.

| Route | Without this change | With it |
| --- | --- | --- |
| `POST /api/presets/{name}/apply` | **Reached** | Refused |
| `POST /api/presets/import` | **Reached** | Refused |
| `POST /api/presets/import/check` | Reached. Changes nothing, and the page cannot read the answer | Refused |
| `POST /api/presets` | 422. Reached with an older FastAPI | Refused |
| `PUT` and `DELETE /api/presets/{name}` | Not reached: the method needs a preflight | Refused |
| `GET /api/presets/{name}/export` | Reached. The page cannot read the file, but each request adds a log line | No change |
| `PUT /api/config/{name}` and `/save` | Not reached: the method needs a preflight | No change |
| `POST /api/docker` | 422. **Reached with an older FastAPI: it can stop or restart the game server** | No change |
| `POST /api/auth/password` | 422. Reached with an older FastAPI, but needs the current password | No change |
| `POST /api/auth/first-password` | 422. Reached with an older FastAPI. Has an effect only for a session that still has to choose its first password | No change |
| `POST /login` | Reached: can sign the browser in, but only with a password the page knows | No change |
| `GET /logout` | Reached: signs the user out | No change |

A preflight never succeeds: the app answers `OPTIONS` with 401 or 405 and sends no `Access-Control-Allow-…` header.

### 4.5 What stays possible

- **A plain-http proxy that drops the port, and a hostile page on port 80 of the same host name.** `Origin` then equals the shortened `Host`. The app cannot tell this from an open page of the old version. With https the browser sends `Sec-Fetch-Site`, and it is refused.
- **A browser from before 2020, or an extension or proxy that removes `Origin`,** over plain http: the request looks like a script.
- **A proxy that itself allows other origins** (`Access-Control-Allow-…`) over plain http.

**Traps:**

- `Sec-Fetch-Site` must come first. If the header came first, a proxy with loose CORS rules would let a page through that the browser had already named as foreign.
- Do not parse `Origin` with `urlsplit()` and compare hosts: `null` has the host `""`, which equals a missing `Host`, and a malformed one raises an error.
- `same-site` is not harmless: it is exactly the attack in the issue.

## 5. Frontend and texts

`api()` sends `X-ACC-Manager: 1` with every request. The import passes `headers: {}` so that the browser sets the multipart boundary; it must get the new header and still no content type. `presets.js` does not change: its own `fetch()` is the export, a `GET`.

```js file=app/static/app.js
<<<<<<<
/* `withVersion`: answer { body, version }, for a config file. */
=======
/* `withVersion`: answer { body, version }, for a config file.
   X-ACC-Manager tells the server that this page sent the request. See _from_another_origin(). */
>>>>>>>
<<<<<<<
  const r = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
=======
  const headers = { "X-ACC-Manager": "1", ...(opts.headers || { "Content-Type": "application/json" }) };
  const r = await fetch(path, { ...opts, headers });
>>>>>>>
```

```markdown file=README.md
<<<<<<<
- **Forgot the password** — delete `<appdata>/auth.json`, sign in with `admin` /
=======
- **"The app could not tell that this request came from its own page"** — reload the
  page. Requests that change presets are refused when they come from another website.
  Behind some reverse proxies, a page that was open during an update looks like one.
- **Forgot the password** — delete `<appdata>/auth.json`, sign in with `admin` /
>>>>>>>
```

```markdown file=CLAUDE.md
<<<<<<<
- `loadedData` in `app.js` caches the config tabs. Clear it when live config changes elsewhere.
=======
- Send requests from the page with `api()`. It adds `X-ACC-Manager`, without which a change to presets can get 403 behind a proxy.
- `loadedData` in `app.js` caches the config tabs. Clear it when live config changes elsewhere.
>>>>>>>
```

## 6. What the tests must prove

"Unchanged" means the bytes of `cfg/*.json`, of `presets/*.json` and of `manager.log`.

**The two requests of the issue:** each answers 403 with the text of section 4 in `detail`, and everything is unchanged. Send them with `Origin` on another port, once with `Sec-Fetch-Site: same-site` and once without it (plain http on a LAN).

- Apply: urlencoded, empty body, a preset whose track differs from the live one.
- Import: multipart with `file`, `name` of an existing preset and `overwrite=true`.

**The rule:** each line of section 4.1, through the API. Include:

| Headers | Result |
| --- | --- |
| `Origin: null` | 403 |
| `Sec-Fetch-Site: cross-site`, without `Origin` | 403 |
| `Sec-Fetch-Site: same-site` with `X-ACC-Manager: 1` | 403 |
| `Origin` that only starts with the own address, such as `http://<host>.example` | 403 |
| None of the three | 200 |
| `Origin` `http://` + `Host`, with a port; and one that differs in upper and lower case | 200 |
| `Origin: https://…`, the same `Host` (a proxy that ends TLS) | 200 |
| `Origin` and `Host` differ, `Sec-Fetch-Site: same-origin` (the same, `Host` changed) | 200 |
| `Origin` with a port, `Host` without it, `X-ACC-Manager: 1` (plain-http proxy) | 200 |
| The same without `X-ACC-Manager` (page from before the update) | 403 |

**Routes:** with the headers of the issue, import check, save, update and delete also answer 403 and change nothing. `GET /api/presets` and an export still answer 200. Without a session, the apply request of the issue answers 401.

**The page** (`qa_page.js`): Apply and import send `X-ACC-Manager`. The import sends no content type of its own. `qa_page.js` sends no `Origin`, so a check that only sees Apply succeed proves nothing about the rule: look at the headers.

**After a refusal:** the same apply without the foreign headers succeeds, and an upload of 5 MB from another origin gets its 403 rather than a broken connection (needs the running server).

**Older checks this contradicts:** none. The Python tests and all older plans pass on the prototype unchanged, because they send neither `Origin` nor `Sec-Fetch-Site`.

### In a real browser, by QA

The attack has not been tried in a browser yet, so the first step is to see it work on the old code. Use `127.0.0.1` everywhere: `localhost` is another site, and the browser would not send the cookie.

1. Make a copy of the old version, start both, and serve the hostile page on a third port. Choose other ports if these are taken.

   ```bash
   mkdir -p .qa/old .qa/attack
   git archive 61c37bf | tar -x -C .qa/old
   QA_PORT=8394 python3 .qa/old/docs/qa_server.py start ""     # old version
   QA_PORT=8395 python3 docs/qa_server.py start ""             # this version
   python3 -m http.server 8399 --bind 127.0.0.1 --directory .qa/attack
   ```

2. Save this as `.qa/attack/index.html`:

   ```html
   <!DOCTYPE html><title>Another origin</title>
   <form id="apply" method="post"><button>Apply</button></form>
   <form id="imp" method="post" enctype="multipart/form-data">
     <input type="file" name="file"><input name="name" value="source"><input name="overwrite" value="true">
     <button>Import</button></form>
   <button id="both">Import, then apply, by script</button>
   <script>
   const api = `http://${location.hostname}:${new URLSearchParams(location.search).get("port")}/api/presets/`;
   const evil = new File([JSON.stringify({ format: "acc-manager-preset", formatVersion: 1,
     configs: { event: { track: "suzuka" } } })], "x.json", { type: "application/json" });
   document.querySelector("#apply").action = api + "source/apply";
   const imp = document.querySelector("#imp"), files = new DataTransfer();
   imp.action = api + "import";
   files.items.add(evil);
   imp.elements.file.files = files.files; // no choice by the user
   document.querySelector("#both").onclick = async () => {
     const opts = { method: "POST", mode: "no-cors", credentials: "include" };
     const body = new FormData();
     for (const [k, v] of [["file", evil], ["name", "source"], ["overwrite", "true"]]) body.append(k, v);
     await fetch(api + "import", { ...opts, body });
     await fetch(api + "source/apply", opts);
     document.title = "sent";
   };
   </script>
   ```

3. For the old version and then for this one: sign in at `http://127.0.0.1:<port>` (admin / admin) and note the track in Race Weekend. In the same browser open `http://127.0.0.1:8399/?port=<port>`. Run `reset ""` with the same `QA_PORT` before each row. All ports share one cookie and a reset ends every session, so sign in again after every reset and whenever you change the version.

   | Press | Old version: the attack works | This version |
   | --- | --- | --- |
   | Apply | The browser shows `{"applied":[…],"preset":"source"}`. The live track is Spa, and Recent activity has "applied preset — source" by admin | The browser shows the 403 text. Track, presets and activity are as before |
   | Import | `"replaced":true`. The preset `source` now holds only the track Suzuka | The 403 text. `source` still has all its sections |
   | Import, then apply | The page cannot see the answers. The live track is Suzuka | The live track, `source` and activity are as before. The network list shows 403 twice |

   If an attack does not work on the old version, the result for this version proves nothing: find out why, for example a missing cookie in the request.

4. In this version, use the app's own page: apply a preset, and import one with Yes and with No. All succeed. The import request has `X-ACC-Manager`, and a multipart content type with a boundary.

5. **Plain http on a LAN address** is how most people open the app, and there the browser sends no `Sec-Fetch-Site`. Steps 3 and 4 on `127.0.0.1` do not show it. Repeat them for this version through the computer's own LAN address, with a forwarder for the app and for the hostile page, and look in the network list that `Sec-Fetch-Site` is absent and `Origin` is there. While it runs, others on the network can reach the test copy, so stop it straight afterwards. Do not write the address down in the results. If this cannot be done, report it as not run.

   ```bash
   # forward.js: node forward.js <LAN address> 8395   and   node forward.js <LAN address> 8399
   const net = require("net"), [, , host, port] = process.argv;
   net.createServer((a) => { const b = net.connect(port, "127.0.0.1"); a.pipe(b).pipe(a);
     a.on("error", () => b.destroy()); b.on("error", () => a.destroy()); }).listen(port, host);
   ```

6. Stop what you started: the web server, the forwarders and both copies. Run `clean` in the old copy first, because `clean` in this checkout deletes all of `.qa/`.

**What no test here covers:** a real nginx or SWAG, and Safari and Firefox.

## 7. Existing issues nearby

Not part of this change:

- **`POST /api/docker` and the password routes on images built with FastAPI before 0.132.0** can be reached from another origin (section 4.4). Requiring `fastapi>=0.132` in `requirements.txt`, or dropping the path condition from the new check, would close it.
- `GET /api/presets/{name}/export` writes a log line, so a page of another origin can fill the manager log.
- `GET /logout` lets any page sign the user out.

## 8. Definition of done

- The behaviour of section 4.1 in place, for the routes in section 4.4.
- Automated tests and the test plan pass, and the older plans pass unchanged.
- The attack tried in a real browser on the old and the new version.
- README updated. No new dependencies.
