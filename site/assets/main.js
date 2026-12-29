import { figures } from './figures.js';

const stages = {
  search: [
    ['입력','제목이나 저자를 입력해요.','검색 조건과 선택한 기준 위치를 서버에 전달합니다. 사용자가 검색을 제출하는 순간부터 조회를 시작합니다.','전체 · 제목 · 저자','검색어 입력'],
    ['검색 범위','가까운 도서관부터 골라요.','선택한 역·도서관 또는 GPS 좌표로 주변 검색원을 선택합니다. 최초 5km, 필요할 때 10km와 15km로 넓힙니다.','5 → 10 → 15km','위치와 반경'],
    ['조회','공식 도서관 검색원을 조회해요.','지역 통합검색과 국가자료종합목록 등 연결된 검색원을 조회합니다. 응답은 순차적으로 화면에 전달되고 오류가 발생한 검색원은 따로 표시합니다.','지역별 검색 · 부분 응답','도서관 조회'],
    ['결과','거리와 대출 여부를 확인해요.','소장관 좌표로 반경을 다시 검사하고 중복 기록을 정리합니다. 목록, 도서관별 보기, 지도에서 확인하고 내 서재에 담을 수 있습니다.','거리순 · 대출 상태 · 내 서재','결과 정리']
  ],
  deploy: [
    ['개발','코드와 검증 결과를 준비해요.','변경 사항은 로컬에서 확인한 뒤 GitHub PR을 통해 검토하고 main 브랜치에 병합합니다.','공개 소스 · Python · HTML/CSS/JS','개발'],
    ['저장소','GitHub에서 소스를 관리해요.','검색 모듈과 화면, 도서관 위치 데이터는 공개 저장소에 있습니다. 기존 개발 튜토리얼도 GitHub Pages에 공개합니다.','bookseal/Booktoss · main','GitHub'],
    ['서비스','각 호스팅이 맡은 역할을 실행해요.','Streamlit Community Cloud는 main의 app.py를 실행합니다. Cloudflare Pages는 이 정적 홈페이지를 배포하고 GitHub Pages는 개발 기록을 제공합니다.','Cloudflare · Streamlit · GitHub Pages','호스팅'],
    ['사용자','브라우저에서 서비스에 접속해요.','공식 홈페이지의 검색 버튼으로 검색 앱을 엽니다. 검색 앱이 열리지 않으면 홈페이지의 직접 배포 안내에 접근할 수 있습니다.','공식 홈페이지 → 검색 앱 또는 안내','접속']
  ]
};

const hero = document.querySelector('#hero-figure');
hero.innerHTML = figures.search.svg;
hero.querySelector('[data-packet]')?.remove();

for (const element of document.querySelectorAll('[data-figure]')) {
  element.innerHTML = figures[element.dataset.figure].svg;
}

const reduced = matchMedia('(prefers-reduced-motion: reduce)');
for (const kind of ['search', 'deploy']) {
  const panel = document.querySelector(`[data-explainer="${kind}"]`);
  const buttons = [...panel.querySelectorAll('[data-step]')];
  const figure = panel.querySelector('[data-figure] svg');
  const play = panel.querySelector('[data-play]');
  let step = 0, playing = false, timer = null, visible = true;
  function select(index) {
    step = index;
    const [label,title,desc,fact,readout] = stages[kind][step];
    panel.querySelector('[data-stage-label]').textContent = label;
    panel.querySelector('[data-stage-title]').textContent = title;
    panel.querySelector('[data-stage-desc]').textContent = desc;
    panel.querySelector('[data-stage-fact]').textContent = fact;
    panel.querySelector('[data-readout]').textContent = `${String(step + 1).padStart(2, '0')} · ${readout}`;
    for (const button of buttons) button.setAttribute('aria-pressed', String(Number(button.dataset.step) === step));
    for (const unit of figure.querySelectorAll('[data-unit]')) unit.classList.toggle('active', Number(unit.dataset.unit) === step);
    figure.querySelector('[data-packet]').setAttribute('transform', `translate(${figures[kind].points[step].join(' ')})`);
  }
  function stop() {
    playing = false;
    clearInterval(timer);
    timer = null;
    play.setAttribute('aria-pressed','false');
    play.textContent = '▶ 흐름 재생';
  }
  function syncTimer() {
    clearInterval(timer);
    timer = null;
    if (playing && visible && !document.hidden && !reduced.matches) {
      timer = setInterval(() => select((step + 1) % 4), 2300);
    }
  }
  buttons.forEach(button => button.addEventListener('click', () => { stop(); select(Number(button.dataset.step)); }));
  play.addEventListener('click', () => {
    if (playing) { stop(); return; }
    if (reduced.matches) { select((step + 1) % 4); return; }
    playing = true;
    play.setAttribute('aria-pressed','true');
    play.textContent = 'Ⅱ 일시 정지';
    select((step + 1) % 4);
    syncTimer();
  });
  new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; syncTimer(); }).observe(panel);
  document.addEventListener('visibilitychange', syncTimer);
  reduced.addEventListener('change', () => { if (reduced.matches) stop(); });
  select(0);
}

