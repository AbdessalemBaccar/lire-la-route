// Builds docs/slides/Lire_la_route.pptx from docs/charts and docs/slides/img.
// Needs pptxgenjs (NODE_PATH) and the pptx skill folder (PPTX_SKILL) for apply_theme.js.
const path = require("path");
const pptxgen = require("pptxgenjs");
const { applyTheme } = require(process.env.PPTX_SKILL + "/scripts/apply_theme.js");

const ROOT = path.resolve(__dirname, "..", "..");
const CH = (f) => path.join(ROOT, "docs", "charts", f);
const IMG = (f) => path.join(ROOT, "docs", "slides", "img", f);

// Dark "night road" theme with a road-sign yellow accent.
const THEME = {
  name: "Lire la route",
  headFontFace: "Segoe UI Semibold",
  bodyFontFace: "Segoe UI",
  colors: {
    dk1: "0F1419", lt1: "FFFFFF", dk2: "1B232C", lt2: "C9D1D9",
    accent1: "F2B705", accent2: "4C9AFF", accent3: "FF7A45", accent4: "2ED3A4",
    accent5: "8B7CF6", accent6: "FF5C5C", hlink: "4C9AFF", folHlink: "8B7CF6",
  },
};
const HEX = THEME.colors;
const MUTED = "8B98A5";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pres.title = "Lire la route";
pres.author = "Abdessalem Baccar, Ahmed Dhouib, Mohammed Amine Neifer";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "TITRE",
  background: { color: HEX.dk1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.0, w: 6.6, h: 1.5,
      fontSize: 66, color: C.background1, align: "left", valign: "bottom", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.7, w: 6.2, h: 1.2,
      fontSize: 22, color: C.accent1, align: "left", valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "SECTION",
  background: { color: HEX.dk1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.7, w: 11.7, h: 1.3,
      fontSize: 48, color: C.background1, align: "left", valign: "bottom", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 4.15, w: 10.5, h: 1.1,
      fontSize: 22, color: C.background2, align: "left", valign: "top", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 12.2, y: 6.95, w: 0.7, h: 0.35, fontSize: 11, color: MUTED, align: "right" },
});
pres.defineSlideMaster({
  title: "CONTENU",
  background: { color: HEX.dk1 },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.62, w: 12.1, h: 0.75,
      fontSize: 28, color: C.background1, align: "left", valign: "top", margin: 0 }, text: "" } },
    { text: { text: "LIRE LA ROUTE", options: { x: 0.6, y: 6.95, w: 4, h: 0.35, fontSize: 10, color: MUTED, charSpacing: 2, margin: 0 } } },
  ],
  slideNumber: { x: 12.2, y: 6.95, w: 0.7, h: 0.35, fontSize: 11, color: MUTED, align: "right" },
});

// ---------- helpers ----------
let section = "", kicker = "", speaker = "Mohammed Amine";
function newSection(title, kick) { section = title; kicker = kick; pres.addSection({ title }); }
function slide(master, title, sub) {
  const s = pres.addSlide({ masterName: master, sectionTitle: section });
  if (master === "CONTENU")
    s.addText(kicker, { x: 0.6, y: 0.3, w: 8, h: 0.3, fontSize: 12, bold: true, color: C.accent1, charSpacing: 2, margin: 0, isTextBox: true });
  s.addText(title, { placeholder: "title" });
  const who = speaker, addNotes = s.addNotes.bind(s);
  s.addNotes = (text) => addNotes(`[Orateur : ${who}]\n${text}`);
  if (sub) s.addText(sub, { placeholder: "body" });
  return s;
}
function panel(s, x, y, w, h, fillHex = HEX.dk2, name = "carte") {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fillHex }, line: { color: fillHex }, rectRadius: 0.18, objectName: name });
}
// Chart on a white rounded card, image sized to keep its aspect ratio.
function chart(s, file, x, y, w, ratio) {
  const pad = 0.15, h = (w - 2 * pad) / ratio + 2 * pad;
  panel(s, x, y, w, h, "FFFFFF", "fond du graphique");
  s.addImage({ path: CH(file), x: x + pad, y: y + pad, w: w - 2 * pad, h: (w - 2 * pad) / ratio, altText: file });
  return h;
}
function stat(s, x, y, w, big, label, color = C.accent1, size = 40) {
  panel(s, x, y, w, 1.75);
  s.addText(big, { x: x + 0.3, y: y + 0.18, w: w - 0.6, h: 0.8, fontSize: size, bold: true, color, margin: 0, valign: "middle", isTextBox: true });
  s.addText(label, { x: x + 0.3, y: y + 0.98, w: w - 0.6, h: 0.65, fontSize: 13, color: C.background2, margin: 0, valign: "top", isTextBox: true });
}
function bullets(s, items, x, y, w, h, size = 16) {
  s.addText(items.map((t, i) => ({ text: t, options: { bullet: { indent: 18 }, breakLine: i < items.length - 1 } })),
    { x, y, w, h, fontSize: size, color: C.background2, valign: "top", paraSpaceAfter: 10, margin: 0, isTextBox: true });
}
function note(s, text, y = 6.35, x = 0.6, w = 12.1) {
  s.addText(text, { x, y, w, h: 0.4, fontSize: 13, italic: true, color: MUTED, margin: 0, isTextBox: true });
}
const R_STD = 10 / 5.5, R_WIDE = 14 / 5.5, R_WIDE6 = 14 / 6, R_PC = 12 / 5;
// Chart left + two stat cards right (the most common content layout)
function chartWithStats(s, file, ratio, a, b) {
  chart(s, file, 0.6, 1.6, 8.5, ratio);
  stat(s, 9.4, 1.6, 3.3, a[0], a[1], a[2] || C.accent1, a[3]);
  stat(s, 9.4, 3.6, 3.3, b[0], b[1], b[2] || C.accent2, b[3]);
}


