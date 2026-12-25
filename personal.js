export default function ({parentElement, setTriggerValue, data}) {
    const key = "booktoss.personal.v1";
    const root = parentElement.querySelector("#shelf");
    const signature = JSON.stringify([data.label, data.position, data.query, data.field]);
    if (root.signature === signature) return;
    root.signature = signature;
    const notice = parentElement.querySelector("#notice");
    const notify = msg => { notice.textContent = msg; };
    const fields = {all: "전체", title: "서명", author: "저자명"};
    const send = action => setTriggerValue("action", action);
    const valid = x => typeof x === "string" && x.trim().length && x.length <= 160;
    const gps = p => p && Number.isFinite(p.lat) && Number.isFinite(p.lon)
        && Math.abs(p.lat) <= 90 && Math.abs(p.lon) <= 180;
    const list = x => Array.isArray(x) ? x : [];
    let state;
    try {
        state = JSON.parse(localStorage.getItem(key)) || {};
    } catch {
        state = root.backup || {};
    }
    // Always discard unknown fields before writing.
    state = {
        last: valid(state.last) ? state.last : null,
        places: list(state.places).filter(x => valid(x?.name) && (valid(x.label) || gps(x.position))),
        recent: list(state.recent).filter(x => valid(x?.query) && Object.hasOwn(fields, x.field)),
        wishes: list(state.wishes).filter(valid),
        remember: state.remember !== false,
    };
    function save() {
        try {
            localStorage.setItem(key, JSON.stringify(state));
            notify("");
        } catch {
            root.backup = state;
            notify("브라우저에서 저장을 차단했습니다. 새로고침하면 목록이 사라질 수 있어요.");
        }
    }
    const previous = root.previous || {};
    root.previous = data;
    if (data.restore && !previous.restore && state.remember && state.last && state.last !== data.label) {
        send({kind: "restore", from: data.label, label: state.last});
    } else if (state.remember && data.label && data.label !== previous.label) {
        state.last = data.label;
        save();
    }
    if (state.remember && valid(data.query) && Object.hasOwn(fields, data.field)
        && (data.query !== previous.query || data.field !== previous.field)) {
        const item = {query:data.query, field:data.field};
        state.recent = [item, ...state.recent.filter(x => x.query !== item.query || x.field !== item.field)].slice(0,8);
        save();
    }

    function node(parent, tag, text = "", className = "") {
        const el = document.createElement(tag);
        el.textContent = text;
        el.className = className;
        parent.append(el);
        return el;
    }
    function button(parent, title, fn, cls) {
        const el = node(parent, "button", title, cls);
        el.type = "button";
        el.onclick = fn;
        return el;
    }
    function checkbox(parent, name, checked = false) {
        const box = node(parent, "input");
        box.type = "checkbox";
        box.checked = checked;
        box.setAttribute("aria-label", name);
        return box;
    }
    function addForm(parent, placeholder, value, limit, title, fn) {
        const form = node(parent, "form");
        const input = node(form, "input");
        input.type = "text";
        input.placeholder = placeholder;
        input.setAttribute("aria-label", placeholder);
        input.maxLength = limit;
        input.value = value;
        input.required = true;
        const submit = node(form, "button", title);
        submit.type = "submit";
        form.onsubmit = event => {
            event.preventDefault();
            if (input.value.trim()) fn(input.value.trim());
        };
        return submit;
    }
    function remove(row, items, item, title) {
        const del = button(row, "×", () => {
            items.splice(items.indexOf(item), 1);
            refresh();
        });
        del.setAttribute("aria-label", title + " 삭제");
        del.title = title + " 삭제";
    }
    function refresh() {
        save();
        draw();
    }
    function draw() {
        root.replaceChildren();
        const pref = node(root, "label");
        const remember = checkbox(pref, "마지막 역·도서관과 최근 검색어 기억", state.remember);
        node(pref, "span", "이 브라우저에 마지막 역·도서관과 최근 검색어 기억");
        remember.onchange = () => {
            state.remember = remember.checked;
            state.last = state.remember ? data.label : null;
            if (!state.remember) state.recent = [];
            refresh();
        };
        node(root, "h3", "즐겨찾는 위치");
        const places = node(root, "div", "", "items");
        for (const place of state.places) {
            const row = node(places, "div", "", "chip");
            button(row, place.name, () => send(place.label ? {kind:"origin", label:place.label}
                : {kind:"gps", position:place.position})).title = place.label || "직접 저장한 위치";
            remove(row, state.places, place, place.name);
        }
        if (data.label || gps(data.position)) {
            node(root, "p", data.label || "현재 선택한 위치");
            let consent;
            if (!data.label) {
                const label = node(root, "label");
                consent = checkbox(label, "현재 위치 좌표 저장 동의");
                node(label, "span", "정확한 좌표를 이 브라우저에 저장하는 데 동의합니다.");
            }
            const add = addForm(root, "위치 별명 (집, 회사 등)", "", 24, "위치 저장", name => {
                if (consent && !consent.checked) return;
                if (state.places.some(x => x.name === name)) return notify("같은 별명이 있어요. 다른 이름을 입력하세요.");
                const entry = data.label ? {name, label:data.label} : {name, position:data.position};
                state.places.unshift(entry);
                refresh();
            });
            if (consent) {
                add.disabled = true;
                consent.onchange = () => { add.disabled = !consent.checked; };
            }
        } else node(root, "p", "기준 위치를 고른 뒤 별명으로 저장하세요.");
        node(root, "h3", "최근 검색");
        const recent = node(root, "div", "", "items");
        for (const item of state.recent) {
            const row = node(recent, "div", "", "chip");
            button(row, fields[item.field] + " · " + item.query,
                () => send({kind:"search", query:item.query, field:item.field}));
            remove(row, state.recent, item, item.query);
        }
        if (state.recent.length) {
            button(recent, "기록 지우기", () => {state.recent = []; refresh();});
        } else node(root, "p", state.remember ? "검색한 책이 여기에 표시됩니다." : "검색 기록 저장이 꺼져 있어요.");
        node(root, "h3", "읽고 싶은 책 · " + state.wishes.length);
        addForm(root, "읽고 싶은 책 제목", data.field === "author" ? "" : data.query, 160, "책 추가", title => {
            if (state.wishes.includes(title)) return notify("이미 목록에 있는 책입니다.");
            state.wishes.unshift(title);
            refresh();
        });
        const wishes = node(root, "div", "", "items");
        const picks = new Set();
        const controls = node(root, "div", "", "row");
        const multi = button(controls, "선택한 책 함께 찾기", () => send({kind:"multi", queries:[...picks]}), "primary");
        multi.disabled = true;
        controls.hidden = state.wishes.length < 2;
        if (controls.hidden) controls.style.display = "none";
        node(controls, "span", "2~3권을 체크하세요.");
        for (const title of state.wishes) {
            const row = node(wishes, "div", "", "chip");
            const pick = checkbox(row, title + " 함께 찾기");
            pick.disabled = state.wishes.length < 2;
            pick.onchange = () => {
                if (pick.checked && picks.size === 3) {
                    pick.checked = false;
                    return notify("한 번에 3권까지 선택하세요.");
                }
                if (pick.checked) picks.add(title); else picks.delete(title);
                multi.disabled = picks.size < 2;
                notify("");
            };
            button(row, title, () => send({kind:"search", query:title, field:"title"}));
            remove(row, state.wishes, title, title);
        }
        node(root, "p", "저장한 목록은 이 브라우저에서만 볼 수 있습니다. 공용 기기에서는 기록 저장을 끄고 추가한 항목을 삭제하세요.");
    }
    draw();
}
