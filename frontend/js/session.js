const TOKEN_KEY = "meetup-token";
const USER_KEY = "meetup-user";

export const getToken = () => localStorage.getItem(TOKEN_KEY);

export function getUser() {
  try {
    return JSON.parse(localStorage.getItem(USER_KEY));
  } catch {
    return null;
  }
}

export function saveSession({ access_token, user }) {
  localStorage.setItem(TOKEN_KEY, access_token);
  localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

export function logout() {
  clearSession();
  window.location.href = "/login.html?logged_out=1";
}

export function requireLogin() {
  if (getToken()) return true;
  const next = encodeURIComponent(location.pathname + location.search);
  window.location.replace(`/login.html?next=${next}`);
  return false;
}