const fs = require("fs");
function signImg(s, cls, x, y, size) {
  const dir = path.join(ROOT, "data", "wikimedia");
  const f = fs.readdirSync(dir).find((n) => n.startsWith(cls + "__"));
  s.addImage({ path: path.join(dir, f), x, y, w: size, h: size, sizing: { type: "contain", w: size, h: size }, altText: cls });
}
// Simple native chart with large labels on a white card.
function bars(s, x, y, w, h, title, labels, series, o = {}) {
  panel(s, x, y, w, h, "FFFFFF", "fond du graphique");
  s.addChart(pres.charts.BAR, series.map(([name, values]) => ({ name, labels, values })), {
    x: x + 0.1, y: y + 0.1, w: w - 0.2, h: h - 0.2, barDir: o.dir || "col",
    showTitle: true, title, titleFontSize: 16, titleColor: "1B232C", titleFontFace: "+mn-lt",
    chartColors: o.colors || ["257DE0", "F47230", "00B894", "AAB4BA"],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 15, dataLabelColor: "1B232C",
    dataLabelFormatCode: o.fmt || "0", dataLabelFontFace: "+mn-lt",
    catAxisLabelFontSize: 14, catAxisLabelColor: "1B232C", catAxisLabelFontFace: "+mn-lt",
    catAxisOrientation: (o.dir === "bar") ? "maxMin" : "minMax",
    valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" }, valAxisMinVal: 0,
    barGapWidthPct: 60, showLegend: series.length > 1, legendPos: "b", legendFontSize: 14, legendFontFace: "+mn-lt",
  });
}

// ================= 1. Titre =================
newSection("Introduction", "01 · INTRODUCTION");
let s = slide("TITRE", "Lire la route", "Reconnaissance des panneaux de signalisation tunisiens avec YOLO11");
s.addText([
  { text: "Abdessalem Baccar", options: { breakLine: true } },
  { text: "Ahmed Dhouib", options: { breakLine: true } },
  { text: "Mohammed Amine Neifer" },
], { x: 0.8, y: 5.1, w: 6, h: 1.3, fontSize: 16, color: C.background2, margin: 0, paraSpaceAfter: 4, isTextBox: true });
panel(s, 7.75, 1.2, 5.0, 5.1, HEX.dk2, "cadre photo");
s.addImage({ path: IMG("app_jour.jpg"), x: 7.9, y: 1.35, w: 4.7, h: 4.8, sizing: { type: "cover", w: 4.7, h: 4.8 }, altText: "Détection de panneaux sur une route de Tunis" });
s.addNotes("Bonjour. Nous présentons « Lire la route » : un assistant qui voit les panneaux de signalisation tunisiens avec une caméra, les reconnaît, et les annonce au conducteur à voix haute en arabe. Il fonctionne sur PC et sur un Raspberry Pi 5 simulé.");

// ---- Plan
s = slide("CONTENU", "Plan de la présentation");
[["01", "Le problème et notre solution"], ["02", "Le modèle et les données"], ["03", "Du PC au Raspberry Pi"], ["04", "L'application et les résultats"]].forEach(([n, l], i) => {
  const y = 1.6 + i * 1.2;
  panel(s, 0.6, y, 12.1, 1.0);
  s.addText(n, { x: 0.95, y, w: 1.2, h: 1.0, fontSize: 30, bold: true, color: C.accent1, valign: "middle", margin: 0, isTextBox: true });
  s.addText(l, { x: 2.3, y, w: 10, h: 1.0, fontSize: 22, color: C.background1, valign: "middle", margin: 0, isTextBox: true });
});
s.addNotes("Voici notre plan : d'abord le problème et notre solution, puis le modèle et les données, ensuite le passage sur Raspberry Pi, et enfin l'application et les résultats.");

// ---- Problème
s = slide("CONTENU", "Sur la route, un panneau raté peut coûter cher");
[["Inattention", "Le conducteur regarde le trafic, son GPS ou son passager, et le panneau passe sans être vu.", HEX.accent3],
 ["Visibilité", "De nuit, à contre-jour ou à moitié caché par un arbre, un panneau est facile à manquer.", HEX.accent1],
 ["Accès", "Les aides à la conduite sont surtout dans les voitures récentes et parlent rarement arabe.", HEX.accent2],
].forEach(([head, text, col], i) => {
  const x = 0.6 + i * 4.15;
  panel(s, x, 1.75, 3.85, 3.4);
  s.addShape(pres.shapes.OVAL, { x: x + 0.35, y: 2.1, w: 0.65, h: 0.65, fill: { color: col }, line: { color: col } });
  s.addText(head, { x: x + 0.35, y: 3.0, w: 3.2, h: 0.5, fontSize: 22, bold: true, color: C.background1, margin: 0, isTextBox: true });
  s.addText(text, { x: x + 0.35, y: 3.6, w: 3.15, h: 1.35, fontSize: 15, color: C.background2, margin: 0, valign: "top", isTextBox: true });
});
panel(s, 0.6, 5.4, 12.1, 0.95);
s.addText("Notre idée : une caméra et un petit ordinateur pas cher qui lisent les panneaux à voix haute, en arabe.", { x: 0.95, y: 5.4, w: 11.4, h: 0.95, fontSize: 18, bold: true, color: C.accent1, valign: "middle", margin: 0, isTextBox: true });
s.addNotes("Pourquoi ce projet ? Un conducteur peut rater un panneau parce qu'il est distrait, ou parce que le panneau est mal visible. Les voitures récentes ont parfois une aide, mais pas la plupart des voitures, et rarement en arabe. Notre idée : une solution peu chère qui annonce les panneaux à voix haute.");

