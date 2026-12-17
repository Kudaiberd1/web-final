const NS = "http://www.w3.org/2000/svg";

const PATHS = {
  calendar: ["M8 2v4", "M16 2v4", "M3 10h18", { rect: { x: 3, y: 4, width: 18, height: 18, rx: 2 } }],
  link: ["M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71", "M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"],
  edit: ["M12 20h9", "M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4Z"],
  trash: ["M3 6h18", "M8 6V4h8v2", "M19 6l-1 14H6L5 6", "M10 11v6", "M14 11v6"],
  alert: ["M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0Z", "M12 9v4", "M12 17h.01"],
  dice: [{ rect: { x: 3, y: 3, width: 18, height: 18, rx: 4 } }, { dot: [8, 8] }, { dot: [16, 8] }, { dot: [12, 12] }, { dot: [8, 16] }, { dot: [16, 16] }],
  star: ["m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9Z"],
  check: ["M20 6 9 17l-5-5"],
  pin: ["M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z", { circle: { cx: 12, cy: 10, r: 3 } }],
  user: [{ circle: { cx: 12, cy: 8, r: 4 } }, "M4 21a8 8 0 0 1 16 0"],
  send: ["m22 2-7 20-4-9-9-4Z", "M22 2 11 13"],
  info: [{ circle: { cx: 12, cy: 12, r: 9 } }, "M12 16v-4", "M12 8h.01"],
  party: ["M5.8 11.3 2 22l10.7-3.8", "M4 3h.01", "M22 8h.01", "M15 2h.01", "M22 20h.01", "M22 2 19.5 4.5", "m22 13-2.5-1.5", "M11 2l1.5 2.5", "M10.4 7.6c2.7 2.7 4.1 6.2 3 7.3s-4.6-.3-7.3-3-4.1-6.2-3-7.3 4.6.3 7.3 3Z"],
};

export function icon(name, { size = 18, label } = {}) {
  const svg = document.createElementNS(NS, "svg");
  for (const [k, v] of Object.entries({ viewBox: "0 0 24 24", width: size, height: size, fill: "none", stroke: "currentColor", "stroke-width": 2, "stroke-linecap": "round", "stroke-linejoin": "round", class: "icon-svg" })) svg.setAttribute(k, v);
  if (label) {
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", label);
  } else svg.setAttribute("aria-hidden", "true");
  for (const part of PATHS[name] || []) {
    let el;
    if (typeof part === "string") {
      el = document.createElementNS(NS, "path");
      el.setAttribute("d", part);
    } else if (part.dot) {
      el = document.createElementNS(NS, "circle");
      el.setAttribute("cx", part.dot[0]);
      el.setAttribute("cy", part.dot[1]);
      el.setAttribute("r", 1.4);
      el.setAttribute("fill", "currentColor");
      el.setAttribute("stroke", "none");
    } else {
      const [tag, attrs] = Object.entries(part)[0];
      el = document.createElementNS(NS, tag);
      for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    }
    svg.append(el);
  }
  return svg;
}
