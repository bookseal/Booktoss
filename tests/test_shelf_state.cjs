const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const shelfState = vm.runInNewContext(fs.readFileSync(__dirname + '/../booktoss/ui/assets/shelf_state.js', 'utf8') + '\nshelfState');
const read = x => JSON.parse(JSON.stringify(shelfState(x)));

test('legacy shelf retains location, query and title-only entries', () => {
    const before = {last:"수서역", remember:true, places:[{name:"집",label:"수서역"}],
        recent:[{query:"한강",field:"author"}], wishes:["데미안"]};
    const after = read(before);
    assert.deepEqual(after, {...before, wishes:[{title:"데미안",author:"",cover:""}]});
    assert.deepEqual(read(after), after);
});

test('mixed shelves retain cover metadata without accepting executable links', () => {
    const book = {title:"소년이 온다",author:"한강",cover:"https://example.org/art"};
    const saved = read({wishes:[null,{},book,"데미안",{title:"책",cover:"javascript:alert(1)"}],
        remember:false,places:[{name:"x", position:{lat:123,lon:4}}]});
    assert.deepEqual(saved.wishes[0],book);
    assert.equal(saved.wishes.length,3);
    assert.equal(saved.wishes[2].cover,"");
    assert.equal(saved.remember,false);
    assert.deepEqual(saved.places,[]);
});

test('repeated sidebar renders keep a single click handler and one storage update per click', () => {
    const listeners = new Set();
    const writes = [];
    const control = {dataset:{title:"소년이 온다",author:"한강",cover:""}, getAttribute(){}, setAttribute(){}};
    const document = {
        createElement:()=>({append(){},setAttribute(){}}),
        addEventListener:(type,fn)=>{ if(type==='click') listeners.add(fn); },
        removeEventListener:(type,fn)=>{ if(type==='click') listeners.delete(fn); },
        querySelectorAll:()=>[control], querySelector:()=>({})
    };
    const context = {document,window:{},MutationObserver:class{observe(){} disconnect(){}},
        localStorage:{getItem:()=>null,setItem:(_,s)=>writes.push(JSON.parse(s))}};
    const mount = vm.runInNewContext(fs.readFileSync(__dirname+'/../booktoss/ui/assets/shelf_state.js','utf8') +
        '\n(' + fs.readFileSync(__dirname+'/../booktoss/ui/assets/personal.js','utf8').replace('export default','') + ')',context);
    const sidebar = () => {
        const root = {append(){},replaceChildren(){}};
        return mount({data:{view:"side"},parentElement:{querySelector:()=>root}});
    };
    const old = sidebar();
    sidebar();
    const current = sidebar();
    old();
    assert.equal(listeners.size,1);
    const click = () => listeners.forEach(fn=>fn({target:{closest:()=>control}}));
    click();
    assert.equal(writes.length,1);
    assert.equal(writes[0].wishes.length,1);
    click();
    assert.equal(writes.length,2);
    assert.equal(writes[1].wishes.length,0);
    current();
    assert.equal(listeners.size,0);
});
