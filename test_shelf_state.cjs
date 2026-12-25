const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const shelfState = vm.runInNewContext(fs.readFileSync(__dirname + '/shelf_state.js', 'utf8') + '\nshelfState');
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
