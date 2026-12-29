// Three interactive physical models. Geometry uses the MIT-licensed Anatomy kit.
import * as k from './anatomy-kit/iso-kit.mjs';
import { writeFileSync } from 'node:fs';

const W = 850, H = 400;
const base = { x: -14, y: -19, w: 434, d: 176, r: 9 };
const plan = (x,y,w,d,r=2) => ({x,y,w,d,r});
const P = k.fitProjection(k.boxCorners(base,-20,110),W,H,{pad:27,azimuth:66,elevation:29});
const at = (x,y,z) => k.iso([x,y,z],P);
const solid = (shape, color, inner='') => k.solidSvg(shape,{tone:'lo',crease:'faint',className:color,inner});
const block = (x,y,w,d,z,h,color='metal',r=2) => solid(k.slabOf(plan(x,y,w,d,r),z,h,P,4,Math.min(.7,h/4)),color);
const round = (x,y,r,z,h,color='metal') => solid(k.cylinder(x,y,r,z,h,P,18),color);
const poly = (points,color) => `<path class="${color}" d="${k.pathOf(points.map(p=>k.iso(p,P)),true)}"/>`;
const label = (x,y,z,text,size=5.3) => `<g transform="${k.sideMatrix([0,y],0,P,'left')}"><text x="${x}" y="${-z}" font-size="${size}" class="engrave">${text}</text></g>`;
const face = (x,y,z,w,h,color) => poly([[x,y,z],[x+w,y,z],[x+w,y,z+h],[x,y,z+h]],color);
const screw = (x,y,z) => k.dotsSvg([at(x,y,z)],{size:1.15,tone:'mid'});
const frontScrew = (x,y,z) => k.dotsSvg([at(x,y,z)],{size:1.3,tone:'mid'});
const unit = (id,content) => `<g class="figure-unit" data-unit="${id}">${content}</g>`;
function basePlate() {
  let out=`<path class="iso-halo" d="${k.haloOf(base,-19,14,P)}"/>`;
  for(const [x,y] of k.corners(base,13).sort((a,b)=>k.depthOf([...a,0],P)-k.depthOf([...b,0],P))) out+=round(x,y,6,-18,7,'dark')+round(x,y,8,-11,3,'metal');
  out+=block(base.x,base.y,base.w,base.d,-8,8,'base',9);
  out+=k.lineSvg(k.planOutline(k.insetPlan(base,4),0,P),{tone:'lo'});
  for(const [x,y] of k.corners(base,8)) out+=round(x,y,2.1,0,.35,'dark')+screw(x,y,.35);
  return out;
}
function feet(x,y,w,d) {
  return [[x+5,y+5],[x+w-5,y+5],[x+5,y+d-5],[x+w-5,y+d-5]].sort((a,b)=>k.depthOf([...a,0],P)-k.depthOf([...b,0],P)).map(([a,b])=>round(a,b,3,0,4,'dark')).join('');
}
function terminal(x,y,z=0,caption='SEARCH') {
  let o=block(x+8,y+1,50,39,z,2,'dark',4)+block(x+25,y+2,16,11,z+2,10,'metal',3);
  o+=block(x,y,66,6,z+12,45,'metal',4)+block(x+2,y+6,62,1.7,z+15,39,'dark',2);
  o+=face(x+6,y+7.9,z+19,54,31,'screen');
  o+=face(x+10,y+8,z+43,36,2.5,'screen-line');
  for(let i=0;i<2;i++)o+=face(x+10,y+8,z+36-i*6,43-i*5,2,'screen-line');
  o+=label(x+10,y+8.1,z+22,caption,4.8);
  o+=frontScrew(x+61,y+8,z+16)+frontScrew(x+4,y+8,z+16);
  o+=block(x+1,y+43,64,27,z,3,'metal',3);
  for(let i=0;i<4;i++)for(let j=0;j<10;j++)o+=block(x+5+j*5.5,y+47+i*4.5,4.2,3.5,z+3,.9,'key',.5);
  return o;
}
function desk(x,y,w=88,d=99) {
  let o=feet(x,y,w,d);
  o+=block(x,y,w,d,4,17,'wood',3)+block(x,y,w,d,21,3,'cream',2);
  for(let i=0;i<3;i++){
    o+=face(x+4+i*(w-8)/3,y+d+.05,9,(w-8)/3-2,8,'drawer');
    o+=face(x+11+i*(w-8)/3,y+d+.1,12,8,2,'dark-face');
  }
  return o;
}
function book(x,y,z,w,d,color,h=5) {
  return block(x,y,w,d,z,h,color,1)+face(x+.8,y+d+.04,z+.8,w-1.6,h-1.6,'paper')+face(x+2,y+d+.06,z+1,w/4,1,'book-mark');
}
function stack(x,y,z,n=4,w=36,d=29){ let out='';for(let i=0;i<n;i++)out+=book(x+(i%2)*2,y+(i%2),z+i*5.5,w,d,['green','gold','rose','blue','wood'][i%5]);return out; }
function shelf(x,y,w=82,d=33,z=0){
  let s=block(x,y,w,d,z,4,'wood',1)+block(x,y,3,d,z+4,72,'wood',1)+block(x+w-3,y,3,d,z+4,72,'wood',1)+block(x+3,y,w-6,3,z+4,72,'wood',1);
  for(let r=0;r<3;r++){
    const floor=z+4+r*24;
    s+=block(x+3,y+3,w-6,d-3,floor,2,'cream',.5);
    for(let i=0;i<9;i++){const bx=x+6+i*7.7;const h=15+(i+r)%5;s+=block(bx,y+6,6.2,d-10,floor+2,h,['green','gold','rose','blue','cream'][(i+r)%5],.6)+face(bx+.8,y+d-3.9,floor+5,4.5,1.1,'paper')+face(bx+.8,y+d-3.9,floor+8,4.5,1.1,'paper');}
  }
  return s+block(x,y,w,d,z+76,3,'wood',1);
}
function reader(x,y,z){
  let o=block(x,y,62,52,z,3,'metal',3)+block(x+4,y+4,54,44,z+3,2,'dark',2);
  o+=block(x+8,y+10,46,30,z+5,1,'glass',2);
  for(let i=0;i<4;i++)o+=block(x+10+i*10,y+12,5,26,z+6,.4,'key',.6);
  o+=block(x+7,y+7,48,5,z+6,3,'green',1);
  o+=block(x+5,y+43,50,4,z+5,2,'green',1);
  for(let i=0;i<3;i++)o+=round(x+15+i*12,y+47,2,z+7,1,['green','gold','rose'][i]);
  return o;
}
function rack(x,y,z=0,color='metal'){
  let o=feet(x,y,73,51)+block(x,y,73,51,z+4,69,color,3);
  for(let i=0;i<5;i++){
    const level=z+9+i*11;
    o+=face(x+4,y+51.05,level,65,9,'dark-face');
    o+=face(x+8,y+51.1,level+2,40,5,'drawer');
    for(let j=0;j<6;j++)o+=face(x+10+j*5,y+51.15,level+3,2.5,2.7,'dark-face');
    o+=face(x+53,y+51.15,level+3,3,3,'led-green')+face(x+60,y+51.15,level+3,3,3,'led-gold');
    o+=frontScrew(x+6,y+51.2,level+7)+frontScrew(x+67,y+51.2,level+7);
  }
  for(let i=0;i<6;i++)o+=block(x+14+i*8,y+5,3,39,z+73,.45,'dark',.5);
  return o;
}
function tray(x,y,z,w=72){let s=block(x,y,w,44,z,2,'dark',2)+block(x+2,y+2,w-4,40,z+2,1,'cream',2);for(const dx of [0,w-3])s+=block(x+dx,y,3,44,z+2,5,'metal',.5);for(let i=0;i<4;i++)s+=screw(x+8+i*17,y+4,z+3);return s;}
function rail(x,y,w){let o=block(x,y,w,24,0,1.5,'dark',2);for(let i=0;i<w-4;i+=8)o+=block(x+3+i,y+2,5,20,1.5,1.8,'metal',.5);return o+block(x,y,w,2,3.3,1,'dark',.5)+block(x,y+22,w,2,3.3,1,'dark',.5);}
function token(x,y,z,color='green') {return block(x,y,18,15,z,2,color,1)+block(x+3,y+4,12,1.3,z+2,.3,'cream',.2)+block(x+3,y+8,7,1.3,z+2,.3,'cream',.2);}
function stageUnit(id,x,y,html){return unit(id,html+block(x+5,y+105,20,11,0,.7,'tag',1)+label(x+7,y+116.1,0.4,String(id+1),5));}
function stagePoints(xs,y=126){return xs.map(x=>at(x,y,4));}
const xs=[0,106,212,318];
function searchScene(){
  let s=basePlate()+rail(9,120,390);
  s+=stageUnit(0,0,1,desk(0,1)+terminal(11,8,24,'BOOK')+stack(4,81,24,1,21,12));
  s+=stageUnit(1,106,1,desk(106,1)+reader(119,12,24)+stack(121,72,24,2,40,21));
  s+=stageUnit(2,212,1,desk(212,1)+shelf(217,7,78,37,24)+stack(219,64,24,3,32,22));
  s+=stageUnit(3,318,1,desk(318,1)+terminal(329,8,24,'RESULT')+stack(323,78,24,2,24,14));
  return {s,points:stagePoints(xs.map(x=>x+41))};
}
function deploymentScene(){
  let s=basePlate()+rail(9,120,390);
  s+=stageUnit(0,0,1,desk(0,1)+terminal(11,8,24,'GIT')+stack(4,79,24,2,23,15));
  s+=stageUnit(1,106,1,desk(106,1)+shelf(111,8,78,38,24)+stack(120,72,24,2,36,21));
  s+=stageUnit(2,212,1,desk(212,1)+rack(218,7,24)+tray(220,66,24,62));
  s+=stageUnit(3,318,1,desk(318,1)+terminal(329,8,24,'WEB')+stack(325,78,24,1,23,14));
  return {s,points:stagePoints(xs.map(x=>x+41))};
}
function balanceScene(){
  let s=basePlate();
  const lanes=[0,141,282];
  for(let i=0;i<3;i++){
    let x=lanes[i];
    let o=desk(x,1,124,99)+rack(x+27,8,24)+tray(x+14,65,24,96);
    for(let j=0;j<3;j++){
      const tx=x+19+j*30;
      o+=block(tx,75,24,23,27,1,'key',1)+`<g data-ticket="${i}-${j}">${token(tx+3,79,28,i===0?'green':'blue')}</g>`;
    }
    o+=block(x+12,115,100,18,0,1.5,'dark',2)+block(x+16,118,92,12,1.5,.8,'cream',1);
    o+=label(x+20,133.2,1.0,['OFFICIAL','FORK A','FORK B'][i],5.3);
    s+=unit(i,o);
  }
  return {s,points:stagePoints(lanes.map(x=>x+60))};
}
const scenes={search:searchScene(),deploy:deploymentScene(),balance:balanceScene()};
const render = ({s,points},name) => ({svg:`<svg viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${name==='search'?'도서 검색 작업대':name==='deploy'?'코드 배포 작업대':'독립 검색 창구 모형'}"><g>${s}</g>${name==='balance'?'':`<g data-packet transform="translate(${points[0].join(' ')})"><rect x="-9" y="-7" width="18" height="13" rx="2" class="packet"/><path d="M-5 -3H5M-5 1H2" class="packet-mark"/></g>`}</svg>`,points});
const content=Object.fromEntries(Object.entries(scenes).map(([name,scene])=>[name,render(scene,name)]));
writeFileSync(new URL('../site/assets/figures.js',import.meta.url),`// Generated by tools/build_homepage_figures.mjs\nexport const figures = ${JSON.stringify(content)};\n`);
