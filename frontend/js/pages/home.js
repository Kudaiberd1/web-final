import { Meetups } from "../api.js";
import { onLiveChange } from "../live.js";
import { getUser } from "../session.js";
import { icon } from "../icons.js";
import { formatDate, h, meetupCard, relativeTime, renderNav, seats, showEmpty, showError, showFlash, showLoading } from "../ui.js";

renderNav("home");
showFlash();

const form = document.getElementById("filters");
const results = document.getElementById("results");
const count = document.getElementById("results-count");
let requestId = 0;
let debounce;

function readUrl() {
  const p = new URLSearchParams(location.search);
  form.q.value = p.get("q") || "";
  form.location.value = p.get("location") || "";
  form.when.value = p.get("when") || "upcoming";
  form.only_open.checked = p.get("only_open") === "true";
  return p.get("game") || "";
}

function params() {
  return {
    q: form.q.value.trim(),
    game: form.game.value,
    location: form.location.value.trim(),
    when: form.when.value,
    only_open: form.only_open.checked,
  };
}

async function load(quiet) {
  quiet = quiet === true;
  const p = params();
  const qs = new URLSearchParams(Object.entries(p).filter(([k, v]) => v && !(k === "when" && v === "upcoming")));
  history.replaceState(null, "", qs.size ? `?${qs}` : location.pathname);

  const id = ++requestId;
  if (!quiet) {
    showLoading(results);
    count.textContent = "Loading meetups…";
  }
  try {
    const list = await Meetups.list(p);
    if (id !== requestId) return;
    results.setAttribute("aria-busy", "false");
    count.textContent = `${list.length} meetup${list.length === 1 ? "" : "s"} found`;
    if (!list.length) {
      const filtered = p.q || p.game || p.location || p.only_open;
      showEmpty(
        results,
        filtered ? "No meetups match these filters" : "No meetups yet",
        filtered ? "Try another game or clear the filters." : "Be the first to host a game night!",
        getUser() ? h("a", { class: "btn btn-primary", href: "/edit.html" }, "+ Host a meetup") : h("a", { class: "btn btn-primary", href: "/register.html" }, "Sign up to host"),
      );
      return;
    }
    results.replaceChildren(...list.map(meetupCard));
  } catch (err) {
    if (id !== requestId) return;
    count.textContent = "";
    showError(results, err.message, load);
  }
}

async function loadGames(selected) {
  try {
    const games = await Meetups.games();
    form.game.append(...games.map((g) => h("option", { value: g }, g)));
    form.game.value = games.includes(selected) ? selected : "";
  } catch {

  }
}

const nextCard = document.getElementById("next-up");

async function loadNext() {
  try {
    const [m] = await Meetups.list({ only_open: true });
    nextCard.removeAttribute("aria-busy");
    if (!m) {
      nextCard.href = getUser() ? "/edit.html" : "/register.html";
      nextCard.replaceChildren(
        h("span", { class: "next-head" }, h("strong", { class: "next-title" }, "No open tables yet"), h("span", { class: "icon-circle" }, icon("dice"))),
        h("p", { class: "next-text" }, "Be the first to host a game night this week."),
      );
      return;
    }
    nextCard.href = `/meetup.html?id=${m.id}`;
    nextCard.setAttribute("aria-label", `Next free seat: ${m.title}, ${formatDate(m.starts_at)}, ${m.location}`);
    nextCard.replaceChildren(
      h("span", { class: "next-head" }, h("strong", { class: "next-title" }, m.title), h("span", { class: "icon-circle" }, icon("dice"))),
      h("p", { class: "next-text" }, `Next free seat: ${m.game}, ${relativeTime(m.starts_at)} at ${m.location}.`),
      h("span", { class: "next-foot" }, seats(m), h("span", { class: "mono" }, `${m.spots_left} of ${m.max_players} free`)),
    );
  } catch {
    nextCard.hidden = true;
  }
}

const selectedGame = readUrl();
await loadGames(selectedGame);
load();

form.addEventListener("input", (e) => {
  clearTimeout(debounce);
  debounce = setTimeout(load, e.target.type === "search" || e.target.type === "text" ? 300 : 0);
});
form.addEventListener("submit", (e) => {
  e.preventDefault();
  load();
});
form.addEventListener("reset", () => setTimeout(load));

loadNext();

onLiveChange(() => {
  clearTimeout(debounce);
  debounce = setTimeout(() => {
    load(true);
    loadNext();
  }, 300);
});
