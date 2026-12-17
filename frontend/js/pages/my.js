import { Auth, Meetups, Telegram } from "../api.js";
import { requireLogin } from "../session.js";
import { icon } from "../icons.js";
import { busy, h, meetupCard, renderNav, showEmpty, showError, showLoading, toast } from "../ui.js";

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
  telegramCard();
}

async function telegramCard() {
  const card = document.getElementById("telegram");
  let watcher;

  function render(linked) {
    clearInterval(watcher);
    card.hidden = false;
    card.replaceChildren(
      h("div", { class: "tg-icon" }, icon("send", { size: 22 })),
      h("div", { class: "tg-text" },
        h("strong", {}, linked ? "Telegram reminders are on" : "Get reminders in Telegram"),
        h("p", { class: "muted" }, linked
          ? "You'll get a message an hour before each meetup, and when a seat opens up for you."
          : "A message an hour before your meetups, and the moment a waitlist seat is yours.")),
      linked
        ? h("button", { class: "btn btn-ghost btn-sm", type: "button", onclick: async (e) => {
            try {
              await busy(e.currentTarget, () => Telegram.unlink());
              toast("Telegram disconnected.", "success");
              render(false);
            } catch (err) { toast(err.message, "error"); }
          } }, "Disconnect")
        : h("button", { class: "btn btn-primary btn-sm", type: "button", onclick: async (e) => {
            try {
              const { url } = await busy(e.currentTarget, () => Telegram.link());
              window.open(url, "_blank", "noopener");
              waitForLink();
            } catch (err) { toast(err.message, "error"); }
          } }, "Connect Telegram"),
    );
  }

  function waitForLink() {
    let tries = 0;
    clearInterval(watcher);
    watcher = setInterval(async () => {
      tries += 1;
      try {
        if ((await Auth.me()).telegram_linked) {
          render(true);
          toast("Telegram connected.", "success");
        }
      } catch {}
      if (tries > 60) clearInterval(watcher);
    }, 3000);
  }

  try {
    render((await Auth.me()).telegram_linked);
  } catch {
    card.hidden = true;
  }
}
