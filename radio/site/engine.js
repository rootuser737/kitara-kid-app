// Kitara Radio scheduling engine. Pure functions: given a clock time and the
// station data, it decides what is on air and how far into it we are. Every
// listener computes the same answer, so the station stays "live" and in sync
// without any streaming server.
(function (root) {
  function mulberry32(a) { return function () { a |= 0; a = a + 0x6D2B79F5 | 0; let t = Math.imul(a ^ a >>> 15, 1 | a); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function hash(s) { let h = 2166136261; for (const c of String(s)) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; }
  function shuffle(arr, seed) { const r = mulberry32(seed), a = arr.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }
  const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

  function zoned(ms, tz) {
    const p = new Intl.DateTimeFormat('en-US', { timeZone: tz, weekday: 'short', hour: 'numeric', minute: 'numeric', second: 'numeric', hourCycle: 'h23' }).formatToParts(new Date(ms));
    const g = t => p.find(x => x.type === t).value;
    let h = +g('hour'); if (h === 24) h = 0;
    return { dow: DAYS.indexOf(g('weekday')), sec: h * 3600 + (+g('minute')) * 60 + (+g('second')) };
  }
  const toSec = s => { const [h, m] = s.split(':').map(Number); return h * 3600 + (m || 0) * 60; };

  function findSlot(schedule, now, tz) {
    const z = zoned(now, tz);
    let best = null;
    for (const s of schedule.slots || []) {
      const a = toSec(s.start), b = toSec(s.end), days = s.days || [0, 1, 2, 3, 4, 5, 6];
      if (a < b) {
        if (days.includes(z.dow) && z.sec >= a && z.sec < b) best = { slot: s, start: now - (z.sec - a) * 1000, end: now + (b - z.sec) * 1000 };
      } else {
        if (days.includes(z.dow) && z.sec >= a) best = { slot: s, start: now - (z.sec - a) * 1000, end: now + (86400 - z.sec + b) * 1000 };
        if (days.includes((z.dow + 6) % 7) && z.sec < b) best = { slot: s, start: now - (z.sec + 86400 - a) * 1000, end: now + (b - z.sec) * 1000 };
      }
    }
    if (!best) best = { slot: { program: schedule.default }, start: now - z.sec * 1000, end: now + (86400 - z.sec) * 1000 };
    return best;
  }

  function newsFresh(st, now) {
    const n = st.news; if (!n || !n.duration || !n.url) return false;
    const maxAge = (st.settings.news_max_age_hours || 3) * 3600e3;
    return !n.generated_at || now - Date.parse(n.generated_at) < maxAge;
  }

  // st: {settings, programs, schedule, tracks, announcements, news, bad:Set(urls)}
  function locate(st, now) {
    const tz = st.settings.timezone || 'UTC';
    const bad = st.bad || new Set();
    const ws = findSlot(st.schedule, now, tz);
    const program = (st.programs || []).find(p => p.id === ws.slot.program) || (st.programs || [])[0];
    const out = { program, slot: ws.slot, slotStart: ws.start, slotEnd: ws.end };
    if (!program) return Object.assign(out, { kind: 'off' });

    // Hourly news bulletin: music clock pauses while it plays.
    let clock = (now - ws.start) / 1000;
    const nm = st.settings.news_minute;
    if (program.news !== false && nm != null && newsFresh(st, now) && !bad.has(st.news.url)) {
      const nd = st.news.duration, z = zoned(now, tz);
      let w = now - ((z.sec % 3600) - nm * 60) * 1000;
      if (w > now) w -= 3600e3;
      for (; w >= ws.start; w -= 3600e3) {
        if (now < w + nd * 1000) return Object.assign(out, { kind: 'news', item: { kind: 'news', title: 'News update', url: st.news.url, duration: nd, headlines: st.news.headlines }, offset: (now - w) / 1000 });
        clock -= nd;
      }
    }

    const anns = (st.announcements || []).filter(a => a.enabled !== false && a.url && a.duration && !bad.has(a.url) && (!a.programs || !a.programs.length || a.programs.includes(program.id)))
      .map(a => ({ kind: 'announcement', title: 'Station announcement', url: a.url, duration: a.duration, id: a.id }));
    let pool = (st.tracks || []).filter(t => !bad.has(t.url));
    if (program.filter) pool = pool.filter(t => t.title.toLowerCase().includes(program.filter.toLowerCase()));
    const seed = hash(program.id) ^ hash(String(Math.floor(ws.start / 1000)));
    const every = program.announce_every || 0;
    let acc = 0, cyc = 0, count = 0, ai = 0;
    for (let guard = 0; guard < 5000; guard++) {
      let seq;
      if (program.type === 'announcements') seq = anns;
      else {
        seq = [];
        for (const t of shuffle(pool, seed + cyc)) {
          seq.push(Object.assign({ kind: 'track' }, t)); count++;
          if (every && anns.length && count % every === 0) seq.push(anns[ai++ % anns.length]);
        }
      }
      const cycStart = acc;
      for (const it of seq) {
        if (clock < acc + it.duration) return Object.assign(out, { kind: it.kind, item: it, offset: clock - acc });
        acc += it.duration;
      }
      if (acc === cycStart) break;
      cyc++;
    }
    return Object.assign(out, { kind: 'off' });
  }

  const api = { locate, findSlot, zoned, toSec, shuffle, hash };
  if (typeof module !== 'undefined') module.exports = api; else root.RadioEngine = api;
})(this);
