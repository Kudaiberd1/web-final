import { icon } from "./icons.js";
import { getUser, logout } from "./session.js";

export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value == null || value === false) continue;
    if (key === "class") el.className = value;
    else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else el.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat()) {
    if (child == null || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

export function showLoading(container, count = 6) {
  container.setAttribute("aria-busy", "true");
  container.replaceChildren(...Array.from({ length: count }, () => h("div", { class: "skeleton", "aria-hidden": "true" })));
}

export function showEmpty(container, title, text, action) {
  container.setAttribute("aria-busy", "false");
  container.replaceChildren(h("div", { class: "state" }, h("span", { class: "icon" }, icon("dice", { size: 44 })), h("h3", {}, title), h("p", {}, text), action || null));
}

export function showError(container, message, onRetry) {
  container.setAttribute("aria-busy", "false");
  container.replaceChildren(
    h("div", { class: "state state-error", role: "alert" },
      h("span", { class: "icon" }, icon("alert", { size: 44 })),
      h("h3", {}, "Something went wrong"),
      h("p", {}, message),
      onRetry ? h("button", { class: "btn btn-ghost", type: "button", onclick: onRetry }, "Try again") : null),
  );
}

export function toast(message, type = "info") {
  const box = document.getElementById("toasts");
  if (!box) return;
  const t = h("div", { class: `toast toast-${type}` }, icon(type === "success" ? "check" : type === "error" ? "alert" : "info"), h("span", {}, message));
  box.append(t);
  setTimeout(() => t.remove(), 4000);
}

export async function busy(button, task) {
  const original = [...button.childNodes];
  button.disabled = true;
  button.replaceChildren(h("span", { class: "spinner", "aria-hidden": "true" }), "Working…");
  try {
    return await task();
  } finally {
    button.disabled = false;
    button.replaceChildren(...original);
  }
}

export function clearFieldErrors(form) {
  form.querySelectorAll("[aria-invalid]").forEach((el) => el.removeAttribute("aria-invalid"));
  form.querySelectorAll(".error").forEach((el) => (el.textContent = ""));
}

export function clearErrorsOnInput(form) {
  form.addEventListener("input", (e) => {
    if (!e.target.name) return;
    e.target.removeAttribute("aria-invalid");
    const slot = document.getElementById(`${e.target.name}-error`);
    if (slot) slot.textContent = "";
  });
}

export function showFieldErrors(form, errors) {
  let first = null;
  for (const [field, message] of Object.entries(errors)) {
    const input = form.elements[field];
    const slot = document.getElementById(`${field}-error`);
    if (input) {
      input.setAttribute("aria-invalid", "true");
      first ??= input;
    }
    if (slot) slot.textContent = message;
  }
  first?.focus();
  return Boolean(first);
}

export function formAlert(slot, message, type = "error") {
  slot.replaceChildren(message ? h("div", { class: `alert alert-${type}`, role: type === "error" ? "alert" : "status" }, message) : "");
}

const dateFmt = new Intl.DateTimeFormat(undefined, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
const rtf = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });

export const formatDate = (iso) => dateFmt.format(new Date(iso));

export function relativeTime(iso) {
  const diff = (new Date(iso) - Date.now()) / 1000;
  const units = [["day", 86400], ["hour", 3600], ["minute", 60]];
  for (const [unit, sec] of units) if (Math.abs(diff) >= sec) return rtf.format(Math.round(diff / sec), unit);
  return "now";
}

export function avatar(name) {
  let hash = 0;
  for (const ch of name) hash = (hash * 31 + ch.charCodeAt(0)) % 360;
  return h("span", { class: "avatar", style: `background: hsl(${hash} 55% 45%)`, "aria-hidden": "true" }, name[0]);
}

export function seats(meetup, { big = false } = {}) {
  const box = h("div", { class: `seats${big ? " big" : ""}`, role: "img", "aria-label": `${meetup.players_count} of ${meetup.max_players} seats taken` });
  for (let i = 0; i < meetup.max_players; i++) {
    box.append(h("span", { class: `seat${i >= meetup.players_count ? " free" : ""}` }));
  }
  return box;
}

export function statusBadge(m) {
  if (m.is_past) return h("span", { class: "badge badge-past" }, "Finished");
  if (m.can_manage && m.joined) return h("span", { class: "badge badge-host" }, icon("star", { size: 13 }), "Hosting");
  if (m.joined) return h("span", { class: "badge badge-joined" }, icon("check", { size: 13 }), "Joined");
  if (m.is_full) return h("span", { class: "badge badge-full" }, "Full");
  return h("span", { class: "badge badge-open" }, `${m.spots_left} seat${m.spots_left === 1 ? "" : "s"} left`);
}

export function meetupCard(m) {
  return h("article", { class: "meetup-card" },
    h("div", { class: "card-top" }, h("span", { class: "badge badge-game" }, m.game), statusBadge(m)),
    h("h3", {}, h("a", { href: `/meetup.html?id=${m.id}` }, m.title)),
    h("div", { class: "meta" },
      h("span", { class: "meta-row" }, icon("calendar", { size: 15 }), h("span", {}, h("time", { datetime: m.starts_at }, formatDate(m.starts_at)), ` · ${relativeTime(m.starts_at)}`)),
      h("span", { class: "meta-row" }, icon("pin", { size: 15 }), m.location),
      h("span", { class: "meta-row" }, icon("user", { size: 15 }), "Hosted by ", m.organizer.username)),
    h("div", { class: "card-bottom" }, seats(m), h("span", { class: "muted" }, `${m.players_count}/${m.max_players}`)),
  );
}

export function renderNav(active) {
  const user = getUser();
  document.body.dataset.auth = user ? "in" : "out";
  document.querySelectorAll("[data-nav]").forEach((a) => {
    if (a.dataset.nav === active) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  const slot = document.getElementById("auth-slot");
  if (!slot) return;
  slot.replaceChildren(
    ...(user
      ? [h("span", { class: "user-chip" }, avatar(user.username), h("span", {}, user.username)),
         h("button", { class: "btn btn-ghost btn-sm", type: "button", onclick: logout }, "Log out")]
      : [h("a", { class: "btn btn-ghost btn-sm", href: "/login.html" }, "Log in"),
         h("a", { class: "btn btn-primary btn-sm", href: "/register.html" }, "Sign up")]),
  );
}

const FLASH = {
  created: ["Meetup created. You have the first seat!", "success"],
  saved: ["Changes saved.", "success"],
  deleted: ["Meetup deleted.", "success"],
  welcome: ["Welcome! You are logged in.", "success"],
};

export function showFlash() {
  const url = new URL(location.href);
  const msg = FLASH[url.searchParams.get("flash")];
  if (!msg) return;
  toast(...msg);
  url.searchParams.delete("flash");
  history.replaceState(null, "", url);
}

export function safeNext(fallback = "/") {
  const next = new URLSearchParams(location.search).get("next");
  return next && next.startsWith("/") && !next.startsWith("//") ? next : fallback;
}