// ================= 2. Objectif =================
s = slide("CONTENU", "Le conducteur rate des panneaux, l'assistant les lit pour lui");
[["01", "Voir", "Une caméra filme la route. YOLO11n trouve les panneaux dans chaque image et reconnaît 63 types.", HEX.accent2],
 ["02", "Confirmer", "Un suivi garde chaque panneau d'une image à l'autre. On annonce seulement un panneau vu de façon stable.", HEX.accent1],
 ["03", "Annoncer", "Une voix dit le panneau en arabe, l'écran l'affiche, la limite de vitesse reste visible.", HEX.accent4],
].forEach(([n, head, text, col], i) => {
  const x = 0.6 + i * 4.15;
  panel(s, x, 1.75, 3.85, 4.4);
  s.addText(n, { x: x + 0.35, y: 2.05, w: 2, h: 0.9, fontSize: 44, bold: true, color: col, margin: 0, isTextBox: true });
  s.addText(head, { x: x + 0.35, y: 3.05, w: 3.2, h: 0.55, fontSize: 24, bold: true, color: C.background1, margin: 0, isTextBox: true });
  s.addText(text, { x: x + 0.35, y: 3.7, w: 3.15, h: 2.2, fontSize: 15, color: C.background2, margin: 0, valign: "top", isTextBox: true });
});
s.addNotes("Notre objectif : aider le conducteur. Trois étapes : voir le panneau, confirmer qu'il est bien là, puis l'annoncer. Le modèle connaît 63 types de panneaux. Le suivi évite d'annoncer une erreur d'une seule image.");

// ================= 3. Schéma =================
s = slide("CONTENU", "De la caméra à la voix : cinq étapes par image");
const steps = [
  ["Caméra", "camera.py", "Garde toujours l'image la plus récente", HEX.lt2],
  ["Détection", "main.py", "YOLO11n trouve et classe les panneaux", HEX.accent2],
  ["Suivi", "signs.py", "Relie les boîtes d'une image à l'autre (recouvrement ou centres proches)", HEX.accent2],
  ["Alertes", "signs.py", "Confirme après 0,3 s, évite les répétitions", HEX.accent2],
  ["Voix + écran", "voice.py · ar_text.py", "Annonce en arabe, texte et limite à l'écran", HEX.accent4],
];
const bw = 2.2, gap = 0.275, x0 = 0.6;
steps.forEach(([t, f, d, col], i) => {
  const x = x0 + i * (bw + gap);
  panel(s, x, 1.85, bw, 3.9);
  s.addShape(pres.shapes.OVAL, { x: x + 0.3, y: 2.15, w: 0.6, h: 0.6, fill: { color: col }, line: { color: col } });
  s.addText(String(i + 1), { x: x + 0.3, y: 2.15, w: 0.6, h: 0.6, fontSize: 18, bold: true, color: HEX.dk1, align: "center", valign: "middle", margin: 0, isTextBox: true });
  s.addText(t, { x: x + 0.3, y: 2.95, w: bw - 0.5, h: 0.5, fontSize: 20, bold: true, color: C.background1, margin: 0, isTextBox: true });
  s.addText(f, { x: x + 0.3, y: 3.45, w: bw - 0.5, h: 0.4, fontSize: 12, color: C.accent1, margin: 0, isTextBox: true });
  s.addText(d, { x: x + 0.3, y: 3.95, w: bw - 0.5, h: 1.6, fontSize: 14, color: C.background2, margin: 0, valign: "top", isTextBox: true });
  if (i < steps.length - 1)
    s.addShape(pres.shapes.RIGHT_ARROW, { x: x + bw + 0.04, y: 3.65, w: gap - 0.08, h: 0.3, fill: { color: HEX.accent1 }, line: { color: HEX.accent1 } });
});
note(s, "Même programme sur PC (carte graphique) et sur Raspberry Pi 5 simulé (4 cœurs limités, modèle INT8).", 6.1);
s.addNotes("Voici le chemin d'une image. La caméra donne une image, YOLO11n trouve les panneaux, le suivi les relie d'une image à l'autre, la gestion des alertes décide quand parler, et la voix annonce en arabe. Le même code tourne sur PC et sur le Pi simulé ; seul le modèle change.");

// ---- YOLO
newSection("Modèle et données", "02 · MODÈLE ET DONNÉES");
s = slide("CONTENU", "YOLO regarde l'image une seule fois");
[["1", "Une image entre", "La photo de la route est redimensionnée, par exemple en 640 px."],
 ["2", "Un seul passage", "Le réseau repère les formes et les couleurs sur toute l'image en même temps."],
 ["3", "Des boîtes sortent", "Pour chaque panneau : sa position, son nom et un score de confiance."],
].forEach(([n, head, text], i) => {
  const x = 0.6 + i * 4.15;
  panel(s, x, 1.75, 3.85, 2.9);
  s.addText(n, { x: x + 0.35, y: 1.95, w: 1, h: 0.75, fontSize: 36, bold: true, color: C.accent1, margin: 0, isTextBox: true });
  s.addText(head, { x: x + 0.35, y: 2.8, w: 3.2, h: 0.45, fontSize: 20, bold: true, color: C.background1, margin: 0, isTextBox: true });
  s.addText(text, { x: x + 0.35, y: 3.35, w: 3.15, h: 1.15, fontSize: 15, color: C.background2, margin: 0, valign: "top", isTextBox: true });
  if (i < 2) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 3.88, y: 3.05, w: 0.24, h: 0.3, fill: { color: HEX.accent1 }, line: { color: HEX.accent1 } });
});
[["YOLO", "« You Only Look Once » : très rapide, adapté à la vidéo"], ["11n", "version « nano », la plus petite de YOLO11"], ["2,6 M", "de paramètres : tient sur un Raspberry Pi"]].forEach(([b, l], i) => stat(s, 0.6 + i * 4.15, 4.9, 3.85, b, l, C.accent2, 30));
s.addNotes("YOLO veut dire « You Only Look Once » : le réseau regarde l'image une seule fois et donne directement les boîtes, les noms et la confiance. D'autres méthodes cherchent d'abord des zones puis les classent, ce qui est plus lent. Nous avons pris la plus petite version, nano, pour qu'elle tourne sur un Raspberry Pi.");

