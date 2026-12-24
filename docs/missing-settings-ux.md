# Settings missing from a file: user experience

Status: approved by the user on 2026-12-23, with the recommended answer to all four questions. Written against commit `f0772af` on 2026-12-23. Covers [#73](https://github.com/Crooked-One/matts-acc-manager/issues/73).

**In short:** a setting that is missing from the file stays missing until the user chooses a value. Where the form would show a tick box, it shows a list with On, Off and "(not set)" instead, and says "(not set)". A complete file looks and works as today.

**To decide, read sections 1 to 4.** The rest is reference for the technical design and the test plan. This document does not choose how it is built.

## 1. The problem

When an on/off setting is missing from a config file, the form shows an empty tick box, as if it were off. Saving the tab then writes it as off, even if the user changed nothing or something else. The tab says "saved ✓".

**Seen in the browser on the test copy.** Race Rules, with a file that held only one setting: Refuelling Allowed and four others looked off. One click on Save wrote all five as off. In the same form Qualifying Standing, a list, said "(not set)" and was left out.

**What it can cost:** an unwanted Off for Register to Lobby takes a public server out of the in-game list. On a private server, refuelling can become forbidden. (Public servers ignore Race Rules and Assists, says the handbook.)

**When it happens.** Incomplete files are more common than expected:

1. **After an update from a version before v0.3.2.** Those versions wrote Lock Preparation Phase under a wrong name, which the app now ignores. So the setting is missing for everyone who had saved the Server tab.
2. **Files made by the game server itself.** The handbook says that it leaves some advanced settings out when they are at their default.
3. **Files from elsewhere:** written by hand, by another tool, for an older game version, or copied from the handbook, whose example lacks several settings.

A server whose files were all written by the current version has none of this.

**The promise:** Save never writes a setting that the user has not set, and the form never shows a missing setting as on or off.

**What cannot be repaired:** an Off that an earlier save wrote looks like one that the user chose. See question 4.

## 2. Today and in future

| Situation | Today | In future |
| --- | --- | --- |
| Refuelling Allowed is missing. You open Race Rules | Looks off | A list that says "(not set)", and a line above the form that explains it |
| You save without a change, or change something else | Written as off | Stays missing |
| You want it on, or off | Tick the box. For off, there is nothing to click: it looks off already | Choose On or Off, and save |
| You change your mind, before or after that save | Only by editing Advanced JSON | Choose "(not set)" again. After a save, save once more |
| You open the tab again later | A tick box | A tick box, because the file has the setting now |
| The file is complete | Tick boxes | No difference |

## 3. What changes on screen

```
Race Rules
[Form] [Advanced JSON]

“(not set)” means that this file does not have the setting, so the
game server decides what it uses. Saving leaves it out until you
choose a value.

Qualifying Standing (i)   Pit Window (s) (i)     Driver Stint (s) (i)
[Fastest lap        v]    [600             ]     [-1              ]

Refuelling Allowed (i)    +--------------------------------------+
[(not set)          v]    | [x] Refuelling Time Fixed (i)        |
 | On        |            +--------------------------------------+
 | Off       |              in the file: a tick box, as today
 | (not set) |
[Save]
```

- **The list** stands where the tick box would be, with the same label and the same hint. It looks like the other lists of the form. The options are "On", "Off" and "(not set)", in this order, as in Override Custom Car Model of the entry list.
- **The line** is grey and small, not yellow, because nothing is wrong. Exact text: “(not set)” means that this file does not have the setting, so the game server decides what it uses. Saving leaves it out until you choose a value.
- **The line appears** when a list of the form says "(not set)" as the tab loads. This includes lists that can say so today, such as Track and Car Group. It is not there for lists inside rows, where "(not set)" is common, such as a driver's nationality. It stays until the tab loads again, so nothing jumps while the user works.
- **After a save** the list stays a list until the tab is loaded again. So nothing moves, and "(not set)" can still be chosen.
- **A tick box never turns into a list by itself.** A setting that the file has can be removed in Advanced JSON, as today.
- **Empty text and number fields look as today.** An empty field does not claim a value. Only what is saved changes: a missing text setting stays missing instead of being written as empty.

"saved ✓", the toasts and all other texts stay the same.

**Mock-up:** `ux-mockup.html`, made with the app's own styles, shows each state at desktop and phone width. It is not in the repository; the lead has it.

## 4. Questions, all answered

The user accepted every recommendation: 1a, 2a, 3a and 4a.

| # | Question | Options | Recommendation |
| --- | --- | --- | --- |
| 1 | What does a missing on/off setting look like? | **a)** A list with On, Off, (not set). **b)** A tick box with a dash and the words "not set", and a Clear button once it is ticked | **a.** The form already says "(not set)" this way. The dash sits in a coloured box and looks like "on" at first sight. b keeps the tab looking more even |
| 2 | Is there a line above the form that explains "(not set)"? | **a)** Yes. **b)** No, the list speaks for itself | **a.** Without it, users can wonder whether they have to set something. It costs two lines, only in tabs that need it |
| 3 | For three on/off settings the handbook states a default: Ignore Premature Disconnects (on), Disable Autosteer (off), Force Entry List (off). Should they say so? | **a)** "(not set)" for all. **b)** "Default (On)" or "Default (Off)" for these three | **a for now.** The handbook does not say that the default is used when the setting is missing. A check on a real server can settle it, for these and most others, and "Default (…)" can follow. The cost: the user does not learn what the server does |
| 4 | Earlier versions may already have written an unwanted Off. Should the user be told? | **a)** A line in the release notes: check Register to Lobby, LAN Discovery, Refuelling Allowed, Dump Leaderboards, Short Formation Lap and Broadcast Driver Swaps. **b)** Nothing. **c)** A notice in the app | **a.** The app cannot tell which Off was meant, so c would also reach everyone who chose Off |

