// Three interactive physical models. Geometry uses the MIT-licensed Anatomy kit.
import * as k from "./anatomy-kit/iso-kit.mjs";
import { writeFileSync } from "node:fs";

// Search: a book rides the rollers between a keyboard, radar, shelf and receipt printer.
// Deployment: the source console prints to three independent output stations.
// Balance: each rack has one processing bay and two holding bays for request slips.
// Shared parts: 4 foot pads + 4 shoes, plinth, trim, 4 bolts, 4 feet per desk,
// drawer cases and handles, 48 rollers, guide rails and status lamps.
const W = 850,
  H = 400;
const base = { x: -14, y: -19, w: 434, d: 176, r: 9 };
const plan = (x, y, w, d, r = 2) => ({ x, y, w, d, r });
const P = k.fitProjection(
  [...k.boxCorners(base, -18, 0), ...k.boxCorners(plan(0, 0, 406, 102), 0, 94)],
  W,
  H,
  { pad: 16, azimuth: 71, elevation: 28 },
);
const at = (x, y, z) => k.iso([x, y, z], P);
const solid = (shape, color, inner = "") =>
  k.solidSvg(shape, { tone: "lo", crease: "faint", className: color, inner });
const block = (x, y, w, d, z, h, color = "metal", r = 2) =>
  solid(k.slabOf(plan(x, y, w, d, r), z, h, P, 4, Math.min(0.7, h / 4)), color);
const pad = (x, y, r, z, h, color = "metal") =>
  block(x - r, y - r, r * 2, r * 2, z, h, color, r * 0.38);
const poly = (points, color) =>
  `<path class="${color}" d="${k.pathOf(
    points.map((p) => k.iso(p, P)),
    true,
  )}"/>`;
const face = (x, y, z, w, h, color) =>
  poly(
    [
      [x, y, z],
      [x + w, y, z],
      [x + w, y, z + h],
      [x, y, z + h],
    ],
    color,
  );
const screw = (x, y, z) =>
  k.dotsSvg([at(x, y, z)], { size: 1.15, tone: "mid" });
const frontScrew = (x, y, z) =>
  k.dotsSvg([at(x, y, z)], { size: 1.3, tone: "mid" });
const unit = (id, content) =>
  `<g class="figure-unit" data-unit="${id}">${content}</g>`;
function basePlate() {
  let out = `<path class="iso-halo" d="${k.haloOf(base, -19, 14, P)}"/>`;
  for (const [x, y] of k
    .corners(base, 13)
    .sort((a, b) => k.depthOf([...a, 0], P) - k.depthOf([...b, 0], P)))
    out += pad(x, y, 6, -18, 7, "dark") + pad(x, y, 8, -11, 3, "metal");
  out += block(base.x, base.y, base.w, base.d, -8, 8, "base", 9);
  out += k.lineSvg(k.planOutline(k.insetPlan(base, 4), 0, P), { tone: "lo" });
  for (const [x, y] of k.corners(base, 8))
    out += pad(x, y, 2.1, 0, 0.35, "dark") + screw(x, y, 0.35);
  return out;
}
function feet(x, y, w, d, z = 0) {
  return [
    [x + 5, y + 5],
    [x + w - 5, y + 5],
    [x + 5, y + d - 5],
    [x + w - 5, y + d - 5],
  ]
    .sort((a, b) => k.depthOf([...a, 0], P) - k.depthOf([...b, 0], P))
    .map(([a, b]) => pad(a, b, 3, z, 4, "dark"))
    .join("");
}

const front = (x, y, z, content) =>
  `<g transform="${k.sideMatrix([x, y], z, P, "left")}">${content}</g>`;
const top = (x, y, z, content) =>
  `<g transform="${k.topMatrix([x, y], z, P)}">${content}</g>`;
const move = (role, content) => `<g data-motion="${role}">${content}</g>`;

function desk(x, w = 88) {
  const y = 0;
  let o =
    feet(x, y, w, 100) +
    block(x, y, w, 100, 4, 15, "wood", 3) +
    block(x, y, w, 100, 19, 5, "cream", 3);
  for (let j = 0; j < 3; j++) {
    const width = (w - 8) / 3,
      left = x + 4 + j * width;
    o +=
      face(left, 100, 7, width - 2, 9, "drawer") +
      face(left + width / 2 - 6, 100, 10, 10, 2, "dark-face");
  }
  o +=
    block(x + 2, 103, w - 4, 7, 0, 1.2, "dark", 1) +
    block(x + 5, 104, w - 10, 5, 1.2, 0.6, "lamp", 1);
  return o;
}