// ================= 4. Données =================
s = slide("CONTENU", "Trois sources de données pour coller aux routes tunisiennes");
[["StreetSignSet", "Jeu public de départ : 63 classes de panneaux, photos de jour", C.accent2],
 ["Routes de Tunis", "Images de vidéos de conduite tunisiennes, étiquetées par nous, de jour et de nuit", C.accent1],
 ["Synthétiques", "Dessins de panneaux (Wikimedia) collés sur des routes : perspective, nuit, flou", C.accent4],
].forEach(([b, l, col], i) => stat(s, 0.6 + i * 4.15, 1.7, 3.85, b, l, col, 26));
panel(s, 0.6, 3.75, 12.1, 2.45);
bullets(s, [
  "Découpage dans le temps : le test tunisien vient de la fin des vidéos, jamais vue à l'entraînement",
  "Les images synthétiques couvrent les panneaux rares, peu présents dans les vidéos",
  "Dessins Wikimedia sous licence CC BY-SA, attributions dans data/wikimedia/licences.csv",
], 0.95, 4.05, 8.3, 2.0, 15);
["prio_stop", "forb_speed_over_50", "warn_children"].forEach((c, i) => { panel(s, 9.45 + i * 1.07, 4.45, 0.98, 0.98, "FFFFFF", "fond panneau"); signImg(s, c, 9.52 + i * 1.07, 4.52, 0.84); });
note(s, "Dessins : Wikimedia Commons", 5.55, 9.45, 3.1);
s.addNotes("Le premier modèle n'avait vu que StreetSignSet, des photos de jour. Sur les routes tunisiennes, surtout de nuit, il se trompait. Nous avons ajouté des images tunisiennes étiquetées et des images synthétiques. Important : le test tunisien vient de la fin des vidéos, pour que le modèle ne l'ait jamais vu.");

// ================= 5. Classes =================
s = slide("CONTENU", "Les 63 classes : on a remplacé la tête du modèle, pas tout le réseau");
[["80", "classes COCO (voitures, personnes…) du YOLO11n pré-entraîné", C.background2],
 ["63", "classes de panneaux StreetSignSet : nouvelle tête de sortie, entraînée", C.accent1],
 ["63", "mêmes classes, réentraînement avec les images tunisiennes", C.accent4],
].forEach(([b, l, col], i) => {
  const x = 0.6 + i * 4.15;
  stat(s, x, 1.75, 3.85, b, l, col, 44);
  if (i < 2) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 3.88, y: 2.47, w: 0.24, h: 0.3, fill: { color: HEX.accent1 }, line: { color: HEX.accent1 } });
});
panel(s, 0.6, 3.85, 12.1, 2.35);
bullets(s, [
  "Le corps du réseau garde ce qu'il a appris sur COCO : contours, formes, couleurs",
  "Seule la dernière couche est refaite pour sortir 63 classes au lieu de 80 (apprentissage par transfert)",
  "Le réentraînement tunisien part du modèle 63 classes : aucune classe ajoutée ni supprimée",
], 0.95, 4.15, 11.4, 1.9, 16);
s.addNotes("Le YOLO11n de départ est pré-entraîné sur COCO, 80 classes d'objets courants. Nous gardons tout le réseau qui extrait les formes et les couleurs, et nous remplaçons seulement la tête de sortie par 63 classes de panneaux : c'est l'apprentissage par transfert. Ensuite, le réentraînement tunisien garde exactement les mêmes 63 classes ; il ajoute seulement des images.");

// ---- Stop
s = slide("CONTENU", "Le panneau STOP tunisien : comment le modèle l'a appris");
panel(s, 0.6, 1.6, 6.4, 3.75);
s.addImage({ path: IMG("stop_tunis.jpg"), x: 0.75, y: 1.75, w: 6.1, h: 6.1 * 9 / 16, altText: "Panneau stop tunisien annoncé sur une route de Tunis" });
panel(s, 7.3, 1.6, 5.4, 3.75);
bullets(s, [
  "Transfert : le réseau connaissait déjà formes et couleurs",
  "254 exemples de stop dans StreetSignSet",
  "36 images synthétiques avec le stop tunisien « قف »",
  "3 images réelles de Tunis en plus",
  "Variations de lumière, taille et angle pendant l'entraînement",
  "Octogone rouge : une forme unique, difficile à confondre",
], 7.6, 1.85, 4.85, 3.4, 15);
panel(s, 0.6, 5.55, 12.1, 0.8);
s.addText("Résultat : reconnu sur la route et sur la vidéo test. Le score de 100 % ne porte que sur 4 images de test.", { x: 0.95, y: 5.55, w: 11.4, h: 0.8, fontSize: 15, color: C.accent1, valign: "middle", margin: 0, isTextBox: true });
s.addNotes("Le stop tunisien est difficile parce qu'il est écrit en arabe, « قف », alors que le jeu public contient surtout des panneaux étrangers. Trois choses nous ont aidés. D'abord le transfert d'apprentissage. Ensuite 254 exemples de stop, dont la forme octogonale rouge est unique. Enfin nous avons fabriqué 36 images synthétiques avec le dessin tunisien, plus quelques images réelles. Soyons honnêtes : notre jeu de test ne contient que 4 images de stop, donc 100 % ne veut pas dire parfait.");

// ---- Métriques
s = slide("CONTENU", "Comment on mesure la qualité du modèle");
[["Précision", "Quand le modèle annonce un panneau, a-t-il raison ?", "8 bonnes alertes sur 10 = 80 %", HEX.accent2],
 ["Rappel", "Parmi les panneaux présents, combien en trouve-t-il ?", "7 trouvés sur 10 = 70 %", HEX.accent1],
 ["mAP50", "Une note globale qui combine les deux, moyennée sur les 63 classes.", "Boîte juste si elle recouvre au moins 50 %", HEX.accent4],
 ["mAP50-95", "La même note, mais la boîte doit être de plus en plus précise.", "Plus sévère, donc plus basse", HEX.accent3],
].forEach(([head, text, ex, col], i) => {
  const x = 0.6 + (i % 2) * 6.15, y = 1.65 + Math.floor(i / 2) * 2.4;
  panel(s, x, y, 5.95, 2.2);
  s.addText(head, { x: x + 0.35, y: y + 0.2, w: 5.2, h: 0.5, fontSize: 22, bold: true, color: col, margin: 0, isTextBox: true });
  s.addText(text, { x: x + 0.35, y: y + 0.8, w: 5.25, h: 0.75, fontSize: 16, color: C.background1, margin: 0, valign: "top", isTextBox: true });
  s.addText(ex, { x: x + 0.35, y: y + 1.62, w: 5.25, h: 0.4, fontSize: 13, italic: true, color: MUTED, margin: 0, isTextBox: true });
});
s.addNotes("Avant les résultats, quatre mots. La précision : quand le modèle parle, a-t-il raison ? Le rappel : combien de panneaux trouve-t-il ? Le mAP50 résume les deux sur toutes les classes, entre 0 et 1. Le mAP50-95 est plus sévère sur la position de la boîte.");
speaker = "Ahmed";

