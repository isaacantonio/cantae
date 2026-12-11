// Parâmetros de pontuação e preferências salvas no navegador.

export async function loadScoringConfig() {
  const res = await fetch("/api/config");
  return res.json();
}

const KEY = "cantae.session";

export function loadSession() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || {};
  } catch {
    return {};
  }
}

export function saveSession(patch) {
  const next = { ...loadSession(), ...patch };
  localStorage.setItem(KEY, JSON.stringify(next));
  return next;
}