function terminal(x, code = false) {
  const y = 10,
    z = 24;
  let o =
    block(x + 8, y, 54, 35, z, 3, "dark", 3) +
    block(x + 25, y + 3, 20, 12, z + 3, 12, "metal");
  o +=
    block(x, y, 70, 10, z + 15, 52, "metal", 4) +
    block(x + 2, y + 10, 66, 2, z + 18, 46, "dark");
  const display = code
    ? '<path d="M15 9L6 16L15 23M26 9L35 16L26 23M24 5L17 27" fill="none" stroke="#8affdb" stroke-width="3"/><rect x="42" y="12" width="13" height="3" fill="#ffb84c"/><rect x="42" y="18" width="9" height="3" fill="#ffb84c"/>'
    : '<circle cx="10" cy="16" r="6" fill="none" stroke="#68ffd0" stroke-width="2"/><path d="M14 20l6 6" stroke="#68ffd0" stroke-width="3"/><text x="23" y="21" font-size="11" font-weight="800" fill="white">데미안</text>';
  o += front(
    x + 5,
    y + 12,
    z + 60,
    `<rect width="60" height="37" rx="2" class="screen"/>${display}<rect x="4" y="31" width="52" height="2" class="screen-line"/>${move("typing", '<rect width="52" height="2" x="4" y="31" fill="#ffbe57"/>')}`,
  );
  o += frontScrew(x + 5, 22, z + 20) + frontScrew(x + 65, 22, z + 20);
  o += block(x + 1, 55, 68, 30, z, 3, "metal");
  for (let i = 0; i < 4; i++)
    for (let j = 0; j < 10; j++)
      o += block(
        x + 5 + j * 6,
        58 + i * 6,
        5,
        5,
        z + 3,
        1.5,
        j === 9 && i >= 2 ? "rose" : "key",
        0.6,
      );
  return o;
}
function book(x, y, z, w, d, color, h = 5) {
  return (
    block(x, y, w, d, z, h, color, 1.2) +
    face(x + 1, y + d, z + 1, w - 2, h - 2, "paper") +
    top(
      x,
      y,
      z + h,
      `<rect x="3" y="0" width=".8" height="${d}" opacity=".4" fill="#183930"/><rect x="7" y="5" width="${w - 11}" height="2.2" fill="#fff3c5"/><rect x="7" y="9" width="${(w - 11) * 0.65}" height="1.2" fill="#fff3c5"/>`,
    )
  );
}
function shelf(x) {
  let o =
    block(x, 4, 80, 38, 24, 4, "wood") +
    block(x, 4, 80, 3, 28, 70, "wood", 1) +
    block(x, 7, 3, 35, 28, 70, "wood", 1);
  for (let r = 0; r < 3; r++) {
    const floor = 28 + r * 23;
    o += block(x + 3, 7, 74, 35, floor, 2, "cream", 0.5);
    for (let i = 0; i < 9; i++) {
      const bx = x + 5 + i * 8,
        selected = r === 1 && i === 4;
      const color = selected
        ? "gold"
        : ["green", "rose", "blue", "cream", "violet"][(i + r) % 5];
      const volume =
        block(bx, 11, 7, 29, floor + 2, 16 + ((i + r) % 5), color, 0.7) +
        face(bx + 1, 40, floor + 6, 5, 1.2, "paper") +
        face(bx + 1, 40, floor + 9, 5, 1.2, "paper");
      o += selected ? move("pick", volume) : volume;
    }
  }
  o +=
    block(x + 77, 7, 3, 35, 28, 70, "wood", 1) +
    block(x, 4, 80, 38, 98, 4, "wood", 1);
  return (
    o +
    book(x + 6, 61, 24, 32, 24, "blue") +
    book(x + 8, 62, 29, 32, 24, "rose")
  );
}
function radar(x) {
  let o =
    block(x, 9, 76, 78, 24, 10, "metal", 6) +
    block(x + 3, 12, 70, 70, 34, 2, "dark", 5);
  let screen =
    '<rect x="-33" y="-33" width="66" height="66" rx="5" fill="#073935"/>';
  for (const r of [10, 20, 30])
    screen += `<circle r="${r}" class="range" data-ring="${r / 2}"/>`;
  screen +=
    '<path d="M-32 0H32M0 -32V32" stroke="#70ab95" stroke-width=".45"/>';
  screen += move(
    "sweep",
    '<path fill="#61ffbd" opacity=".35" d="M0 0L0 -30A30 30 0 0 1 26 -15Z"/><path d="M0 0L26 -15" stroke="#a0ffbe" stroke-width="1.5"/>',
  );
  for (const [u, v] of [
    [-14, -8],
    [18, -15],
    [19, 12],
    [-4, 8],
    [-8, 19],
    [5, -6],
  ])
    screen += `<circle cx="${u}" cy="${v}" r="2.3" fill="#ffe290"/>`;
  o += top(x + 38, 47, 36, screen);
  o += front(
    x + 31,
    47,
    70,
    '<path d="M7 34Q-6 18 -6 12A13 13 0 0 1 20 12Q20 18 7 34" fill="#ff693a" stroke="#a13d22"/><circle cx="7" cy="12" r="5" fill="white"/>',
  );
  return o;
}
function printer(x, color, icon) {
  let o = block(x, 7, 72, 48, 24, 44, color, 5);
  o += block(x + 6, 15, 60, 9, 68, 2, "dark", 1);
  for (let i = 0; i < 4; i++)
    o += block(x + 9, 31 + i * 4, 54, 1.8, 68, 0.5, "dark", 0.65);
  o +=
    face(x + 6, 55, 30, 60, 7, "dark-face") +
    face(x + 58, 55, 57, 6, 3, "led-green");
  o += front(
    x + 7,
    55,
    62,
    `<rect width="45" height="20" rx="2" fill="#122f32"/>${icon}`,
  );
  o += block(x + 4, 56, 64, 39, 24, 4, "dark");
  const receipt =
    '<rect width="48" height="40" fill="#fffbe6" rx="1"/><rect x="4" y="4" width="13" height="17" fill="#ff7a3d"/><path d="M20 7H44M20 13H38M20 19H35M4 26H44M4 31H38" stroke="#317668" stroke-width="2"/>';
  return o + top(x + 12, 55, 31, move("print", receipt));
}
const check =
  '<path d="M5 10l5 5 9-10M23 8h17M23 13h12" stroke="#71ffbf" fill="none" stroke-width="2.6"/>';
