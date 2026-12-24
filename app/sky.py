# Copyright (c) 2026 Ankan Ghosh
# All rights reserved.

"""The hour-of-day chart, drawn over a day sky that is torn open to the night.

The torn edge sits between 04:00 and 06:00, the two hours with no orders. Sky, stars and paper are all
generated in the shader, so there are no image files. Without WebGL a plain gradient is shown instead.
"""
import streamlit as st

HTML = """<figure class="sky"><canvas aria-hidden="true"></canvas><div class="copy"><p class="who"></p><p class="say" role="heading" aria-level="1"></p><p class="sub"></p></div>
<svg role="img"></svg><div class="tip" hidden></div></figure><div class="axis" aria-hidden="true"></div>"""

CSS = """
:host {display: block}
.sky {position: relative; margin: 0; height: clamp(600px, 50vw, 690px); overflow: hidden; background: linear-gradient(100deg, #0A1450 0 20.5%, #2F6BF0 21% 100%); cursor: crosshair; touch-action: pan-y;
  font-family: 'Inter Tight', 'Helvetica Neue', Arial, sans-serif; letter-spacing: -.01em}
canvas, svg {position: absolute; inset: 0; width: 100%; height: 100%; display: block} svg {pointer-events: none}
.copy {position: absolute; left: 30px; top: 28px; z-index: 1; width: min(54%, 660px); color: #fff; pointer-events: none}
.sky.dayonly .copy {width: min(60%, 700px)} .sky.dayonly svg {z-index: 1} .sky.dayonly::after {content: ''; position: absolute; inset: 0; pointer-events: none; background: radial-gradient(ellipse 75% 70% at 12% 8%, rgba(14,42,170,.88) 25%, rgba(14,42,170,0) 100%)}
p {margin: 0} .who {font-size: 15px; font-weight: 500; opacity: .86} @media (max-width: 999px) {.who::before {content: 'Zippto Night Owl. '}}
.say {font-family: Newsreader, 'Iowan Old Style', Georgia, serif; font-weight: 320; font-size: clamp(38px, 4.5vw, 62px); line-height: .98; letter-spacing: -.042em; margin: 14px 0 14px -2px}
.say span {display: block; overflow: hidden; padding-bottom: .12em; margin-bottom: -.1em} .say i {display: block; font-style: normal}
.sub {font-size: 16px; line-height: 1.42; color: #DCE4FF; max-width: 50ch}
rect.b {transition: y .7s cubic-bezier(.2,.8,.2,1), height .7s cubic-bezier(.2,.8,.2,1)} rect.hit {fill: transparent; pointer-events: all}
.tag {position: absolute; z-index: 1; background: #fff; color: #0B0B0F; padding: 5px 10px 6px; font-size: 15px; font-weight: 500; white-space: nowrap; pointer-events: none; font-variant-numeric: tabular-nums}
.tag {transition: opacity .15s} .over .tag {opacity: 0} .tag b {font-weight: 600} .tip {position: absolute; z-index: 2; background: #0B0B0F; color: #fff; padding: 9px 12px; font-size: 14px; line-height: 1.45; pointer-events: none; white-space: nowrap; font-variant-numeric: tabular-nums} .tip b {font-size: 17px; font-weight: 600}
.axis {position: relative; height: 30px; font: 400 14px 'Inter Tight', sans-serif; color: #5F6472} .axis span {position: absolute; top: 8px; transform: translateX(-50%); white-space: nowrap}
@media (max-width: 760px) {.sky {height: 640px} .copy, .sky.dayonly .copy {left: 18px; right: 18px; top: 20px; width: auto} .say {font-size: min(8.1vw, 44px)} .sub {font-size: 15px} .tag {font-size: 13px; line-height: 1.25; padding: 4px 7px 5px} .tag b {display: block}}
"""