// ================= 6. Entraînement =================
s = slide("CONTENU", "L'entraînement converge en 20 époques");
chartWithStats(s, "01_training_curves.png", R_STD,
  ["0,82", "mAP50 en validation du modèle réentraîné"],
  ["≈ 75 min", "20 époques de 3,7 min sur une GTX 1650", C.accent3]);
s.addNotes("Ce graphique montre la précision en validation à chaque époque. La courbe verte, le modèle réentraîné, monte vite puis se stabilise vers 0,82. Pour le premier modèle, seules les dernières époques faites sur ce PC sont enregistrées.");

// ================= 7. Avant / après =================
s = slide("CONTENU", "Le réentraînement améliore les deux jeux de test");
chartWithStats(s, "02_old_vs_retrained.png", R_STD,
  ["+22 %", "mAP50 sur les routes tunisiennes (0,39 → 0,47)", C.accent3],
  ["+5 %", "mAP50 sur StreetSignSet (0,76 → 0,81) : rien n'est perdu"]);
s.addNotes("Le point clé : en ajoutant des données tunisiennes, le modèle progresse sur les routes tunisiennes, de 0,39 à 0,47, et il progresse aussi sur le jeu d'origine. Il n'a donc rien oublié. Le score tunisien reste plus bas car ces images sont beaucoup plus difficiles : nuit, panneaux petits et lointains.");

// ================= 8. Taille d'entrée =================
s = slide("CONTENU", "Des images plus petites vont plus vite mais perdent en précision");
s.hidden = true; // masquée pour tenir en 15 minutes
chart(s, "03_input_size.png", 0.6, 1.6, 8.5, R_STD);
panel(s, 9.4, 1.6, 3.3, 4.65);
bullets(s, [
  "En 416 px, le calcul est environ 2 fois plus léger",
  "Modèle 640 exécuté en 416 : mAP50 de 0,76 à 0,67",
  "Entraîné directement en 416 : 0,70",
  "Pour le Pi : 512 px, un compromis",
], 9.7, 1.9, 2.8, 4.2, 15);
s.addNotes("Plus l'image d'entrée est petite, plus c'est rapide, mais les panneaux lointains deviennent trop petits. Entraîner en 416 aide un peu. Pour le Pi, nous avons finalement choisi 512 px.");

// ---- Comparaison
s = slide("CONTENU", "Pourquoi YOLO11n et pas un autre détecteur ?");
const det4 = ["YOLO11n", "YOLOv8n", "SSD300", "Faster R-CNN"];
bars(s, 0.6, 1.6, 5.95, 4.5, "Précision sur COCO (mAP50-95)", det4, [["mAP", [39.5, 37.3, 25.1, 37.0]]], { fmt: "0.0", colors: ["257DE0"] });
bars(s, 6.75, 1.6, 5.95, 4.5, "Taille (millions de paramètres)", det4, [["Paramètres", [2.6, 3.2, 35.6, 41.8]]], { fmt: "0.0", colors: ["F47230"] });
note(s, "Chiffres publiés par Ultralytics et PyTorch sur le jeu COCO. Nous n'avons pas entraîné les trois autres.", 6.35);
s.addNotes("Ces chiffres ne viennent pas de nous : ce sont les résultats publiés sur COCO. YOLO11n est le plus précis des quatre et aussi le plus petit : environ 16 fois moins de paramètres que Faster R-CNN. C'est ce qui permet de le faire tourner sur un Raspberry Pi.");

// ================= 9. Section alléger =================
newSection("Du PC au Raspberry Pi", "03 · DU PC AU RASPBERRY PI");
s = slide("SECTION", "Faire tenir le modèle dans une voiture",
  "Un PC est trop gros pour la voiture. Un Raspberry Pi est petit et pas cher, mais beaucoup plus faible.");
s.addText("03", { x: 0.8, y: 1.2, w: 3, h: 1.3, fontSize: 80, bold: true, color: C.accent1, margin: 0, isTextBox: true });
s.addNotes("Jusqu'ici, tout tournait sur un PC. Mais on ne met pas un PC dans une voiture. On veut un Raspberry Pi : un petit ordinateur de la taille d'une carte bancaire. Le problème : il est beaucoup plus faible. Nous l'avons simulé sur notre PC.");

// ---- Le problème
s = slide("CONTENU", "Le problème : sur le Pi, le modèle est trop lent");
[["PC", "29", "images analysées par seconde", "La vidéo est fluide : aucun panneau n'échappe.", C.accent4],
 ["Raspberry Pi (simulé)", "3", "images analysées par seconde", "La voiture avance entre deux images : des panneaux sont ratés.", C.accent6],
].forEach(([who, n, unit, text, col], i) => {
  const x = 0.6 + i * 6.15;
  panel(s, x, 1.7, 5.95, 4.5);
  s.addText(who, { x, y: 1.95, w: 5.95, h: 0.5, fontSize: 22, bold: true, color: C.background1, align: "center", margin: 0, isTextBox: true });
  s.addText(n, { x, y: 2.5, w: 5.95, h: 1.75, fontSize: 110, bold: true, color: col, align: "center", valign: "middle", margin: 0, isTextBox: true });
  s.addText(unit, { x, y: 4.3, w: 5.95, h: 0.4, fontSize: 18, color: C.background2, align: "center", margin: 0, isTextBox: true });
  s.addText(text, { x: x + 0.4, y: 5.0, w: 5.15, h: 0.9, fontSize: 16, color: C.background2, align: "center", valign: "top", margin: 0, isTextBox: true });
});
s.addNotes("Voici le problème en deux chiffres. Sur le PC, le modèle analyse 29 images par seconde. Sur le Pi, sans rien changer, seulement 3. Entre deux images, la voiture a avancé de plusieurs mètres, et on rate des panneaux.");

