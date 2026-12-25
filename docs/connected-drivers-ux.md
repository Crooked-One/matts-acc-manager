# Connected Drivers shows who is really online: user experience

Status: **approved** by the user on 2026-12-25, with option a) for Q1 to Q4 and the addition to the README in 5.5. Written against commit `5e69d7a`. Covers [#51](https://github.com/Crooked-One/matts-acc-manager/issues/51) only.

**In short:** the panel lists the people who are on the server now, with name, race number and car, and keeps itself up to date. This needs one setting on the game container, `--tty`, added once. Until it is there, the panel says so and shows the steps. When the app cannot know who is online, it says that instead of showing something old.

**Sections 1 to 4 are for the decision** and take about five minutes. The rest is reference for the technical design and the tests. This document does not choose how it is built, and it is written with the recommended answers in section 4, which the user accepted.

## 1. The problem

The panel is called Connected drivers, but it lists the rows of the entry list, which says who has a reserved place. It never looks at who is there.

**Seen on the test copy:**

| What was true | What the Dashboard showed |
| --- | --- |
| Nobody online, one blank row in the entry list | "Unnamed driver, Bronze", next to "0 client(s) online per server log" |
| Jane Doe online, the same entry list | Still "Unnamed driver, Bronze". Jane Doe only appeared in the raw server log |

**When it happens.** Always. With an empty entry list the panel names nobody, whoever is online.

**The number is wrong too.** On a real server the log file came minutes late. A driver who joined was missing for about a minute and a half. After that driver had left, Clients Online still said 1 for as long as we watched, about two minutes. An admin who checks whether the server is empty before a restart gets the wrong answer.

**What the test showed.** With `--tty` on the game container, a join appeared in the container's output during the visit, and a leave immediately. Without it, the output seemed to be held back as well. The setting has to be added to the game container once, by the user.

**The promise:**

- Everyone in the list is on the server, as far as the server itself knows. A join or leave shows within 10 seconds after the server reports it, without reloading the page.
- The list and Clients Online never contradict each other.
- If the app does not know, it says so. It never shows an old list or number as current.

**What it cannot promise:**

- Someone whose connection breaks stays listed until the server notices.
- If the game crashes but its container keeps running, the app cannot see that. The old list stays until the game starts again.
- `--tty` was tested with one game container image. Another image could still hold its output back, and the app could not tell.

## 2. Today and in future

| Situation | Today | In future |
| --- | --- | --- |
| **Nobody online** | The entry list, as if connected | "Nobody is on the server." |
| **A driver joins, page open** | Nothing changes until a reload | The driver appears by name |
| **The driver leaves** | Nothing changes | The row goes |
| **You come back to the Dashboard**, from another tab of the app or of the browser | What was there before | "Checking who is online…" for a moment, then the current list |
| **You stop the server** | The entry list stays | "The server is not running." |
| **You restart it** | The entry list stays | Not running, then nobody. No one from before the restart |
| **ACC Manager restarts during a race** | The entry list | Everyone who is online is listed again, also those who joined before |
| **`--tty` is missing** | The entry list and a late number | No names and no number, but why, and a button with the steps |
| **Docker is not connected** | The entry list and a late number | "The app cannot tell who is online", with the reason |

## 3. What the user sees

All states are in the mock-up, at desktop and phone width.

### 3.1 Drivers online

```
CLIENTS ONLINE
4
live

+------------------------------------------------------------+
| CONNECTED DRIVERS                                          |
| Jane Doe        (#64)  (Ferrari 296 GT3)                   |
| Sam Sample      (#5)   (Car model 99)                      |
| Unnamed driver  (#118) (BMW M4 GT3)                        |
| 1 more connection without a driver name                    |
+------------------------------------------------------------+
```

- One row for each driver, in the order they joined, so rows do not jump about.
- The last line explains a difference from Clients Online. While somebody joins, the server counts the connection before it gives a name. Usually the line is gone at the next update.
- "0 client(s) online per server log" beside the heading goes. The number is in one place, on the card.
- The category (Bronze to Platinum) and "admin" go (question 2).

### 3.2 The setting is missing

```
CLIENTS ONLINE
—
setup needed, see Connected drivers

+------------------------------------------------------------+
| CONNECTED DRIVERS                                          |
| The app cannot show who is online yet. The game server     |
| reports joins and leaves minutes late until its container  |
| gets one extra setting.                                    |
| [ Show Setup Steps ]                                       |
+------------------------------------------------------------+
```

The button opens the steps below it, in the panel, for Unraid, Docker Compose, `docker run` and other tools. It becomes **Hide Setup Steps**. On Unraid it is: edit the game container, switch on Advanced View, add `--tty` to Extra Parameters, Apply. Above the steps stands "⚠ Do this while nobody is racing. It disconnects everyone who is on the server." The full text is in 5.6.

### 3.3 The app does not know, or the server is off

| When | Panel | Clients Online |
| --- | --- | --- |
| Server stopped, crashed, paused or being restarted by Docker | The server is not running. | **0** · server not running |
| Docker not connected, not answering, or the container not found | The app cannot tell who is online, because it cannot reach the game container. The reason is under Game container above. | **—** · unknown |

### 3.4 The rest of the Dashboard

- The status line under Game container and the one in the sidebar update together with the panel, so that one does not say "running" while the other says "not running".
- Recent activity and Server log still come from the late file. Beside each heading stands "can be minutes behind", because they can now visibly disagree with the panel.
- The auto-refresh tick box stays as it is, for the rest of the Dashboard. The panel does not need it.

## 4. Questions

**Q1. What does the panel show while `--tty` is missing?**

- **a) No names and no number, but the reason and the steps (recommended).** Everything shown is true. Until the setting is added, those users lose the number, which could be minutes or, on a quiet server, much longer out of date.
- b) What the late file has, marked "can be minutes behind", with the steps below. It gives some idea without setup. But a driver who left can stay listed until the next one joins, and many will never read the note.

