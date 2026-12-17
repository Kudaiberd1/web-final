import { Meetups } from "../api.js";
import { downloadIcs } from "../ics.js";
import { icon } from "../icons.js";
import { onLiveChange } from "../live.js";
import { getUser } from "../session.js";
import { avatar, busy, formatDate, h, relativeTime, renderNav, seats, showError, showFlash, statusBadge, toast } from "../ui.js";

renderNav();
showFlash();

const root = document.getElementById("meetup");
const id = new URLSearchParams(location.search).get("id");
let timer;
let current;

function countdown(iso) {
  const ms = new Date(iso) - Date.now();
  if (ms <= 0) return "Started";
  const d = Math.floor(ms / 864e5), hrs = Math.floor((ms % 864e5) / 36e5), m = Math.floor((ms % 36e5) / 6e4), s = Math.floor((ms % 6e4) / 1e3);
  return `${d ? `${d}d ` : ""}${hrs}h ${String(m).padStart(2, "0")}m ${String(s).padStart(2, "0")}s`;
}

function confirmDialog(text, okLabel) {
  const dialog = document.getElementById("confirm-dialog");
  document.getElementById("confirm-text").textContent = text;
  document.getElementById("confirm-ok").textContent = okLabel;
  dialog.showModal();
  return new Promise((resolve) => dialog.addEventListener("close", () => resolve(dialog.returnValue === "ok"), { once: true }));
}

async function action(button, task, success) {
  try {
    const updated = await busy(button, task);
    toast(success, "success");
    render(updated, true);
  } catch (err) {
    toast(err.message, "error");
    if (err.status === 401) location.href = `/login.html?next=${encodeURIComponent(location.pathname + location.search)}`;
    else if (err.status === 409 || err.status === 404) load();

onLiveChange(async (event) => {
  if (!current || String(event.meetup_id) !== String(id)) return;
  if (event.type === "deleted") {
    clearInterval(timer);
    current = null;
    return showError(root, "The organiser just deleted this meetup.");
  }
  try {
    render(await Meetups.get(id), false, true);
  } catch {}
});
  }
}

function actions(m, user) {
  const list = [];
  const isOrganizer = user && m.organizer.id === user.id;
  if (!m.is_past) {
    if (!user) list.push(h("a", { class: "btn btn-primary", href: `/login.html?next=${encodeURIComponent(location.pathname + location.search)}` }, "Log in to join"));
    else if (!m.joined && !m.is_full) list.push(h("button", { class: "btn btn-primary", type: "button", onclick: (e) => action(e.currentTarget, () => Meetups.join(m.id), "You're in! See you at the table.") }, "Join meetup"));
    else if (!m.joined && m.is_full && m.waitlist_position)
      list.push(h("button", { class: "btn btn-ghost", type: "button", onclick: (e) => action(e.currentTarget, () => Meetups.leaveWaitlist(m.id), "You left the waitlist.") }, "Leave waitlist"));
    else if (!m.joined && m.is_full)
      list.push(h("button", { class: "btn btn-primary", type: "button", onclick: (e) => action(e.currentTarget, () => Meetups.joinWaitlist(m.id), "You're on the waitlist. The next free seat is yours.") },
        m.waitlist.length ? `Join waitlist (${m.waitlist.length} waiting)` : "Join waitlist"));
    else if (m.joined && !isOrganizer)
      list.push(h("button", { class: "btn btn-ghost", type: "button", onclick: async (e) => {
        const btn = e.currentTarget;
        if (await confirmDialog("Your seat will be given back to other players.", "Leave")) action(btn, () => Meetups.leave(m.id), "You left the meetup.");
      } }, "Leave meetup"));
    list.push(h("button", { class: "btn btn-ghost", type: "button", onclick: () => downloadIcs(m) }, icon("calendar"), "Add to calendar"));
  }
  list.push(h("button", { class: "btn btn-ghost", type: "button", onclick: async () => {
    try { await navigator.clipboard.writeText(location.href); toast("Link copied", "success"); } catch { toast("Copy failed — use the address bar", "error"); }
  } }, icon("link"), "Copy link"));
  if (m.can_manage) {
    if (!m.is_past) list.push(h("a", { class: "btn btn-ghost", href: `/edit.html?id=${m.id}` }, icon("edit"), "Edit"));
    list.push(h("button", { class: "btn btn-danger-ghost", type: "button", onclick: async (e) => {
      const btn = e.currentTarget;
      if (!(await confirmDialog(`Delete “${m.title}”? All ${m.players_count} seats will be released.`, "Delete"))) return;
      try {
        await busy(btn, () => Meetups.remove(m.id));
        location.href = "/?flash=deleted";
      } catch (err) {
        toast(err.message, "error");
      }
    } }, icon("trash"), "Delete"));
  }
  return list;
}

