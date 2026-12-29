import { test } from "node:test";
import assert from "node:assert/strict";
import locationControl from "../booktoss/ui/assets/location_control.js";

test("GPS only on click, single pending request, mobile dismissal and retry", t => {
    let request, output, collapsed = 0;
    const button = {};
    Object.defineProperty(globalThis, "navigator", {configurable:true, value:{
        geolocation:{getCurrentPosition(ok, fail, options) { request = {ok, fail, options}; }}
    }});
    globalThis.window = {isSecureContext:true, matchMedia:()=>({matches:true})};
    globalThis.document = {querySelector:()=>({click:()=>collapsed++})};
    locationControl({parentElement:{querySelector:()=>button}, data:"현재 위치 사용",
        setTriggerValue:(key,value)=>{ assert.equal(key,"location"); output = value; }});
    assert.equal(request,undefined);
    button.onclick();
    assert.ok(button.disabled);
    assert.equal(request.options.timeout,10000);
    assert.equal(request.options.maximumAge,0);
    request.fail({code:3});
    assert.deepEqual(output,{error:3});
    assert.equal(button.disabled,false);
    button.onclick();
    request.ok({coords:{latitude:37, longitude:127, accuracy:15}});
    assert.deepEqual(output,{lat:37, lon:127, accuracy:15});
    assert.equal(collapsed,2);
    button.onclick();
    request.fail({code:1});
    assert.deepEqual(output,{error:1});
    assert.equal(button.disabled,false);
});