**Q2. Do category and admin stay in the panel?** The server's reports have neither. They could only come from the entry list, for drivers whose Steam ID is in it.

- **a) No (recommended).** The panel says who is online, the Entry List tab says who is what. On a server without an entry list nothing is lost.
- b) Yes, for drivers in the entry list. Useful for leagues. But it can show the wrong thing after the entry list was edited and the server not yet restarted, and most drivers on an open server have none.

**Q3. Are Steam IDs shown?**

- **a) No (recommended).** Today they show only for an entry without a name. They would make every row longer, and end up in screenshots.
- b) A small Copy Steam ID button on each row. Handy for adding someone to the entry list. It can be added later without changing anything else.

**Q4. How far does this change go on the rest of the Dashboard?**

- **a) As in 3.4 (recommended).** The two status lines follow the panel, and two short notes explain the difference. A small part of [#48](https://github.com/Crooked-One/matts-acc-manager/issues/48) (sidebar status) is solved on the way, only while the Dashboard is open.
- b) Only the panel and Clients Online. The change is smaller, but "running" can stand above "The server is not running", and the log can show a driver leaving minutes after the panel did.

---

# Reference

## 5. Texts and states

### 5.1 All states

The first state in this order that applies is shown.

| # | State | Panel | Clients Online, value · line below |
| --- | --- | --- | --- |
| 1 | Page just opened, or back after more than 15 seconds, until the first answer | Checking who is online… | … · checking |
| 2 | Signed out while the page was open | You are signed out. Sign in again and this page carries on, with your unsaved changes. **[Sign In]** | — · unknown |
| 3 | The page gets no answer from the app | ACC Manager does not answer, so this page cannot tell who is online. Trying again… | — · unknown |
| 4 | Docker not reachable, or container not found | As in 3.3 | — · unknown |
| 5 | Container not running | The server is not running. | 0 · server not running |
| 6 | `--tty` missing | As in 3.2 and 5.6 | — · setup needed, see Connected drivers |
| 7 | Docker works, but the container's output cannot be read | The app cannot tell who is online, because it cannot read the game container's output. The reason is in the container log of ACC Manager. | — · unknown |
| 8 | Nobody online | Nobody is on the server. | 0 · live |
| 9 | Drivers online | One row each, then the line about connections, if any | number · live |

