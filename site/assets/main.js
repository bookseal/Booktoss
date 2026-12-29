import { figures, vectors } from "./figures.js";

const reduced = matchMedia("(prefers-reduced-motion: reduce)");
const ease = (value) => {
  const x = Math.max(0, Math.min(1, value));
  return x * x * (3 - 2 * x);
};
function slide(item, vector, distance) {
  item.setAttribute(
    "transform",
    `translate(${vector[0] * distance} ${vector[1] * distance})`,
  );
}
function select(buttons, value) {
  for (const [i, button] of buttons.entries())
    button.setAttribute("aria-pressed", i === value);
}

function stages(kind, radius) {
  if (kind === "deploy")
    return [
      [
        "GitHub에 코드를 모아요",
        "01　원본 저장소",
        "변경한 코드를 검토해요.",
        "내 컴퓨터에서 먼저 확인하고 GitHub에서 검토한 뒤 main에 합칩니다. 여기서 세 곳으로 나뉘어요.",
        "GitHub  /  bookseal/Booktoss",
      ],
      [
        "홈페이지 → Cloudflare Pages",
        "02　홈페이지",
        "지금 보는 안내를 띄워요.",
        "Cloudflare Pages가 site 폴더의 파일을 배포합니다. 검색 버튼을 누를 때만 검색 앱으로 이동해요.",
        "site/  →  booktoss.futurereadycampus.com",
      ],
      [
        "검색 앱 → Streamlit",
        "03　검색 앱",
        "검색은 별도 앱이 맡아요.",
        "Streamlit Community Cloud에서 app.py를 실행합니다. 이 앱이 도서관에 질의하고 결과를 보여줘요.",
        "app.py  →  booktoss.streamlit.app",
      ],
      [
        "개발 기록 → GitHub Pages",
        "04　개발 기록",
        "만든 과정을 공개해요.",
        "GitHub Pages는 docs 폴더의 내용을 게시합니다. 개발 기록과 따라 해 볼 수 있는 튜토리얼이 있어요.",
        "docs/  →  bookseal.github.io/Booktoss/",
      ],
    ];
  return [
    [
      "『데미안』을 입력해요",
      "01　검색어 입력",
      "읽고 싶은 책을 적어요.",
      "검색 앱에서 수서역을 고르고 제목에 데미안을 입력해요. 저자만 안다면 저자로도 찾을 수 있어요.",
      "전체 · 제목 · 저자",
    ],
    [
      `수서역 주변 ${radius}km를 살펴요`,
      "02　위치와 반경",
      `${radius}km 안의 도서관을 골라요.`,
      "기준 위치와 도서관 사이의 직선거리를 계산해요. 역이나 도서관 대신 현재 위치로도 찾을 수 있어요.",
      "가까운 곳부터 5 → 10 → 15km",
    ],
    [
      "도서관마다 책을 찾아요",
      "03　소장 조회",
      "각 도서관에 물어봐요.",
      "검색 범위 안에 있는 도서관의 소장 목록을 조회해요. 책이 있어도 이미 빌려 간 경우가 있어요.",
      "소장 여부와 대출 가능 여부를 따로 확인",
    ],
    [
      "가까운 순서로 결과를 모아요",
      "04　검색 결과",
      "빌릴 곳을 결정해요.",
      "대출 상태와 거리를 비교해요. 상태를 알 수 없다면 해당 도서관 상세 페이지에서 확인하세요.",
      "대출 가능 · 대출 불가 · 상태 미확인",
    ],
  ];
}