// ---- La solution
s = slide("CONTENU", "La solution : alléger le modèle de deux façons");
[["1", "Compresser le modèle", "Le modèle est fait de millions de nombres. On les écrit avec moins de précision (8 bits au lieu de 32).", "Comme réduire le poids d'une photo : presque la même image, fichier plus léger.", "Précision presque identique", C.accent2],
 ["2", "Donner des images plus petites", "Au lieu d'analyser une image de 640 pixels de large, le modèle en analyse une plus petite.", "Moins de pixels à regarder, donc moins de calcul.", "Un peu moins bon pour les panneaux lointains", C.accent1],
].forEach(([n, head, what, like, cost, col], i) => {
  const x = 0.6 + i * 6.15;
  panel(s, x, 1.7, 5.95, 4.5);
  s.addText(n, { x: x + 0.4, y: 1.9, w: 1, h: 0.8, fontSize: 44, bold: true, color: col, margin: 0, isTextBox: true });
  s.addText(head, { x: x + 0.4, y: 2.8, w: 5.15, h: 0.5, fontSize: 22, bold: true, color: C.background1, margin: 0, isTextBox: true });
  s.addText(what, { x: x + 0.4, y: 3.45, w: 5.15, h: 1.0, fontSize: 16, color: C.background2, valign: "top", margin: 0, isTextBox: true });
  s.addText(like, { x: x + 0.4, y: 4.55, w: 5.15, h: 0.75, fontSize: 15, italic: true, color: MUTED, valign: "top", margin: 0, isTextBox: true });
  s.addText(cost, { x: x + 0.4, y: 5.5, w: 5.15, h: 0.4, fontSize: 15, bold: true, color: col, margin: 0, isTextBox: true });
});
s.addNotes("Nous gardons le bon modèle entraîné sur PC, et nous l'allégeons. Première façon : le compresser. On écrit ses nombres avec moins de précision, comme quand on compresse une photo. Deuxième façon : lui donner des images plus petites, donc moins de calcul.");

// ---- Résultat vitesse
s = slide("CONTENU", "Résultat : presque 5 fois plus rapide sur le Pi");
bars(s, 0.6, 1.6, 8.5, 4.6, "Images analysées par seconde sur le Pi", ["Au départ", "Compressé", "Compressé + images plus petites"], [["Images par seconde", [3.1, 6.2, 14.5]]], { fmt: "0.0", colors: ["257DE0"] });
stat(s, 9.4, 1.6, 3.3, "× 2", "rien qu'en compressant le modèle", C.accent2);
stat(s, 9.4, 3.6, 3.3, "× 4,7", "avec en plus des images plus petites (416 px)", C.accent1);
note(s, "Version finale : images de 512 px, un compromis pour mieux voir les panneaux lointains (7,8 images/s dans l'application).");
s.addNotes("On part de 3 images par seconde. En compressant, on double. En réduisant aussi la taille des images, on arrive à 14,5. Pour la version finale, nous prenons des images un peu plus grandes, 512 pixels : c'est un peu plus lent, environ 8 images par seconde, mais le Pi voit mieux les panneaux lointains.");

// ---- Le suivi
s = slide("CONTENU", "Deuxième problème : le Pi « perdait » les panneaux");
const sq = (x, y, col, label) => {
  s.addShape(pres.shapes.RECTANGLE, { x, y, w: 0.8, h: 0.8, fill: { color: col, transparency: 55 }, line: { color: col, width: 2 } });
  s.addText(label, { x: x - 0.3, y: y + 0.85, w: 1.4, h: 0.3, fontSize: 12, color: C.background2, align: "center", margin: 0, isTextBox: true });
};
[["Sur le PC", "Le panneau bouge peu entre deux images : on voit que c'est le même.", 0.5, HEX.accent4],
 ["Sur le Pi, avant", "Il y a moins d'images, le panneau « saute » : le programme croit voir un nouveau panneau et n'annonce rien.", 2.3, HEX.accent6],
 ["Sur le Pi, corrigé", "Si le nouveau panneau est tout près de l'ancien, c'est le même.", 2.3, HEX.accent1],
].forEach(([head, text, jump, col], i) => {
  const x = 0.6 + i * 4.15;
  panel(s, x, 1.7, 3.85, 3.5);
  s.addText(head, { x: x + 0.3, y: 1.9, w: 3.25, h: 0.45, fontSize: 19, bold: true, color: C.background1, margin: 0, isTextBox: true });
  sq(x + 0.4, 2.55, col, "image 1");
  sq(x + 0.4 + Math.min(jump, 1.9), 2.55, col, "image 2");
  s.addText(text, { x: x + 0.3, y: 3.9, w: 3.25, h: 1.15, fontSize: 14, color: C.background2, valign: "top", margin: 0, isTextBox: true });
});
stat(s, 3.0, 5.35, 3.6, "4", "alertes avant la correction", C.accent6, 34);
stat(s, 6.75, 5.35, 3.6, "27", "alertes avec la version finale", C.accent4, 34);
s.addNotes("Même plus rapide, le Pi n'annonçait presque rien : 4 alertes sur une vidéo. Pourquoi ? Avant d'annoncer un panneau, le programme veut le voir sur plusieurs images. Sur le PC, le panneau bouge très peu d'une image à l'autre. Sur le Pi, il saute plus loin, et le programme croyait que c'était un autre panneau. Nous avons changé la règle : s'il est tout près, c'est le même. Avec cette correction et le modèle final, on passe de 4 à 27 alertes.");