function render(m, animate = false, live = false) {
  const user = getUser();
  const promoted = current && current.waitlist_position && m.joined;
  current = m;
  if (promoted) {
    animate = true;
    toast("A seat opened up. You're in!", "success");
  }
  document.title = `${m.title} · TabletopMeet`;
  clearInterval(timer);

  const countdownEl = h("span", { class: "value countdown" }, m.is_past ? "Finished" : countdown(m.starts_at));
  if (!m.is_past) timer = setInterval(() => (countdownEl.textContent = countdown(m.starts_at)), 1000);

  const seatRow = seats(m, { big: true });
  if (user) {
    const mine = m.participants.findIndex((p) => p.user.id === user.id);
    if (mine >= 0) seatRow.children[mine].classList.add("me", ...(animate ? ["seat-pop"] : []));
  }

  root.setAttribute("aria-busy", "false");
  root.replaceChildren(
    h("article", { class: "card detail-card" },
      h("div", { class: "detail-head" },
        h("div", {},
          h("div", { class: "card-top", style: "justify-content:flex-start" }, h("span", { class: "badge badge-game" }, m.game), statusBadge(m)),
          h("h1", {}, m.title),
          h("p", { class: "muted" }, "Hosted by ", h("strong", {}, m.organizer.username))),
      ),
      h("ul", { class: "info-list" },
        h("li", {}, h("span", { class: "label" }, "When"), h("time", { class: "value", datetime: m.starts_at }, formatDate(m.starts_at)), h("div", { class: "muted" }, relativeTime(m.starts_at))),
        h("li", {}, h("span", { class: "label" }, "Starts in"), countdownEl),
        h("li", {}, h("span", { class: "label" }, "Where"), h("span", { class: "value" }, m.location)),
      ),
      m.description ? h("p", { class: "description" }, m.description) : null,
      h("section", { class: "capacity", "aria-label": "Seats" },
        h("div", { class: "card-top" },
          h("strong", {}, `${m.players_count} / ${m.max_players} players`, h("span", { class: "live-dot", title: "Seats update live" }, "Live")),
          h("span", { class: "muted" }, m.is_full ? "No seats left" : `${m.spots_left} free`)),
        seatRow,
        h("div", { class: "progress", "aria-hidden": "true" }, h("span", { style: `width:${(m.players_count / m.max_players) * 100}%` })),
        m.waitlist_position ? h("p", { class: "waitlist-note" }, `You're #${m.waitlist_position} on the waitlist. You'll get the next free seat automatically.`) : null,
      ),
      h("div", { class: "detail-actions" }, ...actions(m, user)),
    ),
    h("section", { class: "card detail-card", style: "margin-top:1.25rem", "aria-labelledby": "players-title" },
      h("h2", { id: "players-title" }, "Players"),
      h("ul", { class: "people" },
        ...m.participants.map((p) =>
          h("li", {}, avatar(p.user.username), h("span", {}, p.user.username), p.is_organizer ? h("span", { class: "badge badge-host" }, "Organiser") : null,
            h("time", { datetime: p.joined_at }, `joined ${relativeTime(p.joined_at)}`)))),
    ),
    m.waitlist.length
      ? h("section", { class: "card detail-card", style: "margin-top:1.25rem", "aria-labelledby": "waitlist-title" },
          h("h2", { id: "waitlist-title" }, `Waitlist (${m.waitlist.length})`),
          h("ol", { class: "people" },
            ...m.waitlist.map((w) =>
              h("li", {}, h("span", { class: "queue-no" }, `#${w.position}`), avatar(w.user.username), h("span", {}, w.user.username),
                h("time", { datetime: w.joined_at }, `waiting since ${relativeTime(w.joined_at)}`)))))
      : "",
  );
  if (live) root.firstElementChild.classList.add("live-flash");
}

async function load() {
  if (!id) return showError(root, "No meetup selected.");
  root.setAttribute("aria-busy", "true");
  if (!root.firstChild) root.replaceChildren(h("div", { class: "skeleton", style: "height:420px" }));
  try {
    render(await Meetups.get(id));
  } catch (err) {
    showError(root, err.status === 404 ? "This meetup does not exist or was deleted." : err.message, err.status === 404 ? null : load);
  }
}

load();

onLiveChange(async (event) => {
  if (!current || String(event.meetup_id) !== String(id)) return;
  if (event.type === "deleted") {
    clearInterval(timer);
    current = null;
    return showError(root, "The organiser just deleted this meetup.");
  }
  try {
    render(await Meetups.get(id), false, true);
  } catch {}
});
