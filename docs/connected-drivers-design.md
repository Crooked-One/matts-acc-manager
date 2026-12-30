# Connected Drivers shows who is really online: technical design

Status: **approved** by the user on 2026-12-25. Written against commit `5e69d7a` on 2026-12-25. Covers [#51](https://github.com/Crooked-One/matts-acc-manager/issues/51) only.

Specification: [connected-drivers-ux.md](connected-drivers-ux.md) at commit `9250384`, approved. "UX 5.1" means its section 5.1; UX-1 to UX-18 and R1 to R13 are its requirements and its list of what must not change. Test plan: `connected-drivers-test-plan.md`, written after approval.

Reviewed: 2026-12-26, trimmed. Sections keep their numbers. The code, the behaviours B1 to B21 (6.2) that the tests name and the other sections are in git: `git show 7d54d59:docs/connected-drivers-design.md`.

## 1. Summary

The app reads the output of the game container through the Docker socket it already uses, and builds the list of drivers from the server's own reports. While the Dashboard is on screen, the page asks for the list every 5 seconds. The panel, Clients Online and the two status lines are drawn from that one answer, so they cannot contradict each other.

**How the app knows that `--tty` is missing (UX-6):** Docker says so. `Config.Tty` is part of the container details that the app already requests for the status line. It is looked at on every update, so the setup text goes by itself.

**What never happens:** the entry list decides who is listed; the app changes or restarts the game container by itself; names or Steam IDs are written to a file or a log; an update leaves the page.

**Out of scope:** UX section 11.

## 2. Decisions

All by design. The user's decisions are in the UX document.

| Topic | Decision | Alternative, and why not |
| --- | --- | --- |
| Source | The container's output, only with a TTY | `server.log`: minutes late, tested on the real server |
| How it is read | A short request for the last 500 lines at each update, continued from the newest line already read | **One connection that stays open** (`follow`): a little sooner and less work per update, but it must be started, stopped, noticed when dead and renewed after restarts. **`since` = the last time read:** Docker then reads its file from the start each time, and lines are lost when the clock is set back |
| First reading | Everything since the container started, once | Only the end: drivers who joined hours ago would be missing (UX-3) |
| When nobody looks | Nothing is read | Reading all the time would keep names through a deleted log, at a cost for everybody |
| Where a name ends | At the last fitting place among the lines that arrived within 1 second (4.3) | The first fitting place, or one line at a time: a name with a line break, or one that contains the ID, could then forge reports |
| What counts as a report | Only a row that begins with the console's mark for a new line (4.3) | The text alone: a line break in a chat text, or in a name that is printed again, makes a row that looks the same as a report. Ignoring reports that equal a part of somebody's name also hides the real ones, so that people who left stay listed |
| Rows that stay doubtful | A leave counts if the server's next number is lower than the known joins and leaves explain; a number counts if it is the one they lead to | Always believing them lets a name remove others; never believing them keeps people who left |
| Route | A new one, `/api/live/drivers`, with the container's status in it | In `/api/live`: a slow Docker would hold up the whole Dashboard (R6) |
| Steam IDs | Not sent to the page | They are not shown (Q3), so nothing needs them |
| Time limits | Docker 8 s, the app's answer 9 s, the page 12 s | The 15 s of the status route: the page would say "ACC Manager does not answer" when it is Docker that does not |
| Age of an answer | Counted from its arrival. One that comes more than 12 s after its request is dropped, and the page asks again | Counting from the request: an answer that takes 8 s would leave only 7 s for the next one, and a slow Docker would make the list flicker. Without the 12 s, an answer that waited while the computer slept would show an old list as new (UX-9) |
| 401 in an update that no click asked for | `api(path, { stay: true })` only fails. Also for auto-refresh | Leaving `api()` as it is: with auto-refresh ticked, the page would still jump and lose unsaved changes (UX-14) |
| `clients_online` in `/api/live` and `/api/live/log` | Stays, not used by the page any more | Removing it: could break scripts, gains nothing |
| Unraid template | Three descriptions change. No version, no entry under Changes | Leaving it: it says the socket is for the buttons only, and somebody who leaves it out would not know what is missing |

## 3. What the systems do

Read on 2026-12-25, in the source where the documentation is silent.

| Fact | Source |
| --- | --- |
| `GET /containers/{id}/json` has `Config.Tty` ("Attach standard streams to a TTY"), `Id`, `State.Status` and `State.StartedAt` ("when this container was last started") | [Docker API 1.47](https://docs.docker.com/reference/api/engine/version/v1.47/) |
| `GET /containers/{id}/logs`: with a TTY the stream is raw, without one it is multiplexed with 8-byte headers. `since` is documented in whole seconds, `tail` as a number of lines or `all` | The same, `ContainerLogs` and `ContainerAttach` |
| `timestamps` puts the time and a space before **each row that ends in a line feed**. A line that the console cuts is several rows, each with its own time, microseconds apart | [moby 27.5.1, `write_log_stream.go`](https://github.com/moby/moby/blob/v27.5.1/api/server/httputils/write_log_stream.go), [`copier.go`](https://github.com/moby/moby/blob/v27.5.1/daemon/logger/copier.go) |
| `tail` searches backwards from the end. `since` alone reads from the beginning, and stops filtering at the first line that is new enough | [`logfile.go`](https://github.com/moby/moby/blob/v27.5.1/daemon/logger/loggerutils/logfile.go) |
| After a restart the old output is still there, before the new one. A container that is created again has a new ID and no old output | `StartedAt` and `Id` above; the log belongs to the container |
| Docker keeps all output by default. With `max-size`, `max-file` is 1 unless set, and then the only file is emptied when it is full | [json-file driver](https://docs.docker.com/engine/logging/drivers/json-file/), `rotate()` in `logfile.go` |
| A log driver that cannot be read gives HTTP 501. An error after the answer has begun comes as a line "Error grabbing logs: …" | [`logger.go`](https://github.com/moby/moby/blob/v27.5.1/daemon/logger/logger.go), `write_log_stream.go` |
| WINE's console is 80 wide if the TTY has no size. A line that is too long goes on in the next row after a real line break, also within a word | [WINE 9.0, `conhost.c`](https://github.com/wine-mirror/wine/blob/wine-9.0/programs/conhost/conhost.c): `wmain`, `write_char`, `set_tty_cursor`; the same in 10.0. **Real output** |
| Each time the game prints something, the console first hides the cursor (`ESC[?25l`) and afterwards shows it (`ESC[?25h`, at the end of the row, at the beginning of the next one or in a row of its own). So `ESC[?25l`, alone or after `ESC[?25h`, begins every line. **Rows in the middle of a line do not have it**, whether they come from the cut or from a line break in the text | `update_output`, `tty_sync`. **Real output:** each of the 31 lines in it that went through the console begins so, and none of the 3 rows that go on |
| Instead of 4 or more spaces at the end of a row it sends `ESC[K` | `update_output`. **Real output** |
| Rows end in `\r\r\n`, and in `\r\n` if they did not go through the console | **Real output** |
| WINE's own messages do not go through the console. They have no codes, are not cut, can be longer than 80, and stand directly before "Server starting with version" | **Real output** |
| Codes in a name (`ESC`) are passed on as they are. A carriage return writes over the beginning of the row | `update_output`, `write_console` |
| A line of **exactly** 80 characters is followed directly by the next line, without an empty row | `write_console` |
| A name can contain a line break, and then the server prints one | [accweb#270](https://github.com/assetto-corsa-web/accweb/issues/270) |
| Names are printed again in chat lines, `CHAT <name>: <text>` | [accweb's log parser](https://github.com/assetto-corsa-web/accweb/blob/master/internal/pkg/server_manager/events/logparser/logparser.go) |

"Real output" is a part of the output of a real server (version 256), from the start to the middle of a join: [game_output.txt](qa_fixtures/game_output.txt), with invented names and IDs. Later the same server also showed the rows of "Sent handshake response", "Removing dead connection" and "client(s) online"; they are in `test_online.py` (`REAL_ROWS`). The time stamps of the rows of one line are less than 1 ms apart in it.

**Where sources disagree:** the API reference says that reading the output works only with the `json-file` and `journald` drivers. [Docker's page on dual logging](https://docs.docker.com/engine/logging/dual-logging/) says that others work too, through a copy that Docker keeps. The design does not depend on it: it tries, and any refusal is state 7.

**Not known:** which WINE version the container has. The raw rows of chat, of "Recognized reconnect" and of "Tcp message count"; only their text has been seen. The lines of a refused connection, a reconnect and a driver swap (7).

## 4. Backend

### 4.1 The answer

`GET /api/live/drivers`, only with a session (the middleware covers every `/api/` path). Always 200 with a session.

```json
{"state": "online", "docker": {"ok": true, "container": "…", "status": "running", "running": true},
 "clients": 2, "drivers": [{"name": "Jane Doe", "raceNumber": 64, "carModel": 36}]}
```

| `state` | When, in this order | State in UX 5.1 |
| --- | --- | --- |
| `unreachable` | Docker gave no container details. The reason is in `docker.error` | 4 |
| `stopped` | The status is any word but `running`, so also `paused` and `restarting` | 5 |
| `no-tty` | `Config.Tty` is not `true` | 6 |
| `unreadable` | The output cannot be read, or its beginning is gone and nothing in it gives the number. The reason goes to the container log, once and not at every update | 7 |
| `checking` | The reading takes more than 9 seconds. It goes on, and the next request joins it | 1 |
| `online` | Otherwise | 8, 9 |

- `docker` is what `/api/docker/status` answers. `clients` and `drivers` are only in `online`. `clients` is never less than the number of drivers; the page shows the difference as connections without a name.
- `name` is cleaned: line breaks and invisible characters are spaces, and it can be empty. `raceNumber` can be `null`.
- The container details also hold the container's environment. They must not leave the app.
- States 2 and 3 are found by the page.

### 4.2 Reading the output

- **The run** is the container's ID and `StartedAt`. When either changes, the app forgets everything and reads all output since the start. Output of the run before is skipped (UX-4). "Server starting with version" also empties the list, for a game that starts again inside its container.
- **After that** it asks for the last 500 lines, finds the newest line it knows and goes on from there. If that line is not among them, it asks for 20,000, then for everything again.
- **When Docker has deleted the old output,** the list survives if the last reading was at most 30 seconds ago. If the server then counts fewer clients than there are names, somebody left unnoticed: all names go, and the connections stay in the number. After a longer pause, or a restart of ACC Manager, only drivers who join later have names, as UX-3 allows. The number then comes from the next "client(s) online", or until then from the frequent "Tcp message count (n clients)".
- **No start line yet:** if there is no output, or it begins within 2 minutes of the container's start, the server is starting and the number is 0.
- **Work:** with invented output, a first reading of 100,000 lines took 0.3 s and of a million 3 s, without holding up other requests. It is processed as it arrives and not kept. What has been read is noted line by line, so an error in the middle makes nothing count twice. An update after that moved about 45 KB from Docker and took about 10 ms. Browsers that ask at the same moment share one reading.

### 4.3 From lines to drivers

A driver is listed at "Sent handshake response", with the name and model of "New connection request" and the race number of "Creating new car connection" or "Recognized reconnect". They go at "Removing dead connection", at 0 clients, when their connection number is used again, or when the same Steam ID joins again.

**The name.** Before the name, the server prints "Located entryListId … for connection 0 S…", which has the ID. From there on, the rows of one second are held back. The name ends at the last " S… on car model n" with that ID that ends a row. Everything before it belongs to the name, whatever it looks like. This also puts names and IDs back together that were cut. If the output ends within that second, the app reads once more after 0.3 s, so that half a line is never taken for a whole one.

**Other lines.** All reports that count are shorter than 80 characters and stand at the beginning of a row. How far a row is trusted depends on the mark of the console for a new line (3):

| Row | Trusted |
| --- | --- |
| With the mark | Yes. Exceptions, which are doubtful: it follows a full row, or it equals a report in the name of somebody who is connected **and** that copy can have the mark too. That needs a carriage return or codes in the name, or a copy that follows a full row. "Sent handshake response" and the line with the race number are never doubtful |
| Without the mark | No. It is the rest of a line that was cut, or follows a line break in a name or in a chat text. All reports of the real server that have been seen have the mark (7) |
| As long as no row had a mark | By the text alone: yes, unless it follows a full row or equals a report in such a name. Then it is doubtful |

- **A full row** has room for nothing more: 80 characters, counting codes that can come from a name. A row with **more** text than 80 is one of WINE's own messages. It is complete, and the next row begins a new line.
- **A doubtful leave** is remembered until the next number. It counts if more connections are missing than were reported for certain, so also while somebody without a name is online.
- **A handshake and a race number** with the mark always count. A false one cannot remove or change anybody in the list: a handshake only lists somebody who is connected and has sent their name, and the real line with the number follows directly before it. Doubting them would let a driver hide the next one who joins, with that driver's exact line in their own name and no control characters.
- **A doubtful number** counts if it is what the last number, the new connections and the certain leaves lead to. Any other doubtful report is ignored.

**What remains possible:**

- Somebody with a carriage return or codes in their name can keep one other driver, whose exact leave line is in that name, listed until the next number that is certain. The list then settles by itself.
- If the carriage return or the codes also damage the end of the line, so that the ID and the car are not found, the parts of that name count as reports. They can then remove others from the list.
- A chat **text** with a carriage return or codes can put the mark before a false report, and nothing tells it from a real one. A line break alone cannot. Whether the game lets any of these into a chat text is not known.
- Somebody whose name has at least 160 characters can hide the next driver who joins, if it holds the exact "Located entryListId" line of that driver, with their Steam ID, and the beginning of their "New connection request", both where the console cuts the row.
- If Docker has deleted the beginning of the output, rows before the first mark are judged by their text alone.
- With codes in the name they can hide their own row. They are then a connection without a name.
- In an output without marks, which WINE's console does not make, a real leave **and** its number that both stand in a name are missed until the next certain number, and codes in a name can remove somebody else's row or keep the list from changing.

**Traps:**

- The mark is looked for in the row as it came, before the codes are taken out.
- The patterns have no `$` at the end: a copy of a name in chat is followed by more text, and must still equal what was found in the name.
- The Docker lines have no "1000: " in front, unlike `server.log`. A pattern for one does not fit the other.
- `aiter_bytes()` can cut a line, or a character, anywhere. Lines are split as bytes and decoded afterwards.
- A task belongs to the event loop it was made in. Test clients make a new loop for each request, hence the check in `look()`.
- The text of an unexpected error can contain a name. Only its type is logged.
- A name that contains another player's ID, or a whole false join, must be tested with the real end of the line after it.

## 5. Frontend

### 5.1 What is shown when

`whoNow()` takes the first that applies:

| # | Situation | Shown |
| --- | --- | --- |
| 1 | The browser tab is hidden | Checking. Nobody sees it, and so no old list can flash up on return. The setup steps stay |
| 2 | The last answer was 401 | Signed out, at once |
| 3 | A **good** answer (`online`, `stopped`, `no-tty`) that is less than 15 s old | That answer |
| 4 | A later answer that is not good, or none | Its state: `unreachable`, `unreadable`, `checking` or no answer |
| 5 | On screen for less than 15 s | Checking |
| 6 | Otherwise | No answer |

- `whoTick()` runs every second. While the Dashboard is on screen it asks if the last request is 5 s old, and removes an answer that has become too old. A request without an answer is given up after 12 s, and an answer that comes later than that is dropped, for example after the computer has slept.
- `resumeWho()` runs when the Dashboard or the browser tab comes back. It drops what is older than 15 s, draws before the browser does, and asks at once.
- **The setup text is the exception on return:** it stays until the first answer, also after more than 15 s. It holds no list and no number, and somebody who comes back from Unraid must find the steps open and where they were (UX 5.3). UX 5.1 would show "Checking" for a moment.
- `loadDockerStatus()` keeps its name and its callers. On the Dashboard it only asks for a new common answer. On other tabs it works as today.

### 5.2 Drawing

- Each part is drawn only when what it shows has changed, so marked text stays marked and the steps stay open.
- Clients Online is one element that lives as long as the page. `loadDashboard()` puts it between the other cards, so auto-refresh cannot show another number. When `/api/live` fails, it stays beside the error.
- If the focus is on Show Setup Steps or Sign In and the button goes, the heading gets the focus, without scrolling.
- The line about connections is not part of the list, so a screen reader counts only drivers.
- A paused or restarting container has a red dot and "Server Stopped" in the sidebar, on every tab. Before #51 it said "server running", next to "paused".

The texts are those of [settings-not-live-ux.md](settings-not-live-ux.md) 6.1, in title case since #36 and #52.

| Status lines | Game container | Sidebar |
| --- | --- | --- |
| Docker answered, or gave a reason | As today | As today |
| Checking | Checking… | Checking… |
| No answer, with an error | ⚠ and the error, as today | Status Unavailable |
| Signed out, or no answer and no error | Status Unknown | Status Unknown |

**Traps:**

- `api()` without `stay` must still lead to the sign-in page, for every click (R11) and for the requests while the page opens.
- `document.hidden` is still false when a tab of the app is left. `dashboardShown()` checks both.
- `Date.now()` and not `performance.now()`: the latter can stand still while a computer sleeps.

## 7. For the final check on the real server (UX-18)

**Confirmed on the real server**, with one driver who joined and left: "client(s) online", "Sent handshake response" and "Removing dead connection" begin with `^[[?25l` and end with `^[[?25h^M^M`, as in the fake. The number comes before the handshake at a join, and after "Removing" at a leave. In the sample, all other reports the app reads have the mark too, except the two that are not in it: "Recognized reconnect" and "Tcp message count".

**Still open.** Only the real server can show:

1. The raw rows of a chat line: `docker logs --timestamps --tail 200 <game container> | cat -v`. It should have `^[[?25l` only at its beginning. Names and IDs must be masked before any of it is kept or posted.
2. One driver joins and leaves; the panel shows both within 10 seconds.
3. A restart from the app while the driver is on the server: not running, then nobody.
4. That a leave after a broken connection ends in "Removing dead connection" and a new count.
5. With two people: a reconnect and a driver swap. The panel must list each person once. "Recognized reconnect" should begin with `^[[?25l`; without it, the driver is listed without a race number.
6. What a refused connection prints, with a wrong password.
7. That ACC Manager, restarted while a driver is online, lists that driver again.

If the console has another width than 80, for example because somebody attached a terminal to the container, long names can be missing. Their connections are then in the line about connections. Nothing false is shown.

## 9. Existing issues nearby

Not fixed here.

- `/api/live` reads all of `server.log` several times per request (`LiveStore.log_tail()`), which gets slower as the file grows.
- The sidebar status is not updated on other tabs (#48), Track and Server show the old run after a restart (#68), and the manager log is not updated (#30).
- The apply dialog takes a paused container as running (`presets.js`).
