import { Meetups } from "../api.js";
import { requireLogin } from "../session.js";
import { h, meetupCard, renderNav, showEmpty, showError, showLoading } from "../ui.js";

const EMPTY = {
  organizing: ["You are not hosting anything yet", "Pick a game, a place and a time.", () => h("a", { class: "btn btn-primary", href: "/edit.html" }, "+ Host a meetup")],
  joined: ["No seats booked", "Browse upcoming meetups and join one.", () => h("a", { class: "btn btn-primary", href: "/" }, "Browse meetups")],
  played: ["No finished meetups yet", "Games you hosted or played will show up here.", () => null],
};

if (requireLogin()) {
  renderNav("my");
  const results = document.getElementById("results");
  const tabs = [...document.querySelectorAll('[role="tab"]')];

  async function load(tab) {
    tabs.forEach((t) => {
      t.setAttribute("aria-selected", String(t === tab));
      t.tabIndex = t === tab ? 0 : -1;
    });
    results.setAttribute("aria-labelledby", tab.id);
    const { scope, when } = tab.dataset;
    showLoading(results, 3);
    try {
      const list = await Meetups.list({ scope, when });
      results.setAttribute("aria-busy", "false");
      if (!list.length) {
        const [title, text, action] = EMPTY[scope];
        return showEmpty(results, title, text, action());
      }
      results.replaceChildren(...list.map(meetupCard));
    } catch (err) {
      if (err.status === 401) return requireLogin();
      showError(results, err.message, () => load(tab));
    }
  }

  tabs.forEach((tab, i) => {
    tab.addEventListener("click", () => load(tab));
    tab.addEventListener("keydown", (e) => {
      const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (!step) return;
      const next = tabs[(i + step + tabs.length) % tabs.length];
      next.focus();
      load(next);
    });
  });
  load(tabs[0]);
}
