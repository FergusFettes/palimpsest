// The map: terrain and layers on the GPU, rivers, names and markers on a canvas above it.
// Positions are metres from the simulated square's top left corner, y down.
const VERT = `#version 300 es
in vec2 a;void main(){gl_Position=vec4(a,0,1);}`;
const FRAG = `#version 300 es
precision highp float;precision highp int;
out vec4 o;
uniform vec2 uC,uRes,uSize,uCtx;uniform float uFell,uFc,uFt,uS,uCell,uEx,uStep,uRelief;uniform int uMode,uSmooth,uHas,uCrown;
uniform sampler2D uElev,uLand,uCE,uCL,uCol,uTree,uCover,uTree0,uCover0,uFelled;
const vec3 L=normalize(vec3(-.55,-.6,.62));
vec3 cov(vec2 q){return mix(texture(uCover0,q).rgb,texture(uCover,q).rgb,uFc);} // cover, height, burned
float h1(vec2 p){p=fract(p*vec2(.1031,.1137));p+=dot(p,p.yx+33.33);return fract((p.x+p.y)*p.x*7.13);}
vec4 w(float t){float a=1.-t;return vec4(a*a*a,3.*t*t*t-6.*t*t+4.,3.*a*a*a-6.*a*a+4.,t*t*t)/6.;}
vec4 dw(float t){float a=1.-t;return vec4(-a*a,3.*t*t-4.*t,-3.*a*a+4.*a,t*t)/2.;}
vec3 spline(sampler2D T,vec2 q){ivec2 n=textureSize(T,0)-1;vec2 b=floor(q-.5),t=q-.5-b;vec4 X=w(t.x),Y=w(t.y),DX=dw(t.x),DY=dw(t.y);vec3 s=vec3(0);
 for(int j=0;j<4;j++)for(int i=0;i<4;i++){float v=texelFetch(T,clamp(ivec2(b)+ivec2(i-1,j-1),ivec2(0),n),0).r;s+=v*vec3(X[i]*Y[j],DX[i]*Y[j],X[i]*DY[j]);}return s;}
vec3 ground(float e){vec3 c=mix(vec3(.80,.81,.60),vec3(.83,.77,.58),smoothstep(20.,220.,e));c=mix(c,vec3(.74,.66,.54),smoothstep(220.,520.,e));return mix(c,vec3(.80,.78,.74),smoothstep(560.,900.,e));}
// colour, and the shape of its kind: 0 broad, 1 pointed, 2 low, 3 thin
vec4 tree(vec2 u,vec2 q){vec2 J=uSmooth==1?vec2(h1(u+3.7)+h1(u+41.3),h1(u+17.9)+h1(u+53.1))-1.:vec2(0);ivec2 cl=clamp(ivec2(floor(q/uCell+.8*J)),ivec2(0),textureSize(uTree,0)/4-1),tx=cl*4+ivec2(vec2(h1(u+5.3),h1(u+29.9))*3.999);
 vec4 a=texelFetch(uTree0,tx,0),b=texelFetch(uTree,tx,0);return vec4(mix(a.rgb,b.rgb,uFt),floor(b.a*3.+.5));}
// Crowns in whole pixels, eight to a tree. Which pixels a tree fills hangs on its place alone, so it does not flicker.
// v: from the tree, in half tree spacings, y down; z: the pixel's own chance; b: the tree's; returns brightness, or 0 outside.
float above(vec2 v,int k,float r,float z,float b){float t=atan(v.y,v.x),l=length(v)/r;
 if(k==1){l*=1.22;return l>.74+.42*z?0.:l<.28?1.24:v.x+v.y<-.1?1.04:.8;}
 if(k==2){float m=9.;for(int i=0;i<3;i++){float a=6.28*b+2.1*float(i);m=min(m,length(v/r-.48*vec2(cos(a),sin(a)))/.5);}return m>.8+.4*z?0.:m<.4?1.1:.9;}
 if(k==3){l*=1.12;if(l>.75+.45*z||(l>.35&&z>.8))return 0.;return v.x+v.y<0.?1.1:.92;}
 l/=1.+.09*sin(3.*t+6.28*b)+.07*sin(5.*t+20.*b);if(l>.78+.36*z)return 0.;return l>.6&&v.x+v.y>.2*r?.76:v.x+v.y<-.35*r?1.12:.94+.08*z;}
float beside(vec2 v,int k,float r,float z,float b,float e){float y=-v.y/r,x=v.x/r;if(y<0.)return 0.;float a=abs(x);
 if(k==1){if(y>2.5)return 0.;if(y<.2)return a<e?.45:0.;float w=.74*(1.-(y-.2)/2.3)*(1.1-.35*fract(y*1.7+b));return a>max(w,e*.8)?0.:x<-.1?1.1:x>.22?.72:.92;}
 if(k==2){float m=9.;for(int i=0;i<3;i++){float c=float(i)-1.;m=min(m,length(vec2(x-.5*c,y-.38-.14*sin(9.*b+2.*c))/vec2(.45,.42)));}return m>.85+.3*z?0.:y<.2?.74:x<0.?1.08:.94;}
 if(k==3){if(y<.4&&a<e)return .5;vec2 q=vec2(x/.42,(y-1.2)/.95);float l=length(q);if(l>.85+.3*z||(l>.45&&z>.84))return 0.;return x<0.?1.12:.88;}
 if(y<.36&&a<e*1.6)return .45;vec2 q=vec2(x/.95,(y-1.02)/.74);float l=length(q)/(1.+.13*sin(4.*atan(q.y,q.x)+6.28*b));if(l>.88+.22*z)return 0.;return q.x+(-q.y)<-.35?1.14:q.x-q.y>.45?.74:.93+.08*z;}
void main(){
 vec2 f=vec2(gl_FragCoord.x,uRes.y-gl_FragCoord.y),p=uC+(f-.5*uRes)/uS;
 bool inn=all(greaterThanEqual(p,vec2(0)))&&all(lessThan(p,uSize));
 vec3 E,M;float k;
 if(inn){E=spline(uElev,p/uCell);M=spline(uLand,p/uCell);k=uCell;}
 else if(uHas==1){vec2 q=(p+uCtx)/1000.;E=spline(uCE,q);M=spline(uCL,q);k=1000.;}
 else{E=vec3(0);M=vec3(0);k=uCell;}
 vec2 g=E.yz/k;vec3 n=normalize(vec3(-g*uEx,1.));float sh=dot(n,L)/L.z;sh=clamp(mix(1.,sh,uRelief),.5,1.28);
 vec3 c=ground(E.x);bool data=inn&&uMode==1;
 if(inn&&uMode==0&&uCrown>0){
  float s=max(8.,exp2(floor(log2(20./uS*(uRes.x>2200.?1.6:1.))))),P=s/8.;vec2 pp=(floor(p/P)+.5)*P,id=floor(pp/s);float best=-9.,down=-9.,char=0.,z=h1(floor(p/P)*1.37+7.7),lit=0.;vec3 hue=vec3(0);
  c=mix(c,vec3(.33,.40,.25),.6*cov(pp/uSize).r);
  for(int j=-1;j<=(uCrown==2?2:1);j++)for(int i=-1;i<=1;i++){vec2 u=id+vec2(i,j);float a=h1(u),b=h1(u+71.7),d=h1(u+13.1);vec2 q=(floor((u+.5+.36*(vec2(a,b)*2.-1.))*8.)+.5)*P;
   if(any(lessThan(q,vec2(0)))||any(greaterThan(q,uSize)))continue;
   vec3 cv=cov(q/uSize);vec2 v=(pp-q)/(.5*s);if(cv.b>.001&&h1(u+97.3)<cv.b)char=max(char,step(dot(v,v),.7+.5*z));
   bool fell=false;if(uFell>0.){vec2 y=texture(uFelled,q/uSize).rg;fell=y.g>.001&&d>=y.r&&d<y.r+y.g;}
   if(!fell&&(cv.r<.003||d>cv.r*1.02))continue;
   vec4 t=tree(u,q);int k=int(t.a);float r=.72+.5*cv.g+.2*b,m,rank;
   if(uCrown==2){r*=1.12;m=beside(v,k,r,z,b,.13/r);rank=q.y/s-id.y;}else if(uCrown==1){m=above(v,k,1.32*r,z,b);rank=a;}
   else{float l=length(v)/(1.35*r);m=l>.75+.35*z?0.:(k==1?.86:.92)+.2*floor(3.*h1(floor(p/P)+3.3))/3.-(l>.72?.16:0.);rank=.35*a-l-.3*h1(floor(p/P)*.73+u);}
   if(m<=0.)continue;
   if(fell)down=max(down,rank);
   if(!fell&&rank>best){best=rank;hue=t.rgb;lit=m;}}
  if(lit>0.)c=hue*lit;
  c=mix(c,vec3(.13,.10,.09),char*(lit>0.?.6:.82));
  if(down>-9.)c=mix(c,vec3(.86,.10,.10)*(.86+.2*z),uFell);
 }
 if(inn&&uMode==0&&uCrown==0){
  float s=max(8.,exp2(floor(log2(10./uS*(uRes.x>2200.?1.6:1.)))));vec2 id=floor(p/s);float best=-1.,down=-1.,char=0.;vec3 red=vec3(0);
  c=mix(c,vec3(.33,.40,.25),.55*cov(p/uSize).r);
  for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){vec2 u=id+vec2(i,j);float a=h1(u),b=h1(u+71.7),d=h1(u+13.1);vec2 q=(u+.5+.42*(vec2(a,b)*2.-1.))*s;
   if(any(lessThan(q,vec2(0)))||any(greaterThan(q,uSize)))continue;
   vec3 cv=cov(q/uSize);if(cv.b>.001&&h1(u+97.3)<cv.b){vec2 z=(p-q)/(s*.8);char=max(char,1.-smoothstep(.55,1.,dot(z,z)));}
   float r=s*(.40+.30*cv.g+.12*b);vec2 v=(p-q)/r;float l=dot(v,v);if(l>1.)continue;
   if(uFell>0.&&a>down){vec2 z=texture(uFelled,q/uSize).rg;if(z.g>.001&&d>=z.r&&d<z.r+z.g){down=a;red=vec3(.86,.10,.10)*(.9+.12*b)*(1.-.17*dot(v,vec2(.62,.68))-.26*l*l);}}
   if(cv.r<.003||d>cv.r*1.02||a<best)continue;best=a;
   vec3 t=tree(u,q).rgb;c=t*(.84+.13*b)*(1.-.17*dot(v,vec2(.62,.68))-.26*l*l);}
  c=mix(c,vec3(.13,.10,.09),char*(best<0.?.82:.6));
  if(down>=0.)c=mix(c,red,uFell);
 }
 if(data){vec4 v=texture(uCol,p/uSize);
  if(v.a<.5){float t=mod(f.x+f.y,9.);c=mix(vec3(.86,.86,.83),vec3(.62,.62,.60),step(t,1.6));}else c=v.rgb/v.a;}
 c*=data?clamp(mix(1.,sh,.45),.74,1.04):sh;
 if(uStep>0.&&!(uMode==1&&uSmooth==0)){float q=E.x/uStep,d=length(g)/uS/uStep,a=abs(fract(q-.5)-.5)/max(d,1e-6);bool big=abs(mod(floor(q+.5),5.))<.5;
  float t=(1.-smoothstep(big?.7:.35,big?1.5:1.1,a))*(d<.35?1.:0.);c=mix(c,vec3(.55,.33,.18),t*(big?.5:.3)*(inn&&uMode==0?.4:1.));}
 float aa=max(length(M.yz)/k/uS*.8,.004),wet=1.-smoothstep(.5-aa,.5+aa,M.x);
 vec3 sea=mix(vec3(.43,.63,.73),vec3(.68,.83,.86),smoothstep(.02,.5,M.x));sea=mix(sea,vec3(.25,.45,.56),(1.-smoothstep(.0,3.*aa,abs(M.x-.5)))*.55);
 c=mix(c,sea,wet);
 if(!inn){float y=dot(c,vec3(.3,.6,.1));c=mix(mix(c,vec3(y),.45),vec3(.88,.88,.84),.38);}
 o=vec4(c,1);}`;