## 5. Approaches

| Approach | What it costs the user | Verdict |
| --- | --- | --- |
| **A. Stays missing, shown as a list with "(not set)"** | A few settings look different from the others until they are set. The form does not say what the server uses | **Recommended.** Right whatever the server's defaults are |
| B. Stays missing, shown as a tick box with a third state | A dash is easy to misread. A click cannot lead back to it, so it needs an extra button. No other field of the app works like this | Same promise, harder to read |
| C. The form fills in a default, and Save writes it (from the issue) | Looks tidy, but writes something nobody chose. Where the app's default differs from the server's, saving changes the race without a word, which is today's problem with other values | Not now. The defaults are not known (section 6) |

C has a second problem: the app's own starting values are no evidence. They have Disable Autosteer on, and the handbook states off as the default.

---

*Reference from here on.*

## 6. What sources say about defaults

Source: Kunos *ACC Server Admin Handbook* 1.10.2, [a hosting company's copy](https://cdn.g-portal.com/ServerAdminHandbook_v8.pdf), text read in full for the config files and entry lists. Web searches found hosting guides with example files, but no statement about missing settings.

**No source says what the server uses when a given on/off setting is missing.** The nearest is the handbook's remark (III.2) that the server, when it generates files, hides some advanced settings that are at their default. It does not name them. The example files in the handbook and the app's own starting values are not counted here as evidence.

| Setting | Default stated? |
| --- | --- |
| Ignore Premature Disconnects | Yes: on |
| Disable Autosteer | Yes: off |
| Force Entry List | Yes: off |
| Dump Leaderboards, Dump Entry List, Lock Race Settings, Broadcast Driver Swaps, Short Formation Lap, Auto Disqualify, Randomize Track When Empty | No |
| Lock Preparation Phase | No. The handbook does not mention the setting |
| Register to Lobby, LAN Discovery | No |
| The five on/off settings of Race Rules | No. Public servers ignore the file and use defaults that are not listed |
| The other seven on/off settings of Assists | No. Public servers ignore the file and allow everything |
| Join, Admin and Spectator Password, Central Entry List Path, Meta Data | No |
| Max Stability Control (a number, not affected) | Yes: 100 |
| Driver Stint, Max Total Driving Time (numbers, not affected) | Partly: if only one of the two is set, the server gives the other a safe high value |

**Not tested on a real server.** The app can already show what a running server reports about its own settings after a restart, except for Assists. So most of the "No" rows can be answered with one test when a server is free.

## 7. Focus, keyboard, screen reader and phone

- The list has the place of the tick box in the tab order. It works like every list: arrow keys and typing the first letters choose. The hint icon can be focused as today.
- Nothing takes the focus. After a save it is on Save, as today.
- A screen reader reads the label, the value and that it is a list: "Refuelling Allowed, (not set)". The explaining line belongs to each list that says "(not set)" on loading, so that a user who jumps from field to field hears it too.
- The state is always in words, never only in colour.
- The form has as many columns as fit, as today: two at 760px, one on a phone. The list is as wide as the other fields and its text is as large, so a phone does not zoom in. The line wraps. Nothing scrolls sideways at 320px.

## 8. Every place where it can come up

| Place | Behaviour |
| --- | --- |
| On/off settings in Server, Network, Race Rules and Assists | Section 3. Also Auto Disqualify, Randomize Track When Empty and Ignore Premature Disconnects, which today show an assumed value and write it |
| Race Weekend | Has no on/off settings. Meta Data stays missing when it was not filled in. Today it is written as empty |
| Force Entry List | Section 3. The list stands above the cars, and the line above it |
| Text fields | A missing one looks empty, as today, and stays missing. Typing something and emptying it again leaves it missing. A text that the file has and that the user empties is saved as empty, as today |
| Server Name missing | Refused by the save check, as today. The reason is now "is missing" instead of "must not be empty" |
| Number fields and existing lists | No change. A missing one is empty or "(not set)" and stays missing already |
| Rows: sessions, cars, drivers, Balance of Performance | Left alone. A missing setting in a row already stays missing until that field is changed. Some look off or 0; that was decided in [entry-list-settings-design.md](entry-list-settings-design.md) 3.3 |
| The list of cars or of Balance of Performance rows is missing from the file | Stays missing until a row is added. Today an empty list is written. "No entries yet" as today |
| The sessions are missing from the file | Left alone. The server needs sessions, so the tab already warns in yellow and offers one practice session, which the user sees before saving |
| `null` in the file | Counts as missing, so the list says "(not set)". A save removes the `null`, as it does today for lists and numbers |
| A wrong value, such as 2 or "yes", for an on/off setting | Left alone. An empty tick box, the yellow warning and the refused save, as today. The setting is not missing |
| `1` in Race Rules, which the server reads as off | Left alone. A tick box and the existing warning |
| The whole file is missing | Left alone. The tab shows the app's starting values, on and off alike, and Save creates the file with them. The user sees each value first. These values have every on/off setting, so there is no "(not set)" list for one |
| Repair mode | Left alone, there is only text. The form that opens after the repair follows section 3 |
| Advanced JSON | Shows the file as it is: a missing setting is not there. The explaining line belongs to the form and is not shown |
| From Form to Advanced JSON | On or Off appears in the text. "(not set)" does not. Without a change in the form the text stays as it is |
| From Advanced JSON to Form | A setting deleted in the text says "(not set)" in the form, and the line appears. One that was added shows as a tick box |
| Saving the form after deleting a setting in Advanced JSON | The existing question, now with the true answer: "Saving removes 1 setting from this file: registerToLobby. Save anyway?" Today it says "resets", and the setting is written as off |
| Choosing "(not set)" after On was saved | Removes the setting without that question, as emptying a number does today. The user has just chosen it |
| Check for unsaved changes | Choosing On or Off is an unsaved change. Going back to "(not set)" is none, if the file does not have the setting |
| The dialog about newer settings | No new texts. A setting that was missing appears as "On [new]", one that was removed as "Off → — [removed]". Missing settings that the user did not touch are in no group |
| Someone else adds the setting while your tab says "(not set)" | The dialog opens, as for any newer change. Save Unconflicted Changes keeps the newer value |
| Presets: Save Current Race Settings | Left alone. A setting that is missing from the file is missing from the preset |
| Presets: Preview | Left alone. A preset's value for a setting that the file lacks has the tag "new". A setting that only the preset lacks is not listed |
| Presets: Apply | Left alone. A setting that the preset lacks keeps its current value. So a preset saved from an incomplete file cannot bring back "missing". This matches "everything else stays as it is" in Preview |
| Presets saved after an unwanted Off | Left alone. They hold Off like a chosen one. Preview shows it before applying |
| Import and export | Left alone. Missing settings are neither added nor refused |
| A page that was open during the update | Works as before until it is reloaded |

## 9. What must not change

| # | Behaviour | Source |
| --- | --- | --- |
| R1 | A complete file: the same tick boxes, no line, and an untouched save keeps every setting | `renderFormEditor()` and `collectForm()`, `app.js` |
| R2 | A changed setting is saved in the right form for its file: Race Rules with true and false, the others with 1 and 0 | `collectForm()`; `true_false()` in `config_rules.py` (#66) |
| R3 | Lists say "(not set)" or "(Custom Value)" and never change a value by themselves | `track-car-lists-design.md` 1, `value-ranges-design.md` 2 |
| R4 | An emptied number removes the setting. Required ones are refused by name | `collectForm()`; `value-ranges-design.md`, `REQUIRED_KEYS` |
| R5 | An emptied text that the file has is saved as empty, for example to remove the join password | `collectForm()` |
| R6 | A value that a control cannot show stays as it is and is refused by name. Ticking and unticking repairs it | `keepsStored()`, `entry-list-settings-design.md` 3.3 |
| R7 | Settings that the form does not know are kept | `collectForm()`; `stale-save-ux.md` R8 |
| R8 | Rows keep what they hold. New rows write what they write today | `collectRow()`, `entry-list-settings-design.md` 3.3 |
| R9 | A missing file shows the starting values, and Save creates the file with them | `default_for()` in `config_store.py` |
| R10 | The old name of Lock Preparation Phase is dropped, and its value is not taken over | `without_old_names()` in `config_store.py` (#67) |
| R11 | Several saves in a row work, in both views, and afterwards both views show the same settings | `stale-save-ux.md` R2, R3 |
| R12 | Switching views carries changes over, and an unchanged view leaves the other as it is | `stale-save-ux.md` R4 |
| R13 | "Save anyway?" comes before settings deleted in Advanced JSON are removed | `stale-save-ux.md` R7 |
| R14 | The dialog about newer settings opens only if a save would undo something, and its groups hold only real changes | `stale-save-ux.md` UX-3, UX-6 |
| R15 | The question before applying a preset names only tabs with real unsaved changes | `apply-dialog-design.md` 5.1 |
| R16 | Preview, Apply, export and import treat missing settings as in section 8 | `togglePreview()`; `presets_apply()` in `main.py`; `preset_transfer.py` |
| R17 | The yellow warning, repair mode and Try Again | `config-validation-design.md` 5.3, `failed-load-test-plan.md` |
| R18 | Each save makes one backup and one line in the manager log, also when nothing was changed | `ConfigStore.write()`; `put_config()` in `main.py` |

Existing test plans may expect an untouched save to add settings, for example `forceEntryList: 0` or an empty `metaData`. The design has to find and update those checks.

## 10. Decisions

| Topic | Decision | Decided by |
| --- | --- | --- |
| Scope | All affected tabs, not only Race Rules | User |
| Title case for buttons and field labels | Yes. "(not set)" is a value and keeps the spelling it has today | User; UX for "(not set)" |
| A missing setting stays missing until the user changes it | Yes | User, on the lead's and UX's recommendation |
| Look, explaining line, stated defaults, release notes | 1a a list, 2a a line, 3a "(not set)" for all, 4a a line in the release notes | User |
| No assumed values for the three settings that have one today | They follow the same rule | UX. Two of the three have no stated default |
| Text and number fields look as today | An empty field claims nothing, and "not set" beside every empty password would raise questions | UX |
| The list stays after a save, until the tab loads again | Nothing jumps, and there is a way back | UX |
| A missing list of cars or rows stays missing | Same promise. Found while writing this | UX |
| Rows, sessions, missing files and presets | Left alone, for the reasons in section 8 | UX |

## 11. Requirements for the technical design

| # | Requirement |
| --- | --- |
| UX-1 | Saving a tab that the user has not changed adds no setting to the file and changes no value, in all seven tabs. Exceptions, as today: missing sessions, `null`, and values corrected to the right type |
| UX-2 | Changing one setting and saving adds or changes that setting only |
| UX-3 | The app must be able to tell, for each setting outside rows, whether the file has it, also after a save, after switching views and after Load Newer Settings |
| UX-4 | A missing on/off setting is shown as a list with On, Off and "(not set)", with "(not set)" chosen. It is never shown as a tick box |
| UX-5 | On and Off are saved in the form that the file needs (R2). "(not set)" leaves the setting out, also after it was saved as On or Off from the same tab |
| UX-6 | An on/off setting that the file has is shown as a tick box when the tab loads, also with a wrong value |
| UX-7 | The explaining line has the text and the rule of section 3 |
| UX-8 | A missing text setting stays missing while its field is empty. "Missing" means missing from the file as it was last loaded or saved |
| UX-9 | A list of cars or rows that is missing stays missing until a row is added |
| UX-10 | A setting deleted in Advanced JSON is "(not set)" or empty in the form, and saving the form does not write it. The question before that save says "removes", not "resets" |
| UX-11 | Settings that are missing and untouched never count as unsaved changes, and are never listed as the user's changes in the dialog about newer settings |
| UX-12 | Labels, hints and order of the settings come from the same place for the list and for the tick box, so that they cannot differ |
| UX-13 | Focus, keyboard, screen reader and phone behaviour are as in section 7. The new lists have their label as name for a screen reader |
| UX-14 | Everything in section 9 still holds |
| UX-15 | The README says that a save leaves settings out that are not in the file. The text for the release notes follows question 4 |

**Out of scope**, with the places where the experience touches them:

- What the server uses for each missing setting. It needs a test on a real server.
- Repairing settings that earlier saves wrote as off.
- The app's starting values for missing files. The Assists tab starts with Disable Autosteer on, although the handbook states off as the default.
- #72: the hint of Lock Race Settings. #38: clicking the text of a tick box, and labels of today's fields for screen readers. #29: hints that are cut off. #46: text settings that hold true or a number. #60.
- Removing a setting that the file has without using Advanced JSON.
