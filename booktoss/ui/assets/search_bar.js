export default function ({parentElement, setTriggerValue, data}) {
    const find = selector => parentElement.querySelector(selector);
    const head = find("header"), many = find("#many"), form = find("#multi");
    const input = find("#single input"), field = find("#single select");
    const radius = find("#multi select"), titles = find("#titles");
    const send = action => setTriggerValue("action", action);
    const expand = open => {
        form.hidden = !open;
        many.setAttribute("aria-expanded", String(open));
    };
    if (!radius.options.length) {
        for (const km of data.radii) radius.add(new Option(km + "km", km));
    }
    find("#place span").textContent = data.label;
    find("#place").title = data.label + " · 검색 위치 변경";
    if (head.revision !== data.revision) {
        head.revision = data.revision;
        input.value = data.query;
        field.value = data.field;
        if (data.draft) {
            titles.value = data.draft.queries.join("\n");
            radius.value = data.draft.radius;
        }
        expand(Boolean(data.draft?.open));
        if (data.revision) document.querySelector("main")?.scrollTo(0, 0);
    }
    document.documentElement.classList.add("bt-has-menu");
    find("#open-menu").onclick = () => {
        document.querySelector('[data-testid="stExpandSidebarButton"]')?.click();
    };
    const hint = () => {
        input.placeholder = input.clientWidth < 235 ? "제목·작가 검색" : "책 제목이나 작가를 검색하세요";
    };
    head.resize?.disconnect();
    const resize = head.resize = new ResizeObserver(hint);
    resize.observe(input);
    hint();
    find("#home").onclick = () => {
        titles.value = "";
        radius.selectedIndex = 0;
        send({kind:"home"});
    };
    find("#place").onclick = () => send({kind:"place"});
    many.onclick = () => {
        expand(form.hidden);
        if (!form.hidden) titles.focus();
    };
    form.onkeydown = e => {
        if (e.key === "Escape") { expand(false); many.focus(); }
    };
    input.oninput = () => input.setCustomValidity("");
    find("#single").onsubmit = e => {
        e.preventDefault();
        if (!input.value.trim()) {
            input.setCustomValidity("검색어를 입력해 주세요.");
            input.reportValidity();
            return;
        }
        send({kind:"search",query:input.value.trim(),field:field.value});
    };
    titles.oninput = () => titles.setCustomValidity("");
    form.onsubmit = e => {
        e.preventDefault();
        const queries = titles.value.split("\n").map(t => t.trim()).filter(Boolean);
        if (queries.length < 2 || queries.length > 3 || queries.some(t => t.length > 160)
            || new Set(queries).size !== queries.length) {
            titles.setCustomValidity("서로 다른 제목을 160자 이내로 두세 개 입력해 주세요.");
            titles.reportValidity();
            return;
        }
        send({kind:"multi",queries,radius:Number(radius.value)});
    };
    return () => {
        resize.disconnect();
        if (head.resize === resize) document.documentElement.classList.remove("bt-has-menu");
    };
}