// Where the panels lie, which names keep clear of. Measured four times a second at most: asking makes the browser lay out the page.
let seen = [], asked = -1e9;
const panels = () => { const t = performance.now(); if (t - asked > 250) { asked = t; seen = [...document.querySelectorAll("section.p,#scale")].map(e => e.getBoundingClientRect()).filter(q => q.width); } return seen; };

export class Atlas {
  constructor(gl, top) {
    this.el = gl; this.top = top; this.x = top.getContext("2d");
    const g = this.g = gl.getContext("webgl2", {antialias: false, preserveDrawingBuffer: true});
    if (!g) throw Error("This page needs WebGL 2, which this browser has turned off.");
    const pr = this.pr = g.createProgram();
    for (const [t, s] of [[g.VERTEX_SHADER, VERT], [g.FRAGMENT_SHADER, FRAG]]) {
      const h = g.createShader(t); g.shaderSource(h, s); g.compileShader(h);
      if (!g.getShaderParameter(h, g.COMPILE_STATUS)) throw Error(g.getShaderInfoLog(h));
      g.attachShader(pr, h);
    }
    g.linkProgram(pr); g.useProgram(pr);
    g.bindBuffer(g.ARRAY_BUFFER, g.createBuffer()); g.bufferData(g.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), g.STATIC_DRAW);
    const a = g.getAttribLocation(pr, "a"); g.enableVertexAttribArray(a); g.vertexAttribPointer(a, 2, g.FLOAT, false, 0, 0);
    g.pixelStorei(g.UNPACK_ALIGNMENT, 1);
    this.tex = {}; ["uElev", "uLand", "uCE", "uCL", "uCol", "uTree", "uCover", "uTree0", "uCover0", "uFelled"].forEach((n, i) => { this.tex[n] = [i, g.createTexture()]; g.uniform1i(g.getUniformLocation(pr, n), i); });
    this.u = n => g.getUniformLocation(pr, n);
    this.cam = {x: 0, y: 0, s: 1}; this.show = {rivers: true, names: true, contours: true, relief: true, cells: false}; this.moving = false;
    this.mode = 0; this.fade = {uCover: 1, uTree: 1}; this.fell = 0; this.crown = 4; this.marks = () => {};
  }
  put(n, w, h, kind, data, smooth) {
    const g = this.g, [i, t] = this.tex[n], F = {f: [g.R32F, g.RED, g.FLOAT], r: [g.R8, g.RED, g.UNSIGNED_BYTE], rg: [g.RG8, g.RG, g.UNSIGNED_BYTE], c: [g.RGBA8, g.RGBA, g.UNSIGNED_BYTE]}[kind];
    g.activeTexture(g.TEXTURE0 + i); g.bindTexture(g.TEXTURE_2D, t);
    if (t.size === `${kind}${w}x${h}`) g.texSubImage2D(g.TEXTURE_2D, 0, 0, 0, w, h, F[1], F[2], data);
    else { g.texImage2D(g.TEXTURE_2D, 0, F[0], w, h, 0, F[1], F[2], data); t.size = `${kind}${w}x${h}`; }
    const q = smooth ? g.LINEAR : g.NEAREST;
    for (const [k, v] of [[g.TEXTURE_MIN_FILTER, q], [g.TEXTURE_MAG_FILTER, q], [g.TEXTURE_WRAP_S, g.CLAMP_TO_EDGE], [g.TEXTURE_WRAP_T, g.CLAMP_TO_EDGE]]) g.texParameteri(g.TEXTURE_2D, k, v);
  }
  next(n, ...a) { // a new picture that the old one fades into: move `fade[n]` from 0 to 1
    const g = this.g, now = this.tex[n], old = this.tex[n + "0"]; [now[1], old[1]] = [old[1], now[1]]; g.activeTexture(g.TEXTURE0 + old[0]); g.bindTexture(g.TEXTURE_2D, old[1]); this.put(n, ...a); this.fade[n] = 0;
  }
  world(made) {
    this.made = made; const {nx, ny, cell, elev, land, around, rivers, names, origin} = made;
    Object.assign(this, {nx, ny, cell, W: nx * cell, H: ny * cell, elev, land, around, origin, names: names || []});
    this.put("uElev", nx, ny, "f", elev); this.put("uLand", nx, ny, "r", land);
    if (around) { this.put("uCE", around.nx, around.ny, "f", around.elev); this.put("uCL", around.nx, around.ny, "r", around.land); }
    const s = []; for (let y = 1; y < ny - 1; y += 2) for (let x = 1; x < nx - 1; x += 2) { const i = y * nx + x; if (land[i] > 127) s.push(Math.hypot(elev[i + 1] - elev[i - 1], elev[i + nx] - elev[i - nx]) / 2 / cell); }
    s.sort((a, b) => a - b); this.ex = Math.max(1, Math.min(12, .32 / Math.max(.01, s[s.length * .9 | 0] || .1)));
    const ox = around ? around.x : 0, oy = around ? around.y : 0, bins = new Map(), long = new Map(), lines = [];
    for (const r of rivers || []) {
      const p = r.p; if (r.n) { const l = long.get(r.n), d = Math.hypot(p[0] - p[p.length - 2], p[1] - p[p.length - 1]); if (!l || d > l.d) long.set(r.n, {n: r.n, d, km: r.km, x: (p[0] + p[p.length - 2]) / 2 - ox, y: (p[1] + p[p.length - 1]) / 2 - oy, a: Math.atan2(p[p.length - 1] - p[1], p[p.length - 2] - p[0])}); }
      if (!r.w && r.km > 1000) continue; // a side channel of a great river, with no flow of its own
      const wide = r.w || 1.3 * Math.max(r.km, .5) ** .45, b = Math.round(Math.log2(Math.max(wide, .7)) * 3); let q = bins.get(b); if (!q) bins.set(b, q = new Path2D());
      const at = p.map((v, i) => v - (i % 2 ? oy : ox));
      for (const d of r.lake ? this.dry(at) : [at]) { lines.push({r, p: d}); q.moveTo(d[0], d[1]); for (let i = 2; i < d.length; i += 2) q.lineTo(d[i], d[i + 1]); }
    }
    this.rivers = [...bins].sort((a, b) => a[0] - b[0]).map(([b, path]) => ({w: 2 ** (b / 3), path}));
    this.links = lines.map(({r, p}) => { const X = p.filter((_, i) => !(i % 2)), Y = p.filter((_, i) => i % 2); return {r, p, a: Math.min(...X), b: Math.max(...X), c: Math.min(...Y), d: Math.max(...Y)}; });
    this.riverNames = [...long.values()].sort((a, b) => b.km - a.km);
    this.under = null; this.fit();
  }
  /** Whether the map shows water at a place: the same smooth shore that the shader draws. */
  wet(x, y) {
    const a = this.around, inn = x >= 0 && y >= 0 && x < this.W && y < this.H;
    if (!inn && !a) return true;
    const [T, nx, ny, u, v] = inn ? [this.land, this.nx, this.ny, x / this.cell, y / this.cell] : [a.land, a.nx, a.ny, (x + a.x) / 1000, (y + a.y) / 1000];
    const i = Math.floor(u - .5), j = Math.floor(v - .5), k = (t) => [(1 - t) ** 3, 3 * t ** 3 - 6 * t * t + 4, 3 * (1 - t) ** 3 - 6 * (1 - t) ** 2 + 4, t ** 3], X = k(u - .5 - i), Y = k(v - .5 - j), on = (q, n) => Math.max(0, Math.min(n - 1, q));
    let s = 0; for (let q = 0; q < 4; q++) for (let p = 0; p < 4; p++) s += X[p] * Y[q] * T[on(j + q - 1, ny) * nx + on(i + p - 1, nx)];
    return s / 36 < 127.5;
  }
  /** The parts of a line through a mapped lake that lie outside the lake as drawn, which may be smaller: the model has dammed lakes at their old size. Each runs on to the shore. */
  dry(p) {
    const out = []; let now = null, last = null;
    for (let i = 2; i < p.length; i += 2) {
      const a = p[i - 2], b = p[i - 1], u = p[i] - a, v = p[i + 1] - b, n = Math.max(1, Math.ceil(Math.hypot(u, v) / 25));
      for (let k = i > 2 ? 1 : 0; k <= n; k++) {
        const x = a + u * k / n, y = b + v * k / n;
        if (this.wet(x, y)) { if (now) { now.push(x, y); now = null; } } else { if (!now) out.push(now = last ? [...last] : []); now.push(x, y); }
        last = [x, y];
      }
    }
    return out.filter(d => d.length > 2);
  }
  size() { const r = Math.min(2, devicePixelRatio || 1), w = this.el.clientWidth, h = this.el.clientHeight; for (const c of [this.el, this.top]) if (c.width !== Math.round(w * r) || c.height !== Math.round(h * r)) { c.width = Math.round(w * r); c.height = Math.round(h * r); } return {r, w, h}; }
  fit() { const w = this.el.clientWidth, h = this.el.clientHeight; this.min = Math.min(w / this.W, h / this.H) * (this.around ? .62 : .5); this.cam = {x: this.W / 2, y: this.H / 2, s: Math.min(w / this.W, h / this.H) * .94}; this.draw(); }
  toMap(px, py) { const c = this.cam; return [c.x + (px - this.el.clientWidth / 2) / c.s, c.y + (py - this.el.clientHeight / 2) / c.s]; }
  toPx(x, y) { const c = this.cam; return [(x - c.x) * c.s + this.el.clientWidth / 2, (y - c.y) * c.s + this.el.clientHeight / 2]; }
  zoom(f, px, py) { const [x, y] = this.toMap(px, py), c = this.cam, s = Math.max(this.min, Math.min(3, c.s * f)); c.x = x - (px - this.el.clientWidth / 2) / s; c.y = y - (py - this.el.clientHeight / 2) / s; c.s = s; this.clamp(); this.draw(); }
  clamp() { const c = this.cam; c.x = Math.max(0, Math.min(this.W, c.x)); c.y = Math.max(0, Math.min(this.H, c.y)); }
  cellAt(px, py) { const [x, y] = this.toMap(px, py); return x < 0 || y < 0 || x >= this.W || y >= this.H ? null : {x: x / this.cell | 0, y: y / this.cell | 0, mx: x, my: y}; }
  riverAt(px, py) {
    const [x, y] = this.toMap(px, py), near = 5 / this.cam.s; let best = near, hit = null;
    for (const l of this.links || []) {
      const w = (l.r.w || 0) / 2, k = near + w; if (x < l.a - k || x > l.b + k || y < l.c - k || y > l.d + k) continue;
      for (let i = 2; i < l.p.length; i += 2) { const a = l.p[i - 2], b = l.p[i - 1], u = l.p[i] - a, v = l.p[i + 1] - b, t = Math.max(0, Math.min(1, ((x - a) * u + (y - b) * v) / (u * u + v * v || 1))), d = Math.hypot(x - a - t * u, y - b - t * v) - w; if (d < best) { best = d; hit = l.r; } }
    }
    return hit;
  }
  /** Give the graphics card its memory back at once; browsers allow few of these. */
  free() { this.nx = 0; this.g.getExtension("WEBGL_lose_context")?.loseContext(); }
  /** Draw as `lead` does: the same camera, fading and overlays, with a layer of its own. */
  follow(lead) { this.lead = lead; lead.twin = this; this.keep(); }
  leave() { if (this.lead) this.lead.twin = null; this.lead = null; }
  keep() { const l = this.lead; if (l) Object.assign(this, {cam: l.cam, fade: l.fade, show: l.show, moving: l.moving, fell: l.fell, crown: l.crown, marks: l.marks}); }
  draw() { if (this.twin) this.twin.draw(); if (!this.due) { this.due = true; requestAnimationFrame(() => { this.due = false; this.now(); }); } }
  // Style 4 is the closed canopy, and little trees once a metre fills a pixel of the page.
  get style() { return this.crown !== 4 ? this.crown : this.cam.s >= 1 ? 2 : 3; }

  now() {
    if (!this.nx) return;
    this.keep();
    const {r, w, h} = this.size(), g = this.g, u = this.u, c = this.cam;
    g.viewport(0, 0, this.el.width, this.el.height);
    g.uniform2f(u("uC"), c.x, c.y); g.uniform2f(u("uRes"), this.el.width, this.el.height); g.uniform2f(u("uSize"), this.W, this.H); g.uniform1f(u("uS"), c.s * r); g.uniform1f(u("uCell"), this.cell);
    g.uniform1f(u("uFc"), this.fade.uCover); g.uniform1f(u("uFell"), this.fell); g.uniform1f(u("uFt"), this.fade.uTree); g.uniform1f(u("uEx"), this.ex); g.uniform1f(u("uRelief"), this.show.relief ? 1 : 0); g.uniform1i(u("uMode"), this.mode); g.uniform1i(u("uSmooth"), this.show.cells ? 0 : 1); g.uniform1i(u("uCrown"), this.style); g.uniform1i(u("uHas"), this.around ? 1 : 0);
    g.uniform2f(u("uCtx"), this.around ? this.around.x : 0, this.around ? this.around.y : 0);
    const st = [5, 10, 25, 50, 100, 250].find(v => v * this.ex * c.s > 1.3 * Math.sqrt(this.ex)) || 250; this.step = st; g.uniform1f(u("uStep"), this.show.contours ? st : 0);
    g.drawArrays(g.TRIANGLES, 0, 3);
    const [l, t] = this.toPx(0, 0), S = [this.W * c.s, this.H * c.s];
    this.still(r, w, h, l, t, S);
    const x = this.x; x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, this.top.width, this.top.height); x.lineJoin = x.lineCap = "round";
    x.drawImage(this.under.rivers, 0, 0);
    if (this.show.rivers && this.moving) { // the water runs while time does
      this.onLand(x, r, w, h); x.strokeStyle = "#e9f6fb90"; x.lineCap = "butt"; x.setLineDash([7 / c.s, 26 / c.s]); x.lineDashOffset = -performance.now() / 40 % 33 / c.s;
      for (const b of this.rivers) if (b.w > 6 && b.w > this.least) { x.lineWidth = Math.max(1 / c.s, b.w * .3); x.stroke(b.path); }
      x.setLineDash([]); x.lineCap = "round"; x.setTransform(1, 0, 0, 1, 0, 0);
    }
    x.drawImage(this.under.names, 0, 0);
    x.setTransform(r, 0, 0, r, 0, 0); this.marks(x);
  }
  onLand(x, r, w, h) { const c = this.cam, k = r * c.s; x.setTransform(k, 0, 0, k, (w / 2 - c.x * c.s) * r, (h / 2 - c.y * c.s) * r); }
  /** Rivers, frame, grid ticks and names, kept as two pictures until the camera, the panels or a switch moves. */
  still(r, w, h, l, t, S) {
    const c = this.cam, at = this.el.getBoundingClientRect(), box = panels().map(q => [q.x - at.x, q.y - at.y, q.width, q.height]), key = [r, w, h, c.x, c.y, c.s, this.show.rivers, this.show.names, box].join();
    if (this.under?.key === key) return;
    const page = k => { const e = this.under?.[k] || document.createElement("canvas"); e.width = this.top.width; e.height = this.top.height; return e; };
    this.under = {key, rivers: page("rivers"), names: page("names")};
    let x = this.under.rivers.getContext("2d"); x.lineJoin = x.lineCap = "round";
    if (this.show.rivers) {
      this.onLand(x, r, w, h); const least = this.least = 1.3 * (.35 / c.s / 25) ** .45, z = Math.min(1.6, .75 + c.s * 6);
      for (const b of this.rivers) { if (b.w < least) continue; x.lineWidth = Math.max(Math.min(7, .45 + .34 * b.w ** .8) * z / c.s, b.w); x.strokeStyle = b.w < 3 ? "#3f82a8b0" : b.w > 60 ? "#6ea1ba" : "#33789f"; x.stroke(b.path); }
    }
    x = this.under.names.getContext("2d"); x.lineJoin = x.lineCap = "round"; x.setTransform(r, 0, 0, r, 0, 0);
    x.strokeStyle = "#f7f6f0"; x.lineWidth = 4; x.strokeRect(l, t, ...S); x.strokeStyle = "#1c2733"; x.lineWidth = 1.25; x.strokeRect(l, t, ...S);
    this.ticks(x, l, t, S); if (this.show.names) this.labels(x, w, h, box);
  }
  ticks(x, l, t, S) {
    if (!this.origin) return; const c = this.cam, d = [1, 2, 5, 10].find(k => k * 1000 * c.s > 54) || 10; x.font = "500 10px 'Avenir Next Condensed',sans-serif"; x.fillStyle = "#1c2733"; x.lineWidth = 1; x.beginPath();
    const [E0, N0] = this.origin, lab = v => String(Math.round(v / 1000) % 100).padStart(2, "0"); x.textAlign = "center";
    for (let e = Math.ceil(E0 / 1000 / d) * d * 1000; e <= E0 + this.W; e += d * 1000) { const q = l + (e - E0) * c.s; x.moveTo(q, t); x.lineTo(q, t - 5); x.moveTo(q, t + S[1]); x.lineTo(q, t + S[1] + 5); x.fillText(lab(e), q, t - 8); x.fillText(lab(e), q, t + S[1] + 15); }
    x.textAlign = "right"; for (let n = Math.floor(N0 / 1000 / d) * d * 1000; n >= N0 - this.H; n -= d * 1000) { const q = t + (N0 - n) * c.s; x.moveTo(l, q); x.lineTo(l - 5, q); x.moveTo(l + S[0], q); x.lineTo(l + S[0] + 5, q); x.fillText(lab(n), l - 8, q + 3.5); x.textAlign = "left"; x.fillText(lab(n), l + S[0] + 8, q + 3.5); x.textAlign = "right"; }
    x.stroke(); x.textAlign = "left";
  }
  labels(x, w, h, box) {
    const c = this.cam, ox = this.around ? this.around.x : 0, oy = this.around ? this.around.y : 0;
    const free = (a, b, W, H) => { if (a < 4 || b < 4 || a + W > w - 4 || b + H > h - 4) return false; for (const q of box) if (a < q[0] + q[2] && q[0] < a + W && b < q[1] + q[3] && q[1] < b + H) return false; box.push([a, b, W, H]); return true; };
    const F = {town: "600 12px 'Gill Sans','Gill Sans MT',sans-serif", hill: "11.5px 'Gill Sans','Gill Sans MT',sans-serif", water: "italic 13.5px Baskerville,'Hoefler Text',Georgia,serif", wood: "italic 11.5px Baskerville,Georgia,serif"}, C = {town: "#1c2733", hill: "#5a3b22", water: "#1f5f86", wood: "#2f5a33"};
    x.lineWidth = 3; x.strokeStyle = "#f7f6f0d0"; let left = 60; const least = c.s > .12 ? 1 : c.s > .045 ? 2 : 3;
    for (const n of this.names) {
      if (left <= 0) break; if (n.r < least || (n.k === "water" && n.s * c.s < 34) || (n.k === "wood" && n.s * c.s < 60)) continue;
      const [a, b] = this.toPx(n.x - ox, n.y - oy); if (a < 0 || b < 0 || a > w || b > h) continue;
      x.font = n.k === "town" && n.r > 3 ? "600 14px 'Gill Sans','Gill Sans MT',sans-serif" : F[n.k]; const m = x.measureText(n.n).width, hill = n.k === "hill"; x.fillStyle = C[n.k];
      const q = hill ? a + 7 : a - m / 2; if (!free(q - 8, b - 12, m + 16, 22)) continue; left--;
      if (hill) { x.beginPath(); x.moveTo(a, b - 4); x.lineTo(a + 4, b + 3); x.lineTo(a - 4, b + 3); x.closePath(); x.stroke(); x.fill(); }
      x.strokeText(n.n, q, b + 4); x.fillText(n.n, q, b + 4);
    }
    if (!this.show.rivers) return; x.font = F.water; x.fillStyle = C.water; let k = 26;
    for (const v of this.riverNames) {
      if (k <= 0) break; const [a, b] = this.toPx(v.x, v.y), m = x.measureText(v.n).width; if (v.km < 1.2 / c.s / 25 || a < 0 || b < 0 || a > w || b > h || !free(a - m / 2 - 6, b - m * .3 - 8, m + 12, m * .6 + 16)) continue; k--;
      let q = v.a; if (q > Math.PI / 2) q -= Math.PI; if (q < -Math.PI / 2) q += Math.PI; x.save(); x.translate(a, b); x.rotate(q); x.strokeText(v.n, -m / 2, -6); x.fillText(v.n, -m / 2, -6); x.restore();
    }
  }
}
