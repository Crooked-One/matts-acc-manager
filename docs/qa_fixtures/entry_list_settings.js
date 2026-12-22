/* Helpers for docs/entry-list-settings-test-plan.md. The checks put this file in front of
   their own code: cat docs/qa_fixtures/entry_list_settings.js - <<'JS' | node docs/qa_page.js */
const cards = () => document.querySelector("#entrylist-entries").children;
const driverRows = (card) => card.querySelectorAll("tbody tr");
const bopRows = () => document.querySelectorAll("#bop-table tbody tr");
const sessionRows = () => document.querySelectorAll("#sessions-table tbody tr");
/* A field of a card or row by its data-role, or null. */
const field = (node, role) => node?.querySelector(`[data-role="${role}"]`) ?? null;
/* What a field shows, as text or true/false. */
const see = (input) => (!input ? "no such field" : input.localName === "select" ? shown(input)
  : input.getAttribute("type") === "checkbox" ? input.checked : input.value);
const sees = (node, ...roles) => roles.map((r) => see(field(node, r)));
/* Set a field and send "input", as a browser does. Lists take a label, tick boxes true/false. */
function set(node, role, value) {
  const input = field(node, role);
  if (!input) return t(`set ${role}`, "a field", "no such field");
  if (input.localName === "select") pick(input, value);
  else if (input.getAttribute("type") === "checkbox") input.checked = value;
  else return edit(input, value);
  input.dispatchEvent({ type: "input", bubbles: true });
}
const addTo = (tab, text) => button(document.querySelector("#body-" + tab), text).click();
/* True if the row's warning triangle is shown. */
const warned = (row) => { const i = field(row, "noId"); return i ? !i.classList.contains("hidden") : "no triangle"; };
const text = (v) => JSON.stringify(v); // the order of keys counts too
/* Write a file, open its tab, change it with `act`, save. Returns the state, the dialog and the new file. */
async function pass(tab, value, act = () => {}) {
  setCfg(tab, value);
  await open(tab);
  await act();
  const state = await save(tab);
  return { state, said: dialog(), now: cfg(tab) };
}
const presetCard = (name) => document.querySelectorAll(".preset-card").find((c) => c.querySelector("strong").textContent === name);
/* Press a button of a preset's card and wait. */
async function press(name, what) {
  if (!presetCard(name)) return t(`${what} on ${name}`, "a preset card", "no such preset");
  button(presetCard(name), what).click();
  await settle();
}
/* Apply a preset without a restart: press Apply on its card, then "No, Apply Only" in the dialog. */
async function applyOnly(name) {
  await press(name, "Apply");
  const asked = document.querySelector("dialog");
  if (!asked) return t(`Apply on ${name}`, "a question", "no dialog");
  button(asked, "No, Apply Only").click();
  await settle();
}
const list = (...entries) => ({ forceEntryList: 0, entries });
const car = (more, driver = {}) => ({ drivers: [{ playerID: "S1", ...driver }], ...more });