// ---- Bilan
s = slide("CONTENU", "Bilan : le Pi fait le travail, un peu moins bien que le PC");
bars(s, 0.6, 1.6, 4.15, 4.6, "Images par seconde", ["PC", "Pi"], [["Images/s", [29, 7.8]]], { colors: ["257DE0"], fmt: "0.#" });
bars(s, 4.95, 1.6, 4.15, 4.6, "Alertes sur la même vidéo", ["PC", "Pi"], [["Alertes", [57, 27]]], { colors: ["F47230"] });
stat(s, 9.4, 1.6, 3.3, "24 / 27", "alertes du Pi que le PC donne aussi : elles sont fiables", C.accent4);
stat(s, 9.4, 3.6, 3.3, "≈ 1 / 2", "le Pi annonce environ la moitié de ce qu'annonce le PC", C.accent3);
note(s, "Raspberry Pi simulé sur PC : nous n'avons pas encore testé sur un vrai appareil.");
s.addNotes("Pour résumer : le Pi est environ quatre fois plus lent que le PC et donne à peu près la moitié des alertes. Mais quand il parle, il dit presque toujours la même chose que le PC. C'est suffisant pour un prototype, sachant que le Pi est simulé.");

// ---- diapositives masquées (détails, si le professeur demande)
s = slide("CONTENU", "Le Pi annonce presque autant de panneaux que le PC");
s.hidden = true;
chart(s, "06_pi_run_slideshow.png", 1.165, 1.6, 11.0, R_WIDE);
note(s, "Diaporama de test avec 44 panneaux connus.");
s.addNotes("Détail : sur un diaporama de 44 panneaux connus, le Pi en annonce à peu près autant que le PC.");
s = slide("CONTENU", "À faible vitesse, la distance des centres garde le panneau");
s.hidden = true;
chart(s, "09_tracker_variants.png", 2.4, 1.6, 8.5, R_STD);
s.addNotes("Détail : les mêmes détections rejouées avec quatre règles de suivi différentes.");

speaker = "Abdessalem";
// ================= 16. Application =================
newSection("Application et résultats", "04 · APPLICATION ET RÉSULTATS");
s = slide("CONTENU", "L'application : choisir sa configuration, puis rouler");
panel(s, 0.6, 1.6, 5.6, 4.7);
s.addImage({ path: IMG("launcher.png"), x: 0.75, y: 1.75, w: 5.3, h: 5.3 * 911 / 1135, altText: "Lanceur de l'application" });
panel(s, 6.5, 1.6, 6.2, 3.65);
s.addImage({ path: IMG("app_jour.jpg"), x: 6.65, y: 1.75, w: 5.9, h: 5.9 * 720 / 1280, altText: "Détection de jour : sens interdit et obligation à droite" });
s.addText([
  { text: "Lanceur  ", options: { bold: true, color: C.accent1 } }, { text: "webcam ou vidéo, PC ou Pi simulé, modèle, langue, voix", options: { breakLine: true } },
  { text: "Détection  ", options: { bold: true, color: C.accent1 } }, { text: "panneaux encadrés, alerte en arabe, limite de vitesse en haut à droite" },
], { x: 6.5, y: 5.4, w: 6.2, h: 0.95, fontSize: 14, color: C.background2, margin: 0, valign: "top", paraSpaceAfter: 4, isTextBox: true });
note(s, "Vidéos : chaîne YouTube Tunisian Roads, utilisées seulement pour des tests en local.", 6.45);
s.addNotes("Voici l'application. À gauche, le lanceur : on choisit la source, la machine, le modèle, la langue, puis on clique sur Démarrer. À droite, une image réelle à Tunis : le sens interdit et l'obligation de passer à droite sont encadrés, l'alerte s'affiche et se prononce en arabe, et la limite de 30 reste affichée.");

// ================= 17. Vidéo =================
s = slide("CONTENU", "Démonstration : 26 secondes sur une route de Tunis");
panel(s, 2.315, 1.5, 8.7, 5.025);
s.addMedia({ type: "video", path: IMG("demo_jour_son.mp4"), cover: "data:image/jpeg;base64," + require("fs").readFileSync(IMG("demo_poster.jpg")).toString("base64"), x: 2.465, y: 1.65, w: 8.4, h: 8.4 * 9 / 16, objectName: "vidéo de démonstration" });
note(s, "Modèle réentraîné, 960 px, sur PC. Cliquez sur la vidéo pour la lancer. Source : Tunisian Roads (YouTube).", 6.58, 2.315, 8.7);
s.addNotes("Voici l'application en marche sur une vidéo de jour qu'elle n'a jamais vue. Regardez : passage piéton, limite 30, obligation à droite, sens interdit, cédez le passage. Chaque panneau est encadré, puis annoncé en arabe en bas de l'écran, et la limite de vitesse reste en haut à droite.");

// ================= 18. Nuit =================
s = slide("CONTENU", "De nuit : plus d'alertes correctes, aucune fausse alarme");
s.hidden = true; // masquée pour tenir en 15 minutes
chartWithStats(s, "07_night_clip.png", R_STD,
  ["7 / 0", "correctes / fausses, réentraîné en 960 px", C.accent4],
  ["4 / 5", "correctes / fausses, premier modèle", C.accent3]);
note(s, "Vérifié à la main sur une vidéo de nuit.", 5.6, 9.4, 3.3);
s.addNotes("Sur une vidéo de nuit jamais vue, le premier modèle donnait 5 fausses alertes, des lumières prises pour des panneaux. Le modèle réentraîné en 960 px donne 7 alertes correctes et aucune fausse. Ces chiffres sont vérifiés à la main sur une vidéo. La nuit reste le cas le plus difficile.");