JS = r"""
const NOISE = `precision highp float;
float h(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*f*(f*(f*6.-15.)+10.);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}
float fbm(vec2 p){float a=.5,s=0.;for(int i=0;i<6;i++){s+=a*n(p);p=mat2(1.6,1.2,-1.2,1.6)*p+7.1;a*=.5;}return s;}`;
// Pass 1 paints the two skies once, side by side in one texture: day on the left half, night on the right.
const PAINT = NOISE + `
uniform vec2 R;
float dens(vec2 p){vec2 q=vec2(fbm(p*1.1),fbm(p*1.1+5.2));float b=fbm(p+.9*q);float puff=1.-abs(2.*fbm(p*2.1+q*1.4)-1.);return b*.72+puff*.36;}
vec3 day(vec2 u){vec3 c=mix(vec3(.36,.60,.99),vec3(.09,.25,.87),smoothstep(0.,1.,u.y));
  vec2 p=u*vec2(3.6,2.5)+vec2(3.3,1.7);float d=dens(p),l=dens(p+vec2(-.10,.17));
  float bank=.10*smoothstep(.45,1.,u.x)+.05*sin(u.x*5.+1.);float m=smoothstep(.60,.80,d+bank-.05*u.y);
  float lit=clamp(.62+(d-l)*3.4+.25*(u.y-.4),0.,1.);vec3 cl=mix(vec3(.55,.68,.95),vec3(1.,.995,.98),lit);
  return mix(c,cl,m*(.72+.28*lit));}
vec3 night(vec2 u){vec3 c=mix(vec3(.075,.17,.56),vec3(.022,.035,.17),smoothstep(0.,.95,u.y));
  float band=exp(-pow((u.y-.42-.55*(u.x-.2)+.12*(fbm(u*4.)-.5))*4.2,2.));float dust=fbm(u*vec2(9.,7.));
  c+=band*(.10+.25*dust*dust)*vec3(.55,.62,1.);
  for(int k=0;k<4;k++){float s=k==0?26.:k==1?48.:k==2?90.:150.;vec2 g=u*vec2(1.78,1.)*s+float(k)*17.3,i=floor(g),f=fract(g)-.5;
    float r=h(i+3.7),keep=step(k==3?.80-.35*band:.90-.1*band,r);vec2 o=(vec2(h(i+1.3),h(i+9.1))-.5)*.7;float dd=length(f-o);
    float size=(k==0?.05:k==1?.075:k==2?.11:.16)*(.6+.7*h(i+5.));float a=keep*(smoothstep(size,0.,dd)+.12*smoothstep(size*4.,0.,dd));
    c+=a*mix(vec3(.72,.80,1.),vec3(1.,.90,.74),h(i+2.))*(k==3?.55:.95);}
  return c;}
void main(){vec2 u=gl_FragCoord.xy/R;gl_FragColor=vec4(u.x<.5?day(vec2(u.x*2.,u.y)):night(vec2(u.x*2.-1.,u.y)),1.);}`;
// Pass 2 tears one over the other.
const TEAR = NOISE + `
uniform vec2 R;uniform sampler2D T;uniform float t,gap,sweep,knee;uniform vec2 m;uniform vec4 c[16];
vec3 pick(float half_,vec2 u){u=clamp(u,.004,.996);return texture2D(T,vec2(u.x*.5+half_,u.y)).rgb;}
float smax(float a,float b,float k){float q=max(k-abs(a-b),0.)/k;return max(a,b)+q*q*k*.25;}
void main(){vec2 u=gl_FragCoord.xy/R;float asp=R.x/R.y;vec2 p=vec2(u.x*asp,u.y);
  float up=smoothstep(knee-.02,knee+.20,u.y);float edge=mix(gap,sweep,up);
  float f=(edge-u.x)*asp+(n(p*3.1+4.)-.5)*mix(.035,.16,up);
  for(int i=0;i<16;i++){if(c[i].z>.001)f=smax(f,c[i].z-length(p-c[i].xy)+(n(p*9.+float(i))-.5)*.05,.045);}
  f+=(n(p*13.)-.5)*.036+(n(p*42.)-.5)*.018+(n(p*120.)-.5)*.006;
  vec2 z=(u-.5)*.94+.5;vec2 flow=vec2(fbm(p*1.6+t*.02),fbm(p*1.6+9.-t*.02))-.5;
  vec3 sky=pick(0.,z+vec2(.012*sin(t*.052),0.)+flow*.010+m*.006);
  vec3 star=pick(.5,z-m*.016);
  float w=mix(.006,.022,n(p*17.+2.));float dist=-f;
  float lip=smoothstep(w+.05,w,dist);sky*=1.-.16*lip;sky+=.10*smoothstep(w+.007,w,dist)*step(w,dist);
  vec3 fibre=vec3(.985,.98,.965)-.07*n(p*vec2(160.,210.))-.05*n(p*60.);fibre*=mix(.80,1.,smoothstep(0.,w*.55,dist));
  vec3 paper=mix(fibre,sky,smoothstep(w-.0015,w+.0015,dist));
  star*=mix(.42,1.,smoothstep(0.,.075,f));
  vec3 o=mix(paper,star,smoothstep(-.0012,.0012,f));
  o+=(h(gl_FragCoord.xy+fract(t)*91.)-.5)*.018;gl_FragColor=vec4(o,1.);}`;

function paint(root, S) {
  const cv = root.querySelector("canvas"), gl = cv.getContext("webgl", {antialias: false, preserveDrawingBuffer: true});
  if (!gl) return null;
  const prog = fs => {
    const p = gl.createProgram();
    for (const [k, src] of [[gl.VERTEX_SHADER, "attribute vec2 a;void main(){gl_Position=vec4(a,0.,1.);}"], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(k); gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) { console.error(gl.getShaderInfoLog(s)); return null; }
      gl.attachShader(p, s);
    }
    gl.bindAttribLocation(p, 0, "a"); gl.linkProgram(p); return gl.getProgramParameter(p, gl.LINK_STATUS) ? p : null;
  };
  const A = prog(PAINT), B = prog(TEAR); if (!A || !B) return null;
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
  const W = Math.min(gl.getParameter(gl.MAX_TEXTURE_SIZE), 3840), H = 1080, tex = gl.createTexture(), fb = gl.createFramebuffer();
  gl.bindTexture(gl.TEXTURE_2D, tex); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, W, H, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
  for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
  gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
  gl.viewport(0, 0, W, H); gl.useProgram(A); gl.uniform2f(gl.getUniformLocation(A, "R"), W, H); gl.drawArrays(gl.TRIANGLES, 0, 3);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null); gl.useProgram(B);
  const U = {}; for (const k of ["R", "t", "gap", "sweep", "knee", "m", "c"]) U[k] = gl.getUniformLocation(B, k);
  return t => {
    const dpr = Math.min(devicePixelRatio || 1, 1.5), w = Math.round(cv.clientWidth * dpr), h = Math.round(cv.clientHeight * dpr);
    if (!w || !h) return; if (cv.width !== w || cv.height !== h) { cv.width = w; cv.height = h; }
    gl.viewport(0, 0, w, h); gl.uniform2f(U.R, w, h); gl.uniform1f(U.t, t); gl.uniform1f(U.gap, S.gap); gl.uniform1f(U.sweep, S.sweep); gl.uniform1f(U.knee, S.knee); gl.uniform2f(U.m, S.mx, S.my);
    const a = new Float32Array(64); S.tears.slice(-16).forEach((k, i) => { const age = (t - k.t0) / k.life; if (age >= 1) return;
      const r = k.r * Math.min(1, age / .07) * (1 - Math.max(0, age - .25) ** 2 * 1.777); a.set([k.x, k.y, Math.max(r, 0), 0], i * 4); });
    gl.uniform4fv(U.c, a); gl.drawArrays(gl.TRIANGLES, 0, 3);
  };
}

export default function ({parentElement: root, data: d}) {
  const el = root.querySelector(".sky"), svg = root.querySelector("svg"), tip = root.querySelector(".tip"), axis = root.querySelector(".axis"), $ = q => root.querySelector(q);
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let S = root._sky;
  if (!S) { S = root._sky = {gap: 0, sweep: 0, knee: .5, mx: 0, my: 0, tears: [], bars: new Map(), born: performance.now() / 1000}; const draw = () => { try { S.draw = paint(root, S); } catch (e) { console.error(e); S.draw = null; } };  // the bars must appear even if the sky cannot
    const cv = root.querySelector("canvas"); cv.addEventListener("webglcontextlost", e => { e.preventDefault(); S.draw = null; }); cv.addEventListener("webglcontextrestored", () => { draw(); S.wake?.(); }); draw(); }
  $(".who").textContent = d.who; $(".sub").textContent = d.sub;
  const key = d.say.join("|"); if (S.key !== key) { S.key = key; const say = $(".say"); say.replaceChildren(...d.say.map(x => { const s = document.createElement("span"), i = document.createElement("i"); i.textContent = x; s.append(i); return s; })); }
  el.classList.toggle("dayonly", !d.night); svg.setAttribute("aria-label", d.alt);

  const layout = () => {
    const w = el.clientWidth, h = el.clientHeight, small = w < 700; if (!w) return;
    const L = small ? 40 : 62, Rr = small ? 8 : 24, step = (w - L - Rr) / 24, top = h * (small ? .60 : .515), bot = h - 22;
    const lo = Math.min(0, ...d.rows.map(r => r.m)), hi = Math.max(0, ...d.rows.map(r => r.m)), Y = v => bot - (v - lo) / ((hi - lo) || 1) * (bot - top), X = i => L + i * step;
    S.size = Math.min(1, w / h / 1.1); S.goal = {gap: !d.night ? -.6 : !d.day ? 1.6 : X(5) / w, sweep: !d.night ? -.6 : !d.day ? 1.6 : small ? 1.5 : .655, knee: 1 - (small ? .555 : .47)};
    if (!S.open) { S.open = 1; S.sweep = S.goal.sweep; }  // the headline sits on the upper half, so only the lower half opens
    const NS = "http://www.w3.org/2000/svg", mk = (t, a) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); return e; };
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`); svg.querySelectorAll(".g").forEach(e => e.remove());
    const span = hi - lo, st = [10, 20, 25, 50, 100, 200, 500].find(s => span / s <= 4) || 1000;
    for (let v = Math.ceil(lo / st) * st; v <= hi; v += st) {
      svg.prepend(mk("line", {class: "g", x1: L, x2: w - Rr, y1: Y(v), y2: Y(v), stroke: "#fff", "stroke-opacity": v ? .28 : 0}));
      const t = mk("text", {class: "g", x: L - 8, y: Y(v) + 5, "text-anchor": "end", fill: "#fff", stroke: d.night ? "#14308F" : "#2350D0", "stroke-width": 3.5, "stroke-linejoin": "round", "paint-order": "stroke", "font-size": small ? 12 : 14, "font-family": "Inter Tight, sans-serif"}); t.textContent = (v < 0 ? "\u2212" : "") + "\u20B9" + Math.abs(v); svg.append(t);
    }
    const seen = new Set();
    for (const r of d.rows) {
      seen.add(r.h); let b = S.bars.get(r.h); const fresh = !b;
      if (fresh) { b = {bar: mk("rect", {class: "b", y: Y(0), height: 0}), hit: mk("rect", {class: "hit g0"})}; S.bars.set(r.h, b); }
      svg.append(b.bar, b.hit);
      const set = () => { b.bar.setAttribute("y", r.m > 0 ? Y(r.m) : Y(0)); b.bar.setAttribute("height", Math.abs(Y(r.m) - Y(0))); };
      b.bar.setAttribute("x", X(r.h) + step * .14); b.bar.setAttribute("width", step * .72); b.bar.setAttribute("fill", r.n ? d.nightColor : d.dayColor);
      for (const [k, v] of Object.entries({x: X(r.h), width: step, y: top - 10, height: bot - top + 20})) b.hit.setAttribute(k, v);
      fresh && !calm ? requestAnimationFrame(() => requestAnimationFrame(set)) : set();
      b.hit.onpointermove = () => { tip.hidden = false; tip.replaceChildren(); r.tip.forEach((x, i) => { const e = document.createElement(i === 1 ? "b" : "span"); e.textContent = x; tip.append(e, document.createElement("br")); });
        const tw = tip.offsetWidth; tip.style.left = Math.max(6, Math.min(w - tw - 6, X(r.h + .5) - tw / 2)) + "px"; tip.style.top = Math.max(6, Math.min(Y(Math.max(r.m, 0)), h) - tip.offsetHeight - 12) + "px"; for (const [k, o] of S.bars) o.bar.style.opacity = k === r.h ? 1 : .8; el.classList.add("over"); };
      b.hit.onpointerleave = () => { tip.hidden = true; el.classList.remove("over"); for (const o of S.bars.values()) o.bar.style.opacity = 1; };
    }
    for (const [k, b] of S.bars) if (!seen.has(k)) { b.bar.remove(); b.hit.remove(); S.bars.delete(k); }
    svg.append(mk("line", {class: "g", x1: L, x2: w - Rr, y1: Y(0), y2: Y(0), stroke: "#fff", "stroke-width": 1.5}));
    root.querySelectorAll(".tag").forEach(e => e.remove());
    for (const g of d.tags) { const e = document.createElement("div"); e.className = "tag"; const b = document.createElement("b"); b.textContent = g.v; e.append(g.n + " ", b); el.append(e);
      const mid = g.night ? X(0) + step * .14 : X(15) - e.offsetWidth / 2; e.style.left = mid + "px"; e.style.top = Y(Math.max(g.top, 0)) - e.offsetHeight - (g.night ? 9 : 10) + "px"; }
    axis.replaceChildren(...[0, 4, 8, 12, 16, 20, 24].filter(i => !small || i % 8 === 0).map(i => { const s = document.createElement("span"); s.textContent = i === 0 ? "Midnight" : i === 12 ? "Noon" : i === 24 ? "Midnight" : i < 12 ? i + " AM" : i - 12 + " PM"; s.style.left = X(i) + "px"; if (i === 0) s.style.transform = "none"; if (i === 24) s.style.transform = "translateX(-100%)"; return s; }));
  };
  layout();
  if (calm || !S.draw) Object.assign(S, S.goal);
  const now = () => performance.now() / 1000 - S.born;
  let last = null, raf = 0, on = true;
  const at = e => { const r = el.getBoundingClientRect(); return [(e.clientX - r.left) / r.height, 1 - (e.clientY - r.top) / r.height, (e.clientX - r.left) / r.width - .5, .5 - (e.clientY - r.top) / r.height]; };
  const move = e => { const [x, y, mx, my] = at(e); S.tx = mx; S.ty = my; if (calm) return;
    if (!last || Math.hypot(x - last[0], y - last[1]) > .055 * S.size) { last = [x, y]; S.tears.push({x, y, r: (y < S.goal.knee ? .038 : .07 + .03 * Math.random()) * S.size, t0: now(), life: 2.8}); if (S.tears.length > 16) S.tears.shift(); } };
  const down = e => { if (calm) return; const [x, y] = at(e); S.tears.push({x, y, r: (y < S.goal.knee ? .08 : .17) * S.size, t0: now(), life: 4.2}); };
  el.addEventListener("pointermove", move); el.addEventListener("pointerdown", down);
  const frame = () => {
    raf = 0; if (!on || !S.draw) return; const g = S.goal || S, t = now(), dt = Math.min(t - (S.seen ?? t - .016), .35), k = calm ? 1 : 1 - Math.exp(-dt * 3.6); S.seen = t;
    for (const q of ["gap", "sweep"]) S[q] += (g[q] - S[q]) * k; S.knee = g.knee; S.mx += ((S.tx || 0) - S.mx) * k; S.my += ((S.ty || 0) - S.my) * k;
    S.draw(calm ? 0 : now()); if (!calm) raf = requestAnimationFrame(frame);
  };
  S.wake = () => { if (on && !raf) raf = requestAnimationFrame(frame); };
  const io = new IntersectionObserver(([x]) => { on = x.isIntersecting; if (on && !raf) raf = requestAnimationFrame(frame); }); io.observe(el);
  const ro = new ResizeObserver(() => { layout(); if (calm && S.draw) { Object.assign(S, S.goal); S.draw(0); } }); ro.observe(el);
  return () => { cancelAnimationFrame(raf); io.disconnect(); ro.disconnect(); el.removeEventListener("pointermove", move); el.removeEventListener("pointerdown", down); };
}
"""

_mount = st.components.v2.component("night_sky", html=HTML, css=CSS, js=JS)


def hero(data):
    _mount(key="sky", data=data)
