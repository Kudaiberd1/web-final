import { Meetups } from "../api.js";
import { getUser, requireLogin } from "../session.js";
import { busy, clearErrorsOnInput, clearFieldErrors, formAlert, h, renderNav, showFieldErrors } from "../ui.js";

const pad = (n) => String(n).padStart(2, "0");
const toLocalInput = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;

async function init() {
  const form = document.getElementById("meetup-form");
  const state = document.getElementById("form-state");
  const submit = document.getElementById("submit-btn");
  const range = document.getElementById("max_players_range");
  const id = new URLSearchParams(location.search).get("id");

  clearErrorsOnInput(form);
  form.starts_at.min = toLocalInput(new Date());
  range.addEventListener("input", () => (form.max_players.value = range.value));
  form.max_players.addEventListener("input", () => (range.value = form.max_players.value));

  Meetups.games()
    .then((games) => document.getElementById("game-list").replaceChildren(...games.map((g) => h("option", { value: g }))))
    .catch(() => {});

  if (id) {
    document.getElementById("form-title").textContent = "Edit meetup";
    document.title = "Edit meetup · TabletopMeet";
    submit.textContent = "Save changes";
    form.inert = true;
    formAlert(state, "Loading meetup…", "success");
    try {
      const m = await Meetups.get(id);
      if (!m.can_manage) throw new Error("You can only edit meetups you organise.");
      if (m.is_past) throw new Error("This meetup has already started and can no longer be edited.");
      for (const f of ["title", "game", "location", "description", "max_players"]) form[f].value = m[f];
      range.value = m.max_players;
      form.starts_at.value = toLocalInput(new Date(m.starts_at));
      form.inert = false;
      formAlert(state, "");
    } catch (err) {
      formAlert(state, err.message);
      form.hidden = true;
      return;
    }
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    clearFieldErrors(form);
    formAlert(state, "");

    const errors = {};
    for (const el of form.elements) {
      if (el.name && !el.checkValidity()) errors[el.name] = el.validationMessage;
    }
    if (form.starts_at.value && new Date(form.starts_at.value) <= new Date()) errors.starts_at = "Choose a time in the future.";
    if (showFieldErrors(form, errors)) return;

    const body = {
      title: form.title.value.trim(),
      game: form.game.value.trim(),
      location: form.location.value.trim(),
      description: form.description.value.trim(),
      starts_at: new Date(form.starts_at.value).toISOString(),
      max_players: Number(form.max_players.value),
    };

    try {
      const saved = await busy(submit, () => (id ? Meetups.update(id, body) : Meetups.create(body)));
      location.href = `/meetup.html?id=${saved.id}&flash=${id ? "saved" : "created"}`;
    } catch (err) {
      if (err.status === 401) return requireLogin();
      showFieldErrors(form, err.fieldErrors);
      formAlert(state, err.message);
    }
  });
}

if (requireLogin()) {
  renderNav();
  init();
}

window.addEventListener("storage", () => !getUser() && requireLogin());