function rail() {
  let o = block(8, 117, 390, 30, 0, 2, "dark");
  for (let i = 0; i < 48; i++)
    o += block(11 + i * 8, 119, 5.4, 26, 2, 2, "metal", 0.6);
  for (const y of [117, 145]) o += block(8, y, 390, 2, 2, 3, "gold", 0.3);
  return o;
}
const xs = [0, 106, 212, 318];
function searchScene() {
  let s = basePlate();
  const objects = [
    terminal(9),
    radar(112),
    shelf(216),
    printer(326, "green", check),
  ];
  for (const [i, x] of xs.entries()) s += unit(i, desk(x) + objects[i]);
  s += rail() + move("carriage", book(28, 120, 4, 32, 24, "gold", 8));
  return s;
}
function deploymentScene() {
  const outputs = [
    printer(
      114,
      "gold",
      '<path d="M6 15H39Q42 8 33 9A9 9 0 0 0 15 8Q6 7 6 15" fill="#ffb441"/>',
    ),
    printer(
      220,
      "rose",
      '<path d="M5 4L16 9L22 3L29 9L40 4L34 16H11Z" fill="#ff7664"/>',
    ),
    printer(
      326,
      "blue",
      '<path d="M6 4H18L22 7L26 4H39V15H26L22 17L18 15H6Z" fill="#89eaff"/>',
    ),
  ];
  let s = basePlate() + unit(0, desk(0) + terminal(9, true));
  for (const [i, printer] of outputs.entries())
    s += unit(i + 1, desk(xs[i + 1]) + printer);
  s += rail() + move("carriage", book(28, 120, 4, 32, 24, "violet", 8));
  return s;
}

function rack(x) {
  let o = feet(x, 4, 78, 48, 24) + block(x, 4, 78, 48, 28, 66, "metal", 3);
  for (let i = 0; i < 5; i++) {
    const level = 33 + i * 11;
    o += face(x + 4, 52, level, 70, 9, "dark-face");
    for (let j = 0; j < 9; j++)
      o += face(x + 9 + j * 4, 52, level + 2, 2, 5, "drawer");
    o +=
      face(x + 51, 52, level + 3, 4, 3, "led-green") +
      face(x + 60, 52, level + 3, 4, 3, "led-gold");
    o += frontScrew(x + 6, 52, level + 6) + frontScrew(x + 69, 52, level + 6);
  }
  for (let i = 0; i < 7; i++)
    o += block(x + 12 + i * 8, 10, 3, 36, 94, 0.5, "dark", 0.6);
  return o;
}
function balanceScene() {
  let s = basePlate();
  for (let i = 0; i < 3; i++) {
    const x = i * 141;
    let o =
      desk(x, 124) + rack(x + 23) + block(x + 5, 60, 114, 36, 24, 3, "metal");
    for (let j = 0; j < 3; j++) {
      const tx = x + 10 + j * 36;
      o += block(tx, 63, 32, 29, 27, 1, "dark", 1);
      o += `<g data-ticket="${i}-${j}">${book(tx + 2, 65, 28, 28, 25, j ? "gold" : "green", 7)}</g>`;
    }
    o += block(x + 12, 116, 100, 27, 0, 3, "dark");
    o += top(
      x + 62,
      130,
      3,
      `<text font-family="monospace" font-weight="bold" font-size="14" fill="#fff" text-anchor="middle">${["MAIN", "COPY A", "COPY B"][i]}</text>`,
    );
    s += unit(i, o);
  }
  return s;
}
const scenes = {
  search: searchScene(),
  deploy: deploymentScene(),
  balance: balanceScene(),
};
const figures = {};
for (const [name, body] of Object.entries(scenes)) {
  const title = {
    search: "도서 검색 작업대",
    deploy: "한 저장소와 세 배포 대상",
    balance: "독립 검색 창구 모형",
  }[name];
  figures[name] =
    `<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${title}">${body}</svg>`;
}
const vectors = {
  rail: k.axisVector(P, [106, 0, 0]),
  pick: k.axisVector(P, [0, 15, 0]),
};
writeFileSync(
  new URL("../site/assets/figures.js", import.meta.url),
  `// Generated by tools/build_homepage_figures.mjs\nexport const figures = ${JSON.stringify(figures)};\nexport const vectors = ${JSON.stringify(vectors)};\n`,
);
