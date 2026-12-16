import { Auth } from "../api.js";
import { getToken, saveSession } from "../session.js";
import { busy, clearErrorsOnInput, clearFieldErrors, formAlert, renderNav, safeNext, showFieldErrors } from "../ui.js";

if (getToken()) location.replace("/");
renderNav();

const form = document.getElementById("auth-form");
const state = document.getElementById("form-state");
clearErrorsOnInput(form);

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearFieldErrors(form);
  formAlert(state, "");
  const errors = {};
  if (!form.email.checkValidity()) errors.email = "Enter a valid email address.";
  if (!form.username.checkValidity()) errors.username = "3–30 characters: letters, digits, _ . -";
  if (form.password.value.length < 8) errors.password = "Use at least 8 characters.";
  if (showFieldErrors(form, errors)) return;

  try {
    const session = await busy(form.querySelector("button[type=submit]"), () =>
      Auth.register({ email: form.email.value.trim(), username: form.username.value.trim(), password: form.password.value }),
    );
    saveSession(session);
    const next = safeNext("/");
    location.href = `${next}${next.includes("?") ? "&" : "?"}flash=welcome`;
  } catch (err) {
    showFieldErrors(form, err.fieldErrors);
    formAlert(state, err.message);
  }
});