- A server that is starting is in state 8. Nobody can be on it yet, so that is true.
- State 5 covers every status of the container except running, also when Docker counts a paused or restarting container as running. The exact word is under Game container, as today.
- **One missed update changes nothing.** Only when there was no good answer for 15 seconds does the list give way to state 3, 4 or 7. When answers come again, the list returns by itself.
- While signed out, the Game container line says "status unknown", as the sidebar does today when Docker cannot be reached. It is the one new text there.
- Sign In opens the sign-in page in a new browser tab. Today a request without a valid session sends the whole page to the sign-in. If that happened by itself while the Dashboard is open, unsaved changes in other tabs would be lost without a click.

### 5.2 One row

| Part | Rule |
| --- | --- |
| Name | As the server reports it. It can differ from the name in the entry list |
| Long name | Shown in full, on several lines if needed |
| Unreadable name, such as "?? ????" | Shown as reported |
| Line breaks and other invisible characters in a name | Shown as a space. Nothing in a name can change the page |
| No name, or only spaces | Unnamed driver |
| Two drivers with the same name | Two rows |
| Race number | "#64". Left out if there is none or it is 0, as today |
| Car | The name from the app's car list |
| A car the app does not know | "Car model 99". Today "Car 99 (Custom Value)", which is for forms |
| No car reported | No car chip. Never "Any (driver chooses)" |

The line about connections, exactly: "1 more connection without a driver name", "2 more connections without a driver name". If no driver is listed: "1 connection without a driver name", "2 connections without a driver name". A refused connection shows here for a moment and never as a driver.

If the app knows more drivers than the server counts, for example between two reports, the next update must settle it. At a count of 0 nobody is listed.

**Reconnect.** The same person is never listed twice. If the server still counts the old connection, it is in the line about connections.

**Shared car (driver swap).** Each row is a person who is connected, not necessarily the one at the wheel. How a swap looks in the reports is not known, so the panel promises nothing about who is driving.

### 5.3 Updating

- The panel, Clients Online and the two status lines update by themselves while the Dashboard is on screen. In another tab of the app, or with the browser tab in the background, they pause. On return they update at once.
- After Start, Stop or Restart in the app, or in Unraid, they follow within 10 seconds.
- An update that changes nothing is not noticeable: no flicker, no scrolling, a marked text stays marked. Open setup steps stay open until the setting is found or the user closes them.
- If auto-refresh is ticked, the whole Dashboard is loaded again every 5 seconds, as today. The panel and the card show the same as without it.

### 5.4 Focus, keyboard, screen reader and phone

- An update never moves the focus. The exception: if the button that has it disappears, the focus goes to the heading of the panel.
- Show Setup Steps and Sign In work with Tab, Enter and Space. The first tells a screen reader whether the steps are open.
- The drivers are a list, so a screen reader says how many there are. Joins and leaves are not read out, because on a full server that would never stop.
- No state is told by colour alone.
- At 760px and below the two buttons are at least 44px high. At 320px nothing scrolls sideways, also with a long name without spaces.

### 5.5 README

- "Live monitoring" says that names and the number come from the game container through Docker, and need `--tty`.
- **The setup is part of installing, not only of troubleshooting** (asked for by the user). "First steps after installing" gets a step for it with all the steps of 5.6, for Unraid, Docker Compose, `docker run` and other tools, in the same words as the app, including the warning that it disconnects everyone. "Requirements" and the parts about installing on Unraid and on other Docker hosts point to it.
- It says clearly that the setting belongs to the **game server's** container, not to the container of ACC Manager, and why it is needed.
- The Docker socket is still optional. The README says what is missing without it: the buttons, and who is online.
- "Troubleshooting" gets an entry for "The app cannot show who is online yet".

