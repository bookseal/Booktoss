export default function ({parentElement, setTriggerValue, data}) {
    const key = "booktoss.personal.v1";
    const root = parentElement.querySelector("#shelf");
    const notice = parentElement.querySelector("#notice");
    const side = data.view === "side";
    const notify = msg => notice.textContent = msg;
    const send = action => {
        if (side && action.kind !== "restore" && window.matchMedia("(max-width:768px)").matches) {
            document.querySelector('button[aria-controls="stSidebar"][aria-expanded="true"]')?.click();
        }
        setTriggerValue("action", action);
    };
    const fields = {all: "전체", title: "제목", author: "저자"};
    // Both components live in the same Streamlit document, including when
    // storage is blocked. Never send the saved collection back to Python.
    const cache = window[Symbol.for(key)] ??= {listeners:new Set()};
    // Streamlit can re-run this module before disposing the previous mount.
    // Own one subscription per surface, even across sidebar remounts.
    cache.dispose ??= new Map();
    cache.dispose.get(data.view)?.();
    if (!cache.state) {
        try { cache.state = shelfState(JSON.parse(localStorage.getItem(key))); }
        catch { cache.state = shelfState(); cache.blocked = true; }
    }
    const state = cache.state;
    function save() {
        if (!cache.blocked) {
            try { localStorage.setItem(key, JSON.stringify(state)); }
            catch { cache.blocked = true; }
        }
        for (const update of cache.listeners) update();
    }
    function node(parent, tag, text = "", cls = "") {
        const el = document.createElement(tag);
        el.textContent = text;
        el.className = cls;
        parent.append(el);
        return el;
    }
    function button(parent, text, fn, cls = "", name = "") {
        const el = node(parent, "button", text, cls);
        el.type = "button";
        el.onclick = fn;
        if (name) el.setAttribute("aria-label", name);
        return el;
    }
    function checkbox(parent, name, checked = false) {
        const box = node(parent,"input");
        box.type = "checkbox";
        box.checked = checked;
        box.setAttribute("aria-label",name);
        return box;
    }
    function addForm(parent, label, limit, title, fn) {
        const form = node(parent, "form");
        const input = node(form, "input");
        input.placeholder = label;
        input.setAttribute("aria-label",label);
        input.type = "text";
        input.maxLength = limit;
        input.required = true;
        const submit = node(form, "button", title, "primary");
        form.onsubmit = e => {
            e.preventDefault();
            if (input.value.trim()) fn(input.value.trim());
        };
        return submit;
    }
    function remove(row, items, item, title) {
        button(row, "×", () => {
            items.splice(items.indexOf(item), 1);
            root.picks?.delete(item.title);
            save();
        }, "delete", title + " 삭제");
    }
    function recentList() {
        if (!side && !state.recent.length) return;
        const heading = node(root, "div", "", "row");
        node(heading, "h3", "최근 검색");
        if (side && state.recent.length) {
            button(heading, "지우기", () => {state.recent = []; save();}, "quiet", "최근 검색 기록 지우기");
        }
        const recent = node(root, "div", "", "recent");
        for (const item of state.recent) {
            const row = node(recent, "div", "", "row");
            button(row, (item.field === "all" ? "" : fields[item.field] + " · ") + item.query,
                () => send({kind:"search", query:item.query, field:item.field}), "query");
            if (side) remove(row, state.recent, item, item.query);
        }
        if (!state.recent.length) node(root,"p",state.remember ? "검색한 책이 여기에 표시됩니다." : "검색 기록 저장이 꺼져 있어요.");
    }
    function sidebar() {
        node(root,"h3","즐겨찾는 위치");
        for (const place of state.places) {
            const row = node(root, "div", "", "row");
            button(row, "☆  " + place.name, () => send(place.label ? {kind:"origin", label:place.label}
                : {kind:"gps",position:place.position}), "query").title = place.label || "직접 저장한 위치";
            remove(row, state.places, place, place.name);
        }
        const box = node(root, "details");
        node(box,"summary","현재 기준 위치 저장");
        node(box,"p",data.label || "현재 선택한 위치");
        let consent;
        if (!data.label && data.position) {
            const label = node(box, "label");
            consent = checkbox(label, "현재 위치 좌표 저장 동의");
            node(label, "span", "정확한 좌표를 이 브라우저에 저장하는 데 동의합니다.");
        }
        const add = addForm(box, "위치 별명 (집, 회사 등)", 24, "저장", name => {
            if (!data.label && !consent?.checked) return;
            if (state.places.some(x => x.name === name)) return notify("같은 별명이 있어요.");
            state.places.unshift(data.label ? {name,label:data.label} : {name,position:data.position});
            save();
        });
        if (consent) {
            add.disabled = true;
            consent.onchange = () => add.disabled = !consent.checked;
        }
        button(root,"내 서재    " + state.wishes.length + "권    →", () => send({kind:"shelf"}), "library");
        recentList();
        const options = node(root,"details");
        node(options,"summary","기록 설정");
        const label = node(options,"label");
        const remember = checkbox(label,"마지막 역·도서관과 최근 검색어 기억",state.remember);
        node(label,"span","마지막 역·도서관과 최근 검색어 기억");
        remember.onchange = () => {
            state.remember = remember.checked;
            state.last = state.remember ? data.label : null;
            if (!state.remember) state.recent = [];
            save();
        };
        node(options,"p","목록은 이 브라우저에만 저장됩니다. 공용 기기에서는 기록을 끄고 저장한 항목을 삭제하세요.");
    }
    function cover(tile, book, index) {
        const art = node(tile,"span",book.title,"cover");
        art.style.setProperty("--hue", ["#97482d","#255b4a","#405776","#854454","#805818"][index%5]);
        if (book.cover) {
            const img = node(art,"img");
            img.alt = "";
            img.loading = "lazy";
            img.referrerPolicy = "no-referrer";
            img.onerror = () => img.remove();
            img.src = book.cover;
        }
    }
    function home() {
        if (root.full === undefined || root.fullRequested !== data.full) root.full = data.full;
        root.fullRequested = data.full;
        const picks = root.picks ??= new Set();
        const head = node(root,"div","","row");
        node(head,"h2","내 서재");
        node(head,"span",state.wishes.length+"권","count");
        if (state.wishes.length) button(head,root.full ? "접기 ↑" : "전체 보기 →",()=>{
            root.full = !root.full;
            draw();
        },"quiet");
        if (!state.wishes.length) node(root,"p","읽고 싶은 책을 모아 두세요. 두세 권을 골라 한 번에 빌릴 곳을 찾을 수 있어요.");
        const list = node(root,"div","",root.full ? "books full" : "books");
        const controls = node(root,"div","","controls");
        const multi = button(controls,"선택한 책 함께 찾기", () => send({kind:"multi",queries:[...picks]}),"primary");
        const note = node(controls,"span");
        function sync() {
            multi.disabled = picks.size < 2;
            note.textContent = picks.size ? picks.size + "권 선택" : "2~3권을 선택하세요.";
        }
        sync();
        if (state.wishes.length < 2) controls.hidden = true;
        for (const [index,book] of state.wishes.entries()) {
            const entry = node(list,"div","","entry");
            const tile = button(entry,"",()=>send({kind:"search",field:"title",query:book.title}),"tile",book.title+" 검색");
            cover(tile, book, index);
            node(tile,"strong",book.title);
            node(tile,"small",book.author);
            const actions = node(entry,"div","","row");
            if (state.wishes.length > 1) {
                const label = node(actions,"label");
                const pick = checkbox(label,book.title+" 함께 찾기",picks.has(book.title));
                node(label,"span","선택");
                pick.onchange = () => {
                    if (pick.checked && picks.size >= 3) {
                        pick.checked = false;
                        return notify("한 번에 3권까지 선택하세요.");
                    }
                    if (pick.checked) picks.add(book.title); else picks.delete(book.title);
                    sync();
                    notify("");
                };
            }
            remove(actions,state.wishes,book,book.title);
        }
        const more = node(list, "div", "", "add-book");
        if (state.wishes.length) button(more,"＋ 책 추가",()=>{
            root.adding = true;
            draw();
            root.querySelector("form input").focus();
        },"add");
        if (root.adding || !state.wishes.length || root.full) {
            addForm(root,"읽고 싶은 책 제목",160,"책 추가",title=>{
                if (state.wishes.some(x=>x.title===title)) return notify("이미 목록에 있는 책입니다.");
                state.wishes.unshift({title,author:"",cover:""});
                root.adding = true;
                save();
                root.querySelector("form input")?.focus();
            });
        }
        recentList();
    }
    function updateButtons() {
        const titles = new Set(state.wishes.map(b=>b.title));
        for (const button of document.querySelectorAll(".bt-results .bt-save")) {
            const saved = titles.has(button.dataset.title);
            const text = saved ? "♥ 저장됨" : "♡ 서재 담기";
            if (button.textContent !== text) button.textContent = text;
            if (button.getAttribute("aria-pressed") !== String(saved)) {
                button.setAttribute("aria-pressed", String(saved));
            }
        }
    }
    function onImageError(event) {
        if (event.target.matches?.(".bt-cover-image")) event.target.hidden = true;
    }
    function toggle(event) {
        const target = event.target.closest?.(".bt-results .bt-save");
        if (!target) return;
        const book = shelfState({wishes:[target.dataset]}).wishes[0];
        if (!book) return;
        const index = state.wishes.findIndex(b=>b.title===book.title);
        if (index < 0) state.wishes.unshift(book);
        else state.wishes.splice(index,1);
        save();
    }
    function draw() {
        root.className = data.view;
        root.replaceChildren();
        if (side) { sidebar(); updateButtons(); } else home();
        notify(cache.blocked ? "저장소에 접근할 수 없어 새로고침하면 목록이 사라질 수 있어요." : "");
    }
    const previous = root.previous || {};
    root.previous = data;
    if (side && data.restore && !previous.restore && state.remember && state.last && state.last !== data.label) {
        send({kind:"restore",from:data.label,label:state.last});
    } else if (side && state.remember && data.label && data.label !== previous.label) {
        state.last = data.label;
        save();
    }
    if (side && state.remember && data.query && (data.query !== previous.query || data.field !== previous.field)) {
        const item = {query:data.query,field:data.field};
        state.recent = [item,...state.recent.filter(x=>x.query!==item.query || x.field!==item.field)].slice(0,8);
        save();
    }
    if (!root.childElementCount || JSON.stringify(previous)!==JSON.stringify(data)) draw();
    cache.listeners.add(draw);
    let observer;
    if (side) {
        document.addEventListener("click",toggle);
        document.addEventListener("error",onImageError,true);
        observer = new MutationObserver(records=>{
            if (records.some(r=>[...r.addedNodes].some(el=>el.nodeType===1 && (el.matches(".bt-save") || el.querySelector(".bt-save"))))) updateButtons();
        });
        observer.observe(document.querySelector("main"),{childList:true,subtree:true});
    }
    function dispose() {
        if (cache.dispose.get(data.view) !== dispose) return;
        cache.dispose.delete(data.view);
        observer?.disconnect();
        document.removeEventListener("click",toggle);
        document.removeEventListener("error",onImageError,true);
        cache.listeners.delete(draw);
    }
    cache.dispose.set(data.view, dispose);
    return dispose;
}