function createTour(root) {
  const kind = root.dataset.explainer;
  const get = (s) => root.querySelector(s);
  const all = (s) => [...root.querySelectorAll(s)];
  const drawing = get(".drawing");
  drawing.innerHTML = figures[drawing.dataset.figure];
  const units = all("[data-unit]"),
    steps = all("[data-step]"),
    play = get("[data-play]");
  const progress = get(".progress i"),
    carriage = get("[data-motion=carriage]");
  const print = all("[data-motion=print]"),
    sweep = get("[data-motion=sweep]"),
    pick = get("[data-motion=pick]"),
    typing = get("[data-motion=typing] rect");
  const duration = 5500;
  let stage = 0,
    fraction = reduced.matches ? 0.65 : 0,
    radius = 5;
  let enabled = !reduced.matches,
    visible = false,
    frame,
    previous;
  const setText = (selector, value) => {
    const el = get(selector);
    if (el) el.textContent = value;
  };

  function showStage() {
    setText("[data-position]", `0${stage + 1} / 04`);
    if (kind === "balance") {
      simulate(stage === 0 ? 1 : 3, Math.max(0, stage - 1));
      return;
    }
    const info = stages(kind, radius)[stage];
    [
      "readout",
      "stage-label",
      "stage-title",
      "stage-desc",
      "stage-fact",
    ].forEach((key, i) => setText(`[data-${key}]`, info[i]));
    select(steps, stage);
    units.forEach((unit, i) => unit.classList.toggle("active", i === stage));
    all(".hosting-list>div").forEach((row, i) =>
      row.classList.toggle("active", stage === i + 1),
    );
    all("[data-ring]").forEach((r) =>
      r.classList.toggle("chosen", Number(r.dataset.ring) === radius),
    );
    select(all("[data-radius]"), radius / 5 - 1);
    setText(
      "[data-radius-note]",
      radius === 5
        ? "처음에는 기준 위치에서 직선거리 5km를 검색합니다."
        : `${radius - 5}km에서 더 넓혀 ${radius}km 안의 도서관까지 찾습니다.`,
    );
  }

  // Each app has a single worker with two queue slots. Rejected jobs never re-enter.
  const requests = get("#requests"),
    finish = get("[data-finish]");
  let manualMode = false;
  let servers = 1,
    rounds = 0;
  function simulate(count, completed) {
    servers = count;
    rounds = completed;
    const total = Number(requests.value);
    const busy = Math.max(0, total - servers * 3);
    let running = 0,
      waiting = 0;
    units.forEach((unit, i) => {
      const assigned = i < servers ? Math.ceil((total - i) / servers) : 0;
      const jobs = Math.max(0, Math.min(3, assigned) - rounds);
      unit.classList.toggle("offline", i >= servers);
      unit.classList.toggle("active", jobs > 0);
      running += Number(jobs > 0);
      waiting += Math.max(0, jobs - 1);
      unit.querySelectorAll("[data-ticket]").forEach((ticket, j) => {
        ticket.classList.toggle("empty", j >= jobs);
        ticket.classList.toggle("running", j === 0 && jobs > 0);
      });
    });
    select(all("[data-mode]"), servers === 1 ? 0 : 1);
    setText("#request-count", total + "건");
    setText("[data-running]", running);
    setText("[data-waiting]", waiting);
    setText("[data-busy]", busy);
    const done = total - running - waiting - busy;
    setText(
      "[data-readout]",
      servers === 1
        ? `공식 앱 한 곳 · ${running}건 실행`
        : rounds
          ? `${done}건 완료 · ${running}건 실행`
          : `앱 세 곳 · ${running}건 동시 실행`,
    );
    setText(
      "[data-balance-note]",
      rounds
        ? `${done}건 완료. ${running ? "3초 이상 기다린 뒤 다음 작업을 시작한 모습이에요." : "접수한 작업을 모두 마쳤어요."}${busy ? " 접수하지 못한 요청은 다시 보내야 해요." : ""}`
        : servers === 1
          ? `공식 앱은 1건을 실행하고 2건까지 대기시켜요. ${busy ? busy + "건은 재시도가 필요해요." : "모두 접수됐어요."}`
          : "각자 다른 주소로 접속해 검색을 나눠 보낸 예시예요. 앱마다 한 번에 1건씩 처리해요.",
    );
    finish.textContent = running ? "한 차례 처리 후 보기 →" : "다시 실험하기 ↺";
    finish.dataset.done = String(!running);
  }

  function draw() {
    progress.style.transform = `scaleX(${(stage + fraction) / 4})`;
    if (!carriage) return;
    const t = ease(fraction * 3);
    const deploy = kind === "deploy";
    const pos = deploy ? stage * t : stage === 0 ? 0 : stage - 1 + t;
    slide(carriage, vectors.rail, pos);
    // A fresh copy departs the source for each target. Fade at the handover.
    const resets = deploy || stage === 3;
    const appears = deploy || stage === 0;
    carriage.style.opacity =
      (resets ? ease((1 - fraction) * 9) : 1) *
      (appears ? ease(fraction * 9) : 1);
    typing.setAttribute("width", stage ? 52 : 52 * ease(fraction * 1.7));
    if (sweep) {
      sweep.setAttribute(
        "transform",
        `rotate(${stage === 1 ? fraction * 720 : 0})`,
      );
      slide(pick, vectors.pick, stage === 2 ? ease((fraction - 0.22) * 3) : 0);
    }
    print.forEach((page, i) => {
      const target = deploy ? i + 1 : 3;
      const amount =
        stage > target ? 1 : stage === target ? ease((fraction - 0.28) * 3) : 0;
      page.setAttribute("transform", `scale(1 ${0.02 + amount * 0.98})`);
    });
  }
  function tick(now) {
    if (previous != null) fraction += Math.min(100, now - previous) / duration;
    previous = now;
    if (fraction >= 1) {
      fraction -= 1;
      stage = (stage + 1) % 4;
      showStage();
    }
    draw();
    frame = requestAnimationFrame(tick);
  }
  function sync() {
    cancelAnimationFrame(frame);
    previous = null;
    const running = enabled && visible && !document.hidden;
    root.classList.toggle("playing", running);
    play.textContent = enabled ? "Ⅱ  일시 정지" : "▶  자동 재생";
    if (running) frame = requestAnimationFrame(tick);
  }
  function seek(next) {
    enabled = false;
    stage = next;
    fraction = 0.65;
    showStage();
    draw();
    sync();
  }
  play.onclick = () => {
    enabled = !enabled;
    if (enabled && manualMode) {
      manualMode = false;
      requests.value = requests.defaultValue;
      stage = 0;
      fraction = 0;
      showStage();
      draw();
    }
    sync();
  };
  steps.forEach((step, i) => (step.onclick = () => seek(i)));
  if (kind !== "balance")
    units.forEach((unit, i) => (unit.onclick = () => seek(i)));
  all("[data-radius]").forEach(
    (button) =>
      (button.onclick = () => {
        radius = Number(button.dataset.radius);
        seek(1);
      }),
  );
  if (kind === "balance") {
    function manual(count, completed) {
      manualMode = true;
      enabled = false;
      sync();
      simulate(count, completed);
      setText("[data-position]", "직접 실험");
      progress.style.transform = "scaleX(0)";
    }
    all("[data-mode]").forEach(
      (button) =>
        (button.onclick = () =>
          manual(button.dataset.mode === "official" ? 1 : 3, 0)),
    );
    requests.oninput = () => manual(servers, 0);
    finish.onclick = () =>
      manual(servers, finish.dataset.done === "true" ? 0 : rounds + 1);
  }
  reduced.addEventListener("change", () => {
    if (reduced.matches && enabled) seek(stage);
  });
  document.addEventListener("visibilitychange", sync);
  showStage();
  draw();
  sync();
  new IntersectionObserver(
    (entries) => {
      visible = entries.at(-1).intersectionRatio >= 0.25;
      sync();
    },
    { threshold: [0, 0.25] },
  ).observe(drawing);
}
document.querySelectorAll("[data-explainer]").forEach(createTour);

// Start the silent demo on entry. Native controls allow pausing and seeking.
const demo = document.querySelector("#booktoss-demo");
if (demo) {
  let visible = false;
  let pausedByViewport = false;
  let started = false;
  function syncDemo() {
    if (!visible || document.hidden || reduced.matches) {
      if (!demo.paused) {
        pausedByViewport = true;
        demo.pause();
      }
      return;
    }
    if (!started || pausedByViewport) {
      started = true;
      pausedByViewport = false;
      demo.play().catch(() => {});
    }
  }
  new IntersectionObserver(
    ([entry]) => {
      visible = entry.intersectionRatio >= 0.25;
      syncDemo();
    },
    { threshold: [0, 0.25] },
  ).observe(demo);
  demo.addEventListener("play", () => {
    started = true;
  });
  reduced.addEventListener("change", syncDemo);
  document.addEventListener("visibilitychange", syncDemo);
}
