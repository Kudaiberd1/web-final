export function onLiveChange(handler) {
  if (!("EventSource" in window)) return null;
  const source = new EventSource("/api/events");
  source.onopen = () => document.body.classList.add("is-live");
  source.onerror = () => document.body.classList.remove("is-live");
  source.onmessage = (e) => {
    try {
      handler(JSON.parse(e.data));
    } catch {}
  };
  return source;
}