### 5.6 The setup steps

> ⚠ Do this while nobody is racing. It disconnects everyone who is on the server.
>
> **Unraid**
> 1. On the Docker tab, click the icon of the game container and choose Edit.
> 2. Switch on Advanced View at the top right.
> 3. In Extra Parameters, add `--tty`. Keep what is already there, with a space in between.
> 4. Click Apply.
>
> **Docker Compose**
> 1. Add `tty: true` to the service of the game server.
> 2. Run `docker compose up -d`.
>
> **docker run**
> 1. Remove the game container. The folder it shares with this app stays.
> 2. Create it again with the same command plus `--tty`.
>
> **Another tool**
> Switch on the container option called TTY, then let the tool create the container again.
>
> Restart Server in this app is not enough, because a restart keeps the old container settings. Once the game server runs with the new setting, this panel shows the drivers by itself.

## 6. Every place that shows drivers, the number or the server's state

| Place | Behaviour |
| --- | --- |
| Connected drivers, Clients Online | Section 5 |
| Game container line, sidebar status (phone: at the top) | Same texts as today, and "status unknown" while signed out. Updated with the panel while the Dashboard is open. On other tabs as today, which is #48 |
| Track, Server, Results Collected | Left alone. That they show the old run after a restart is [#68](https://github.com/Crooked-One/matts-acc-manager/issues/68) |
| Recent activity, with its join and leave entries, and Server log | Same content, still late. Only the note "can be minutes behind" is new. Its times ("12s ago") count from the last line in the file, as today |
| Manager log | Left alone. It does not record drivers. That it is not updated is [#30](https://github.com/Crooked-One/matts-acc-manager/issues/30) |
| auto-refresh | Same label, place, 5 seconds, off by default |
| Entry List tab | Left alone. It stays the place for reserved places, category and admin |
| Results | Left alone |
| The question before a restart when applying a preset | Left alone. Saying how many are online there would be a feature of its own |

## 7. What must not change

| # | What | Source |
| --- | --- | --- |
| R1 | Track, Server and Results Collected show the same values as today | `loadDashboard()` in `app.js` |
| R2 | Recent activity, health chips, Server log and Recent results show the same content. Only the notes are new | `renderActivity()`, `loadDashboard()`; `test_live.py` |
| R3 | Start, Stop, Restart and Restart Server do and say the same | Click handler in `app.js`; `docker_ctl.py` |
| R4 | The texts for each Docker problem under Game container and in the sidebar stay. Only "status unknown" while signed out is new (5.1) | `loadDockerStatus()`; `docker_ctl.py` |
| R5 | The app works without the Docker socket. Everything except who is online is there | `README.md`; `docker_ctl.py` |
| R6 | A slow or dead Docker does not hold up the rest of the Dashboard | `loadDashboard()` does not wait for the Docker status |
| R7 | auto-refresh works as today when ticked | `#log-auto` in `app.js` |
| R8 | Text from the server is never treated as part of the page | `el()`; `CLAUDE.md` |
| R9 | A car that is not in the list is shown, not left out. Its text changes to "Car model 99" here, and stays in the forms | `track-car-lists-design.md`; its test plan has checks of this panel that need correcting |
| R10 | Everything about drivers needs a sign-in | Login middleware in `main.py`; `test_live.py` |
| R11 | A click that needs a sign-in still leads to the sign-in page | `api()` in `app.js` |
| R12 | The app never changes the game container's settings and never restarts it by itself | Today it only starts, stops and restarts, on a click |
| R13 | The app writes no names or Steam IDs of connected drivers to its own files or logs | It writes none today |

## 8. Approaches

| | What the user gets | What it costs the user | |
| --- | --- | --- | --- |
| **A. Live list, one-time setup** | Who is online, within seconds | One setting on the game container, and one disconnect of everyone. Docker must be connected | **Recommended** |
| B. List from the log file | Names without any setup | Minutes late, and people who left can stay listed for a long time. Useless before a restart | No |
| C. A, and B until the setting is there | Something for everyone | Two kinds of list that look alike, one of them not to be trusted | Possible, Q1 b) |
| D. Only hide the entry list when nobody is online | No more "Unnamed driver" on an empty server | Real drivers still missing, reserved places still shown as online | No |

## 9. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| Scope | Only #51. Not #30, not #68 | User |
| Without `--tty`; category and admin; Steam IDs; rest of the Dashboard | Q1 to Q4: a) for each | User |
| README | Has the same setup steps as the app, as part of installing (5.5) | User |
| Updating by itself, without a tick box | Yes. A list of who is online that has to be reloaded is out of date at once | UX |
| auto-refresh | Stays, for the rest of the page. Changing it belongs to #30 and #68 | UX |
| Number beside the heading | Removed. The card has it | UX |
| Label "Clients Online" | Stays. The server counts connections, not drivers | UX |
| Setup steps in the panel, not behind a link | They are there when they are needed, also without internet | UX |
| The app does not add `--tty` itself | It would have to delete the game container and create it again | UX |
| Order of the rows | By joining, not by name or number | UX |
| Signed out while watching | Said in the panel, no jump to the sign-in | UX |