const radius = document.querySelector('.radius-control');
const radiusNotes = {5:'처음에는 기준 위치에서 직선거리 5km를 검색합니다.',10:'10km까지 넓힐 때 이전 응답을 재사용하고 새로 포함된 검색원을 조회합니다.',15:'15km까지 넓힐 때에도 새로 포함된 범위를 확인하고 결과를 반경으로 걸러냅니다.'};
radius.addEventListener('click', event => {
  const button = event.target.closest('[data-radius]');
  if (!button) return;
  for (const candidate of radius.querySelectorAll('[data-radius]')) candidate.setAttribute('aria-pressed', String(candidate === button));
  radius.querySelector('[data-radius-note]').textContent = radiusNotes[button.dataset.radius];
});

const balance = document.querySelector('[data-explainer="balance"]');
const requests = balance.querySelector('#requests');
let mode = 'official', remaining = Number(requests.value), arrivals = Number(requests.value);
// One running job and two queued jobs per independent server. The example
// distributes new requests equally across the selected addresses (user choice).
let lanes = [];
let rejected = 0;
function initialize() {
  arrivals = Number(requests.value);
  remaining = arrivals;
  const count = mode === 'official' ? 1 : 3;
  const distributed = Array.from({length: count}, (_, i) => Math.floor(arrivals / count) + (i < arrivals % count ? 1 : 0));
  lanes = distributed.map(n => Math.min(n,3));
  rejected = distributed.reduce((sum,n) => sum+Math.max(0,n-3),0);
  renderBalance();
}
function renderBalance() {
  const count = lanes.length;
  const running = lanes.filter(n => n > 0).length;
  const waiting = lanes.reduce((sum,n) => sum + Math.max(0,n-1),0);
  const processed = arrivals - remaining;
  balance.querySelector('#request-count').textContent = `${arrivals}건`;
  balance.querySelector('[data-running]').textContent = running;
  balance.querySelector('[data-waiting]').textContent = waiting;
  balance.querySelector('[data-busy]').textContent = rejected;
  balance.querySelector('[data-balance-readout]').textContent = `${count === 1 ? '공식 1개' : '공식 + 개인 2개'} · 최대 ${count*3}건`;
  balance.querySelector('[data-balance-note]').textContent = `${count === 1 ? '공식 서버 한 개에 요청이 모입니다.' : '사용자가 세 주소로 나누어 접속했다고 가정합니다.'} ${processed ? `처리 완료 ${processed}건. ` : ''}서버마다 실행 1건, 대기 2건을 허용합니다${rejected ? `. ${rejected}건은 다시 요청해야 합니다.` : '.'}`;
  balance.querySelector('[data-finish]').disabled = running === 0;
  balance.querySelector('[data-finish]').textContent = running ? '한 차례 처리하기 →' : '대기열 처리 완료';
  for(const unit of balance.querySelectorAll('[data-unit]')) {
    const i = Number(unit.dataset.unit);
    unit.classList.toggle('offline', i >= count);
    unit.classList.toggle('active', i < count);
    for (const ticket of unit.querySelectorAll('[data-ticket]')) {
      const j = Number(ticket.dataset.ticket.split('-')[1]);
      const present = i < count && j < lanes[i];
      ticket.classList.toggle('empty', !present);
      ticket.classList.toggle('running', present && j === 0);
      ticket.classList.toggle('queued', present && j > 0);
    }
  }
}
requests.addEventListener('input', initialize);
for (const button of balance.querySelectorAll('[data-mode]')) button.addEventListener('click', () => {
  mode = button.dataset.mode;
  for (const candidate of balance.querySelectorAll('[data-mode]')) candidate.setAttribute('aria-pressed',String(candidate === button));
  initialize();
});
balance.querySelector('[data-finish]').addEventListener('click', () => {
  const completed = lanes.filter(n => n > 0).length;
  remaining -= completed;
  lanes = lanes.map(n => Math.max(0,n-1));
  renderBalance();
});
initialize();
