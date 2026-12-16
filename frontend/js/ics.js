const stamp = (d) => d.toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
const esc = (s) => String(s).replace(/[\;,]/g, (c) => `\\${c}`).replace(/\r?\n/g, "\\n");

export function downloadIcs(meetup, durationHours = 2) {
  const start = new Date(meetup.starts_at);
  const end = new Date(start.getTime() + durationHours * 3600 * 1000);
  const lines = [
    "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//TabletopMeet//EN", "BEGIN:VEVENT",
    `UID:meetup-${meetup.id}@tabletopmeet`, `DTSTAMP:${stamp(new Date())}`,
    `DTSTART:${stamp(start)}`, `DTEND:${stamp(end)}`,
    `SUMMARY:${esc(`${meetup.title} (${meetup.game})`)}`, `LOCATION:${esc(meetup.location)}`,
    `DESCRIPTION:${esc(meetup.description || "")}`, `URL:${location.origin}/meetup.html?id=${meetup.id}`,
    "END:VEVENT", "END:VCALENDAR",
  ];
  const url = URL.createObjectURL(new Blob([lines.join("\r\n")], { type: "text/calendar" }));
  const a = Object.assign(document.createElement("a"), { href: url, download: `meetup-${meetup.id}.ics` });
  a.click();
  URL.revokeObjectURL(url);
}