## 10. Requirements for the technical design

| # | Requirement |
| --- | --- |
| UX-1 | The entry list never decides who is listed. With nobody online nobody is listed, whatever it holds |
| UX-2 | A driver who joins is listed with name, race number and car, with or without an entry list, and goes after leaving. Both within 10 seconds after the server reports it, without a reload |
| UX-3 | Everyone online is listed, however long ago they joined and however much was reported since, also after ACC Manager restarts. If the app can no longer find a name, the connection is in the line about connections |
| UX-4 | Nobody from before the last start of the server is listed, whether it was restarted from the app, in Docker or after a crash, also if the container was created again |
| UX-5 | Clients Online = rows + connections without a name, at every moment on screen, also with auto-refresh ticked |
| UX-6 | The app must be able to tell that the game container runs without `--tty`, and notice by itself when that changes. If it cannot be told, the design says so before anything is built |
| UX-7 | The app must be able to tell apart states 1 to 9 in 5.1, with those exact texts |
| UX-8 | After 15 seconds without a good answer no list and no number is shown. One missed update changes nothing |
| UX-9 | A list older than 15 seconds is never seen on return to the Dashboard or the browser tab, not even for a moment |
| UX-10 | Names are complete and correct although the output is cut at 80 characters, also if the cut falls on a space or inside the Steam ID. Rows as in 5.2 |
| UX-11 | A driver cannot add, rename or remove rows through their name |
| UX-12 | A refused connection is never listed as a driver. A person is never listed twice |
| UX-13 | Updates pause while the Dashboard is not on screen. They cause no flicker, scrolling, loss of focus or closing of the setup steps |
| UX-14 | An update that runs by itself never leaves the page or discards unsaved changes. After signing in in another browser tab, the page carries on |
| UX-15 | The Game container line and the sidebar status never contradict the panel while the Dashboard is on screen |
| UX-16 | Focus, keyboard, screen reader and phone as in 5.4 |
| UX-17 | README as in 5.5, with the same setup steps as the app shows. The wrong comment above `renderClients()` is corrected |
| UX-18 | Checked on a real server: one driver joins and leaves, and the server is restarted while the driver is on it. A driver swap and a reconnect too, if two people are available |

## 11. Out of scope

- **#30, #48 and #68**, except for what 3.4 says about the two status lines.
- **Making Recent activity and Server log live.** The same source could do it, as a change of its own.
- **Kicking or banning** from the panel, and a history of who was online.
- **An entry with nothing filled in** in the Entry List form. The panel is right either way.
- **Noticing that the game crashed inside a running container.**
