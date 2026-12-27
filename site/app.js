(function () {
  "use strict";
  var D = window.SHAFT, INK = "#17150C", BLUE = "#1539B8", MINUS = "\u2212";
  var still = matchMedia("(prefers-reduced-motion: reduce)");
  var $ = function (id) { return document.getElementById(id); };

  function fit(canvas) {
    var k = Math.min(window.devicePixelRatio || 1, 2);
    var w = Math.max(1, Math.round(canvas.clientWidth * k)), h = Math.max(1, Math.round(canvas.clientHeight * k));
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
    return { c: canvas.getContext("2d"), w: w, h: h, k: k };
  }

  /* ---- the drum record ---- */
  var record = $("record"), sound = $("sound"), playBtn = $("play"), muteBtn = $("mute");
  var inked = document.createElement("canvas"), rec = D.records[1], at = 0, started = false;
  var mode = null, t0 = 0, raf = 0, reveal = 1, lastStep = -1;

  D.records.forEach(function (r) {
    var s = atob(r.b64), a = new Int8Array(s.length);
    for (var i = 0; i < s.length; i++) a[i] = s.charCodeAt(i);
    r.y = a;
  });

  function inkRecord() {
    var f = fit(record);
    inked.width = f.w; inked.height = f.h;
    var c = inked.getContext("2d"), n = D.samples, step = f.h / (rec.rows + 2.5), x = f.w / n;
    c.fillStyle = INK;
    for (var r = 0; r < rec.rows; r++) {
      var base = (r + 2.2) * step;
      c.beginPath(); c.moveTo(0, base);
      for (var i = 0; i < n; i++) {
        var v = rec.y[r * n + i] / 60;
        c.lineTo((i + .5) * x, base - (v > 0 ? Math.min(v, 2) : 0) * step * .95);
      }
      c.lineTo(f.w, base); c.closePath(); c.fill();
    }
  }

  function drawRecord() {
    var f = fit(record), c = f.c, y = Math.floor(f.h * Math.min(1, at / rec.drawn));
    if (inked.width !== f.w || inked.height !== f.h) inkRecord();
    c.clearRect(0, 0, f.w, f.h);
    if (!started) {
      var h = Math.round(f.h * reveal);
      if (h) c.drawImage(inked, 0, 0, f.w, h, 0, 0, f.w, h);
      return;
    }
    c.globalAlpha = .26; c.drawImage(inked, 0, 0); c.globalAlpha = 1;
    if (y) { c.clearRect(0, 0, f.w, y); c.drawImage(inked, 0, 0, f.w, y, 0, 0, f.w, y); }
    c.fillStyle = BLUE; c.fillRect(0, y - 1.5 * f.k, f.w, 3 * f.k);
  }

  function place() {
    var min = (at - rec.seconds / 2) / 2, m = Math.abs(min).toFixed(1);   /* 30 times faster: 2 s of clip is 1 minute */
    record.setAttribute("aria-valuenow", Math.round(at));
    record.setAttribute("aria-valuetext", m === "0.0" ? "Ship closest" : m + " minutes " + (min < 0 ? "before" : "after") + " the ship is closest");
  }

  function label() {
    playBtn.textContent = mode === "sound" ? "Stop" : "Play with sound";
    muteBtn.textContent = mode === "silent" ? "Stop" : "Play silently";
  }

  function stop(done) {
    cancelAnimationFrame(raf); sound.pause(); mode = null;
    if (done) { started = false; at = 0; }
    label(); place(); drawRecord();
  }

  function tick(now) {
    if (!mode) return;
    if (mode === "sound") { if (!sound.paused) at = sound.currentTime; }
    else at = Math.max(0, (now - t0) / 1000);
    if (at >= rec.seconds - .05 || sound.ended) return stop(true);
    var s = still.matches ? Math.floor(at) : at;
    if (s !== lastStep) { lastStep = s; drawRecord(); }
    if (Math.round(at) !== +record.getAttribute("aria-valuenow")) place();
    raf = requestAnimationFrame(tick);
  }

  function play(kind) {
    if (mode === kind) return stop(false);
    cancelAnimationFrame(raf); sound.pause();
    started = true; reveal = 1; mode = kind; lastStep = -1; label();
    if (kind === "sound") {
      if (sound.getAttribute("src") !== rec.src) sound.src = rec.src;
      var from = at, begin = function () { if (Math.abs(sound.currentTime - from) > .05) sound.currentTime = from; };
      if (sound.readyState > 0) begin(); else sound.addEventListener("loadedmetadata", begin, { once: true });
      var p = sound.play();
      if (p) p.catch(function (e) {
        if (e.name === "AbortError" || mode !== "sound") return;
        stop(true); playBtn.textContent = "Sound didn't load";
      });
    }
    t0 = performance.now() - at * 1000;
    raf = requestAnimationFrame(tick);
  }

  function seek(t) {
    at = Math.max(0, Math.min(rec.seconds - .1, t)); started = true; reveal = 1;
    if (mode === "sound" && sound.readyState > 0) sound.currentTime = at;
    t0 = performance.now() - at * 1000;
    place(); drawRecord();
  }

  playBtn.addEventListener("click", function () { play("sound"); });
  muteBtn.addEventListener("click", function () { play("silent"); });
  var scrubbing = false;
  function scrub(e) { var r = record.getBoundingClientRect(); seek((e.clientY - r.top) / r.height * rec.drawn); }
  record.addEventListener("pointerdown", function (e) {
    if (e.button || e.pointerType !== "mouse") return;
    scrubbing = true; record.setPointerCapture(e.pointerId); scrub(e);
  });
  record.addEventListener("pointermove", function (e) { if (scrubbing) scrub(e); });
  ["pointerup", "pointercancel"].forEach(function (t) { record.addEventListener(t, function () { scrubbing = false; }); });
  record.addEventListener("click", function (e) { if (e.pointerType !== "mouse") scrub(e); });  /* a tap; swipes still scroll the page */
  record.addEventListener("keydown", function (e) {
    var k = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1, PageDown: 5, PageUp: -5 }[e.key];
    if (k) seek(at + k); else if (e.key === "Home") seek(0); else if (e.key === "End") seek(rec.seconds);
    else if (e.key === " " || e.key === "Enter") play(mode || "silent"); else return;
    e.preventDefault();
  });
  $("pass").addEventListener("change", function (e) {
    var again = mode;
    stop(true); rec = D.records[+e.target.value]; inkRecord(); drawRecord();
    if (again) play(again);
  });

  /* ---- sliding one spectrum along the other ---- */
  var strip = $("strip"), spectra = $("spectra"), match = $("match"), range = $("shift"), ships = $("ships");
  var S = D.slides[0], M = D.maxShift, STEP = D.axis.ln_step, LN0 = Math.log(D.axis.first_hz);
  var shift = 0, seen = [0, 0], anim = 0, said = "";

  function best() { return Math.round(-S.ln / STEP); }
  function locked() { return Math.abs(shift - best()) <= 1; }
  function win() {                      /* fewer notes on a narrow screen, so a drag has room */
    var w = strip.clientWidth, lo = S.b.rpm > 80 ? 4.3 : 5;
    return [Math.log(lo), Math.log(lo * (w < 600 ? 2.2 : w < 1000 ? 2.9 : 3.6))];
  }

  function trace(c, s, off, w, y0, dir, amp, view) {
    var scale = w / (view[1] - view[0]);
    c.beginPath(); c.moveTo(-5, y0);
    for (var i = 0; i < s.length; i++) {
      var x = (LN0 + (i + off) * STEP - view[0]) * scale;
      if (x > -20 && x < w + 20) c.lineTo(x, y0 + dir * Math.max(0, Math.min(1, s[i] / 78)) * amp);
    }
    c.lineTo(w + 5, y0); c.closePath(); c.fill(); c.stroke();
  }

  function drawSlide() {
    var f = fit(spectra), c = f.c, v = win(), pad = 46 * f.k, amp = f.h / 2 - pad;
    c.clearRect(0, 0, f.w, f.h);
    c.lineWidth = 1.5 * f.k; c.lineJoin = "round";
    c.fillStyle = c.strokeStyle = INK;
    trace(c, S.a.s, 0, f.w, pad, 1, amp, v);
    c.fillStyle = c.strokeStyle = BLUE;
    trace(c, S.b.s, shift, f.w, f.h - pad, -1, amp, v);
    strip.classList.toggle("on", locked());

    var m = fit(match), g = m.c, top = Math.max.apply(null, S.z), px = m.w / (2 * M);
    var yy = function (z) { return m.h - 7 * m.k - Math.max(0, z) / top * (m.h - 15 * m.k); };
    g.clearRect(0, 0, m.w, m.h);
    g.fillStyle = "#A08A1C"; g.fillRect(0, yy(0) - m.k / 2, m.w, m.k);
    g.lineWidth = 2 * m.k; g.lineJoin = "round";
    g.strokeStyle = INK; g.beginPath();
    for (var i = seen[0]; i <= seen[1]; i++) g[i === seen[0] ? "moveTo" : "lineTo"]((i + M) * px, yy(S.z[i + M]));
    g.stroke();
    g.fillStyle = BLUE; g.beginPath();
    g.arc(Math.max(6 * m.k, Math.min(m.w - 6 * m.k, (shift + M) * px)), yy(S.z[shift + M]), 6 * m.k, 0, 7); g.fill();
  }

  function pc(x) { return (x < -.0005 ? MINUS : x > .0005 ? "+" : "") + Math.abs(100 * x).toFixed(1) + "%"; }
  function say() {
    var on = locked(), change = Math.exp(on ? S.ln : -shift * STEP) - 1, v = S.b.knots / S.a.knots - 1;
    $("change").textContent = pc(change);
    var words = on
      ? "Locked. The propeller went from " + S.a.rpm + " to " + S.b.rpm + " turns a minute. By its radioed position, the ship itself moved " +
        Math.abs(100 * v).toFixed(0) + "% " + (v < 0 ? "slower" : "faster") + ". Getting from the first change to the second is the part that failed."
      : shift === 0 ? "As recorded. The lines don't meet yet." : "Not lined up yet. Keep sliding until the spikes meet tip to tip.";
    if (words !== said) $("verdict").textContent = said = words;
    range.value = shift;
    range.setAttribute("aria-valuetext", "Propeller change " + pc(change) + (on ? ", locked" : ", not lined up"));
  }

  function go(n) {
    shift = Math.max(-M, Math.min(M, Math.round(n)));
    seen = locked() ? [-M, M] : [Math.min(seen[0], shift), Math.max(seen[1], shift)];
    drawSlide(); say();
  }
  function touched() { cancelAnimationFrame(anim); strip.classList.add("moved"); }
  range.addEventListener("input", function () { touched(); go(+range.value); });

  var held = null;
  strip.addEventListener("pointerdown", function (e) {
    if (e.button) return;
    touched(); held = { x: e.clientX, s: shift }; strip.classList.add("held"); strip.setPointerCapture(e.pointerId);
  });
  strip.addEventListener("pointermove", function (e) {
    if (!held) return;
    var v = win(), n = held.s + (e.clientX - held.x) / strip.clientWidth * (v[1] - v[0]) / STEP;
    go(Math.abs(n - best()) < 2.6 ? best() : n);      /* a small click into place */
  });
  ["pointerup", "pointercancel"].forEach(function (t) {
    strip.addEventListener(t, function () { held = null; strip.classList.remove("held"); });
  });

  $("lock").addEventListener("click", function () {
    touched();
    var from = shift, to = best(), t = null;
    if (still.matches) return go(to);
    anim = requestAnimationFrame(function run(now) {
      if (t === null) t = now;
      var p = Math.min(1, (now - t) / 900);
      go(from + (to - from) * (1 - Math.pow(1 - p, 3)));
      if (p < 1) anim = requestAnimationFrame(run);
    });
  });

  function hz() {
    var v = win(), out = "", box = $("hz").getBoundingClientRect(), w = strip.clientWidth;
    [5, 6, 8, 10, 12, 15].forEach(function (f) {
      var x = (Math.log(f) - v[0]) / (v[1] - v[0]) * w - box.left;
      if (x < 0 || x > box.width - 24) return;
      out += '<i style="left:' + x.toFixed(1) + 'px"></i><span style="left:' + x.toFixed(1) + 'px">' + f + "</span>";
    });
    $("hz").innerHTML = out + "<b>vibrations a second</b>";
  }

  function ship(i) {
    cancelAnimationFrame(anim); S = D.slides[i]; seen = [0, 0];
    $("ta").textContent = S.a.date; $("tb").textContent = S.b.date;
    strip.classList.remove("moved"); hz(); go(0);
  }
  D.slides.forEach(function (s, i) {
    var l = document.createElement("label");
    l.innerHTML = '<input type="radio" name="ship" value="' + i + '"' + (i ? "" : " checked") + "><span>" + s.ship + "</span>";
    ships.appendChild(l);
  });
  ships.addEventListener("change", function (e) { ship(+e.target.value); });

  /* ---- scatter: read out the nearest pair ---- */
  var svg = $("scatter"), tip = $("tip"), dots = Array.prototype.slice.call(svg.querySelectorAll("circle")), near = null;
  var lim = +svg.dataset.lim, UP = +svg.dataset.up;
  function point(e) {
    var r = svg.getBoundingClientRect(), k = 20 * lim / r.width, x = (e.clientX - r.left) * k, y = (e.clientY - r.top) * k, d0 = 3600, b = null;
    dots.forEach(function (d) {
      var q = Math.pow(d.cx.baseVal.value - x, 2) + Math.pow(d.cy.baseVal.value - y, 2);
      if (q < d0) { d0 = q; b = d; }
    });
    if (near) near.classList.remove("on");
    near = b; tip.hidden = !b;
    if (!b) return;
    b.classList.add("on");
    var cx = b.cx.baseVal.value, cy = b.cy.baseVal.value, left = cx / k + 14;
    tip.innerHTML = "Propeller " + pc(Math.exp((cx / 10 - lim) / 100) - 1) + "<br>Ship " + pc(Math.exp((UP - cy / 10) / 100) - 1);
    if (left + tip.offsetWidth > r.width) left = cx / k - 14 - tip.offsetWidth;
    tip.style.left = left + "px"; tip.style.top = Math.max(4, cy / k - 24) + "px";
  }
  svg.addEventListener("pointermove", point); svg.addEventListener("pointerdown", point);
  svg.addEventListener("pointerleave", function (e) {
    if (e.pointerType !== "mouse") return;            /* after a tap the reading stays up */
    tip.hidden = true; if (near) near.classList.remove("on"); near = null;
  });

  /* ---- start ---- */
  function size() { inkRecord(); drawRecord(); hz(); drawSlide(); }
  var wait;
  addEventListener("resize", function () { clearTimeout(wait); wait = setTimeout(size, 120); });
  size(); go(0); place();
  if (!still.matches) {                               /* the record inks itself in once, on load */
    var b0 = null; reveal = 0;
    requestAnimationFrame(function roll(now) {
      if (started) return;
      if (b0 === null) b0 = now;
      reveal = Math.min(1, (now - b0) / 1300); drawRecord();
      if (reveal < 1) requestAnimationFrame(roll);
    });
  }
})();
