import { Auth } from "../api.js";
import { getToken, saveSession } from "../session.js";
import { busy, clearErrorsOnInput, clearFieldErrors, formAlert, renderNav, safeNext, showFieldErrors } from "../ui.js";

if (getToken()) location.replace(safeNext());
renderNav();

const form = document.getElementById("auth-form");
const state = document.getElementById("form-state");
clearErrorsOnInput(form);
const params = new URLSearchParams(location.search);
if (params.has("logged_out")) formAlert(state, "You have been logged out.", "success");
else if (params.has("next")) formAlert(state, "Please log in to continue.", "success");

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  clearFieldErrors(form);
  formAlert(state, "");
  const errors = {};
  if (!form.email.checkValidity()) errors.email = "Enter a valid email address.";
  if (!form.password.value) errors.password = "Enter your password.";
  if (showFieldErrors(form, errors)) return;

  try {
    const session = await busy(form.querySelector("button[type=submit]"), () => Auth.login(form.email.value.trim(), form.password.value));
    saveSession(session);
    location.href = safeNext();
  } catch (err) {
    showFieldErrors(form, err.fieldErrors);
    formAlert(state, err.message);
    form.password.value = "";
  }
});
