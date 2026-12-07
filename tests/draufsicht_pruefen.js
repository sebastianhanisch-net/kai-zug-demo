/* Prüft das Skript der Draufsicht ohne Browser:  node draufsicht_pruefen.js seite.html
   1. Auswertung je Szene zu vielen Zeiten und Zeichnen gegen einen Ersatz-Zeichenkontext (nur endliche Zahlen).
   2. Bedienung: das Skript der Seite läuft gegen ein nachgebautes document/window. */
"use strict";
var fs = require("fs");
var vm = require("vm");

var html = fs.readFileSync(process.argv[2], "utf-8");
function block(id) {
  var m = html.match(new RegExp('<script id="' + id + '"[^>]*>([\\s\\S]*?)</script>'));
  if (!m) { throw new Error("Block " + id + " fehlt"); }
  return m[1];
}
var fehler = [], pruefungen = 0;
function fordere(ok, text) { pruefungen++; if (!ok && fehler.length < 10) { fehler.push(text); } }

var texte = [];
function kontext() {
  var z = {};
  ["save", "restore", "beginPath", "rect", "clip", "moveTo", "lineTo", "stroke", "fillRect", "strokeRect", "setLineDash", "setTransform"].forEach(function (n) {
    z[n] = function () {
      for (var i = 0; i < arguments.length; i++) {
        var a = arguments[i];
        if (typeof a === "number") { fordere(isFinite(a), n + " bekommt " + a); }
      }
    };
  });
  z.fillText = function (t, x, y) { texte.push(String(t)); fordere(isFinite(x) && isFinite(y), "fillText " + t); };
  z.measureText = function (t) { return { width: 6 * String(t).length }; };
  return z;
}

var daten = JSON.parse(block("daten"));
var modul = { exports: {} };
vm.runInNewContext(block("kern"), { module: modul, Math: Math });
var Kern = modul.exports;

daten.felder.forEach(function (feld) {
  var sz = feld.szene, an = sz.anlage;
  for (var i = 0; i <= 40; i++) {
    var t = sz.dauer * i / 40;
    var z = Kern.auswerten(sz, t);
    z.fertig.forEach(function (n, b) {
      var soll = sz.fertig[b].filter(function (x) { return x <= z.t; }).length;
      fordere(n === soll, "fertig " + n + " statt " + soll);
    });
    fordere(z.fz.length === sz.fz.length, "Fahrzeugzahl");
    Kern.positionen(sz, z).forEach(function (p) {
      fordere(isFinite(p.x) && isFinite(p.y) && p.x >= -8 && p.x <= Kern.weltRechts(sz) && p.y >= -48 && p.y <= 326, "Ort " + p.x + "/" + p.y);
    });
    z.br.forEach(function (e) { fordere(e.phase !== "fertig", "Brücke ohne Phase bei t=" + t); });
    fordere(z.warteAnteil === null || (z.warteAnteil >= 0 && z.warteAnteil <= 1), "Warteanteil " + z.warteAnteil);
    [300, 560, 900].forEach(function (w) {
      [false, true].forEach(function (dunkel) {
        texte = [];
        Kern.zeichneFeld(kontext(), w, Kern.hoehe(w, sz), sz, z, Kern.palette(dunkel));
        fordere(texte.filter(function (x) { return /^(Brücke |B )\d$/.test(x); }).length === an.n_bruecken, "Brückenbeschriftungen " + texte.join("|"));
        fordere(texte.indexOf("Fahrzeuge behindern sich in diesem Modell") >= 0, "Hinweis fehlt");
      });
    });
  }
});

// Bedienung
function element(tag) {
  var e = { tagName: String(tag).toUpperCase(), children: [], attrs: {}, listeners: {}, style: {}, value: "", max: "", open: false, textContent: "", clientWidth: 560 };
  e.appendChild = function (c) { e.children.push(c); return c; };
  e.setAttribute = function (k, v) { e.attrs[k] = String(v); };
  e.getAttribute = function (k) { return e.attrs[k]; };
  e.addEventListener = function (n, f) { (e.listeners[n] = e.listeners[n] || []).push(f); };
  e.classList = { add: function () {} };
  e.getContext = kontext;
  e.querySelectorAll = function (name) {
    var aus = [];
    (function suche(k) { k.children.forEach(function (c) { if (c.tagName === name.toUpperCase()) { aus.push(c); } suche(c); }); })(e);
    return aus;
  };
  return e;
}
var ids = {};
["b-anfang", "b-zurueck", "b-spiel", "b-vor", "tempo", "regler", "zeit-text", "felder", "legende", "legendenkasten", "sr-text", "daten"].forEach(function (id) {
  ids[id] = element(id === "daten" ? "script" : "div");
});
ids.daten.textContent = block("daten");
var rahmen = null;
var dokument = element("document");
dokument.getElementById = function (id) { return ids[id]; };
dokument.createElement = element;
dokument.documentElement = element("html");
var fenster = { requestAnimationFrame: function (f) { rahmen = f; }, addEventListener: function () {}, devicePixelRatio: 1 };
vm.runInNewContext(block("ui"), { document: dokument, window: fenster, Kern: Kern, Math: Math, JSON: JSON, Date: Date, Number: Number, String: String, Object: Object, Intl: Intl });

function klick(id) { ids[id].listeners.click.forEach(function (f) { f(); }); }
var jetzt = 0;
function bild(ms) { jetzt += ms; var f = rahmen; rahmen = null; f(jetzt); }
var dauer = Math.min.apply(null, daten.felder.map(function (f) { return f.szene.dauer; }));
bild(16);
fordere(ids.felder.children.length === daten.felder.length, "Felderzahl");
fordere(ids.regler.max === String(Math.floor(dauer)), "Reglerende " + ids.regler.max);
fordere(ids["zeit-text"].textContent === "0 min 00 s", "Startzeit " + ids["zeit-text"].textContent);
klick("b-spiel"); bild(16);
fordere(ids["b-spiel"].textContent === "Pause", "Knopf zeigt Pause");
for (var i = 0; i < 100; i++) { bild(100); }                       // 10 s Echtzeit bei 20× = 200 s Modellzeit
var s = Number(ids.regler.value);
fordere(s >= 190 && s <= 202, "nach 10 s Wiedergabe steht der Regler bei " + s);
klick("b-spiel"); bild(16);
klick("b-vor"); bild(16);
fordere(Number(ids.regler.value) === s + 10, "+10 s");
klick("b-zurueck"); klick("b-zurueck"); bild(16);
fordere(Number(ids.regler.value) === s - 10, "-10 s");
klick("b-anfang"); bild(16);
fordere(Number(ids.regler.value) === 0, "Anfang");
ids.regler.value = String(Math.floor(dauer)); ids.regler.listeners.input.forEach(function (f) { f(); }); bild(16);
klick("b-spiel"); bild(16); bild(100);
fordere(Number(ids.regler.value) < 10, "Abspielen am Ende beginnt von vorn: " + ids.regler.value);
fordere(/Brücke 1: /.test(ids["sr-text"].textContent), "Text für Screenreader");

console.log("Prüfungen: " + pruefungen + ", Fehler: " + fehler.length);
fehler.forEach(function (f) { console.log("  " + f); });
process.exit(fehler.length ? 1 : 0);
