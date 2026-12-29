// Keep this conversion pure so older, title-only shelves can be opened offline.
function shelfState(value) {
    const list = x => Array.isArray(x) ? x : [];
    const valid = x => typeof x === "string" && x.trim().length && x.length <= 160;
    const gps = p => p && Number.isFinite(p.lat) && Number.isFinite(p.lon)
        && Math.abs(p.lat) <= 90 && Math.abs(p.lon) <= 180;
    const wishes = [];
    for (const item of list(value?.wishes)) {
        const book = typeof item === "string" ? {title:item} : item;
        if (!valid(book?.title)) continue;
        wishes.push({
            title: book.title,
            author: typeof book.author === "string" ? book.author.slice(0,240) : "",
            cover: typeof book.cover === "string" && /^https?:\/\//i.test(book.cover) ? book.cover : ""
        });
    }
    return {
        last: valid(value?.last) ? value.last : null,
        places: list(value?.places).filter(x => valid(x?.name) && (valid(x.label) || gps(x.position))),
        recent: list(value?.recent).filter(x => valid(x?.query) && ["title","author","all"].includes(x.field)).slice(0,8),
        wishes, remember: value?.remember !== false
    };
}