// ---- Test 63
s = slide("CONTENU", "Test des 63 panneaux : ce qui passe et ce qui coince");
bars(s, 0.6, 1.6, 6.6, 4.6, "Résultat pour les 63 panneaux", ["Correct", "Correct + fausse alerte", "Mauvais nom", "Non détecté"], [["Panneaux", [37, 10, 5, 11]]], { dir: "bar", colors: ["257DE0"] });
panel(s, 7.45, 1.6, 5.25, 4.6);
s.addText("Exemples de confusions", { x: 7.75, y: 1.8, w: 4.7, h: 0.4, fontSize: 18, bold: true, color: C.accent3, margin: 0, isTextBox: true });
[["forb_speed_over_10", "forb_speed_over_110"], ["forb_speed_over_30", "forb_speed_over_90"], ["warn_children", "warn_crosswalk"]].forEach(([a, b], i) => {
  const y = 2.4 + i * 1.2;
  [[a, 8.0], [b, 11.0]].forEach(([c, x]) => { panel(s, x, y, 1.05, 1.05, "FFFFFF", "fond panneau"); signImg(s, c, x + 0.08, y + 0.08, 0.89); });
  s.addText("lu comme →", { x: 9.15, y, w: 1.75, h: 1.05, fontSize: 14, color: C.background2, align: "center", valign: "middle", margin: 0, isTextBox: true });
});
note(s, "Vidéo faite de dessins propres : elle montre les confusions, pas la précision sur la route. Dessins : Wikimedia Commons.", 6.4);
s.addNotes("Nous avons fabriqué une vidéo qui montre les 63 panneaux un par un. 37 sont reconnus sans erreur, 10 sont reconnus mais avec une fausse alerte en plus, 5 reçoivent un mauvais nom et 11 ne sont pas détectés. Les confusions typiques : les chiffres des limitations, surtout quand le panneau est petit.");

// ================= 19. Limites =================
s = slide("CONTENU", "Limites et suite");
bars(s, 0.6, 1.6, 7.7, 4.65, "Les 5 panneaux les plus difficiles (score sur 1)", ["Virage serré à droite", "Tourner à droite", "Limite 60", "Limite 110", "Virage serré à gauche"], [["AP50", [0, 0.10, 0.20, 0.22, 0.33]]], { dir: "bar", fmt: "0.00", colors: ["F47230"] });
panel(s, 8.6, 1.6, 4.1, 2.25);
s.addText("Limites", { x: 8.9, y: 1.8, w: 3.5, h: 0.4, fontSize: 18, bold: true, color: C.accent3, margin: 0, isTextBox: true });
bullets(s, ["Petits panneaux ronds rouges, de nuit", "Flèches bleues confondues", "Pi simulé, pas un vrai Pi"], 8.9, 2.3, 3.6, 1.5, 14);
panel(s, 8.6, 4.05, 4.1, 2.25);
s.addText("Suite", { x: 8.9, y: 4.25, w: 3.5, h: 0.4, fontSize: 18, bold: true, color: C.accent4, margin: 0, isTextBox: true });
bullets(s, ["Plus d'images de nuit étiquetées", "Test sur un vrai Raspberry Pi 5", "Classes de panneaux locaux"], 8.9, 4.75, 3.6, 1.5, 14);
s.addNotes("Nous restons honnêtes sur les limites : certains panneaux sont encore difficiles, comme les virages serrés, les flèches bleues, et les limitations de vitesse qui se ressemblent. Le Pi est simulé. La suite logique : plus de données de nuit et un test sur un vrai Raspberry Pi.");

// ================= 20. Conclusion =================
s = slide("SECTION", "Merci", "Questions ?");
[["+22 %", "sur les routes tunisiennes"], ["1,6×", "plus rapide en INT8"], ["7,8 i/s", "sur le Pi simulé"]].forEach(([b, l], i) => {
  const x = 0.8 + i * 3.9;
  panel(s, x, 5.2, 3.6, 1.35);
  s.addText(b, { x: x + 0.3, y: 5.3, w: 3, h: 0.65, fontSize: 30, bold: true, color: C.accent1, margin: 0, isTextBox: true });
  s.addText(l, { x: x + 0.3, y: 5.95, w: 3, h: 0.45, fontSize: 14, color: C.background2, margin: 0, isTextBox: true });
});
s.addNotes("Pour conclure : le réentraînement avec des données tunisiennes améliore nettement la détection, l'export INT8 rend le modèle léger sans perte de précision, et la version Pi fonctionne avec des alertes cohérentes avec le PC. Merci, nous sommes prêts pour vos questions.");

// ---- Questions probables
newSection("Annexe", "ANNEXE");
s = slide("CONTENU", "Questions probables");
[["Pourquoi pas un modèle plus gros ?", "Il doit tourner sur un Raspberry Pi. Nous entraînons un petit modèle puis nous le compressons."],
 ["Testé sur un vrai Raspberry Pi ?", "Pas encore. Le Pi est simulé sur PC avec la puissance limitée : les vitesses sont des estimations."],
 ["Le modèle apprend-il par cœur ?", "Le test utilise des images jamais vues, dont la fin des vidéos tunisiennes."],
 ["Pourquoi les scores tunisiens sont-ils bas ?", "Nuit, panneaux petits et lointains, et peu d'images tunisiennes étiquetées."],
 ["Comment évitez-vous les fausses alertes ?", "Un panneau doit être vu pendant 0,3 s avant d'être annoncé."],
 ["Que feriez-vous avec plus de temps ?", "Étiqueter plus d'images de nuit, surtout les limitations de vitesse."],
].forEach(([q, a], i) => {
  const x = 0.6 + (i % 2) * 6.15, y = 1.6 + Math.floor(i / 2) * 1.65;
  panel(s, x, y, 5.95, 1.5);
  s.addText(q, { x: x + 0.3, y: y + 0.15, w: 5.4, h: 0.4, fontSize: 16, bold: true, color: C.accent1, margin: 0, isTextBox: true });
  s.addText(a, { x: x + 0.3, y: y + 0.6, w: 5.4, h: 0.8, fontSize: 14, color: C.background2, margin: 0, valign: "top", isTextBox: true });
});
s.addNotes("Diapositive de secours, à montrer seulement si le professeur pose une de ces questions.");

(async () => {
  const out = path.join(ROOT, "docs", "slides", "Lire_la_route.pptx");
  await pres.writeFile({ fileName: out });
  await applyTheme(out, THEME);
  console.log("written", out);
})();
