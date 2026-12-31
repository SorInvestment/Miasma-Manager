// Screen effects: floor reflections, contact shading, glow, and film color.
import * as T from 'three';
import { V } from './kit.js';

const QV = 'varying vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);}';
const COMMON = `varying vec2 vUv;uniform vec2 res;uniform float time;
float hash(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}
vec3 toS(vec3 c){c=max(c,0.);return mix(c*12.92,1.055*pow(c,vec3(1./2.4))-.055,step(.0031308,c));}
vec3 aces(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
`;
const pass = (f, u = {}) =>
  new T.ShaderMaterial({
    vertexShader: QV,
    fragmentShader: COMMON + f,
    uniforms: {
      res: { value: new T.Vector2() },
      time: { value: 0 },
      ...Object.fromEntries(Object.entries(u).map(([a, b]) => [a, { value: b }])),
    },
    depthTest: false,
    depthWrite: false,
  });
const SH = {
  ao: pass(
    `uniform sampler2D tD;uniform mat4 P,PI;uniform float rad;
// Read the exact middle of a depth pixel. On the border between two, rounding draws stripes on the floor.
vec3 vp(vec2 u){vec2 s=vec2(textureSize(tD,0));u=(floor(u*s)+.5)/s;vec4 c=PI*vec4(vec3(u,texture2D(tD,u).x)*2.-1.,1.);return c.xyz/c.w;}
void main(){float d=texture2D(tD,vUv).x;if(d>.99999){gl_FragColor=vec4(1.);return;}
vec3 p=vp(vUv);vec3 n=normalize(cross(dFdx(p),dFdy(p)));float a=fract(52.9829*fract(dot(gl_FragCoord.xy,vec2(.06711,.00584))))*6.283,o=0.;
vec2 sc=vec2(P[0][0],P[1][1])*.5*rad/-p.z;
for(int i=0;i<16;i++){float f=float(i);float r=(f+.6)/16.;vec2 k=vec2(cos(a+f*2.4),sin(a+f*2.4))*r*sc;vec3 v=vp(vUv+k)-p;float l=dot(v,v);o+=max(0.,dot(v,n)-.012-.0015*-p.z*.3)/(l+.02*rad)*smoothstep(rad*rad*2.,0.,l);}
gl_FragColor=vec4(vec3(clamp(1.-o*rad*.16,0.,1.)),1.);}`,
    { tD: null, P: new T.Matrix4(), PI: new T.Matrix4(), rad: 0.7 },
  ),
  bright: pass(
    `uniform sampler2D tA;uniform float th;void main(){vec3 c=vec3(0.);vec2 e=1.5/res;for(int i=-1;i<2;i++)for(int j=-1;j<2;j++)c+=min(texture2D(tA,vUv+vec2(i,j)*e).rgb,vec3(6.));c/=9.;float l=max(c.r,max(c.g,c.b));gl_FragColor=vec4(c*smoothstep(th,th+.7,l),1.);}`,
    { tA: null, th: 1 },
  ),
  blur: pass(
    `uniform sampler2D tA;uniform vec2 dir;void main(){vec3 c=vec3(0.);float w=0.;for(int i=-7;i<8;i++){float k=exp(-float(i*i)/22.);c+=texture2D(tA,vUv+dir*float(i)/res).rgb*k;w+=k;}gl_FragColor=vec4(c/w,1.);}`,
    { tA: null, dir: new T.Vector2() },
  ),
  film: pass(
    `uniform sampler2D tA,tO,tB,tB2;uniform vec2 ores;uniform float aoK,bloom,expo,sat,vig;uniform vec3 lift,gain;
void main(){vec3 c=texture2D(tA,vUv).rgb;float o=1.;if(aoK>0.){o=0.;for(int i=0;i<4;i++)for(int j=0;j<4;j++)o+=texture2D(tO,vUv+(vec2(i,j)-1.5)/ores).r;o=mix(1.,o/16.,aoK);}
c*=mix(vec3(o),vec3(1.),.12);c+=(texture2D(tB,vUv).rgb+texture2D(tB2,vUv).rgb*1.3)*bloom;c=aces(c*expo*gain+lift);
float l=dot(c,vec3(.2126,.7152,.0722));c=mix(vec3(l),c,sat);vec2 q=vUv-.5;c*=1.-dot(q,q)*vig;c=toS(c)+(hash(vUv+fract(time))-.5)*.018;gl_FragColor=vec4(c,1.);}`,
    {
      tA: null,
      tO: null,
      tB: null,
      tB2: null,
      ores: new T.Vector2(),
      aoK: 1,
      bloom: 0.3,
      expo: 1,
      sat: 1,
      vig: 0.5,
      lift: new T.Vector3(),
      gain: new T.Vector3(1, 1, 1),
    },
  ),
};

export class Post {
  constructor(r) {
    this.r = r;
    this.cam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    this.q = new T.Mesh(new T.PlaneGeometry(2, 2), SH.film);
    this.q.frustumCulled = false;
    this.s = new T.Scene();
    this.s.add(this.q);
    this.t = {};
  }
  rt(name, w, h, o = {}) {
    w = Math.max(1, Math.round(w));
    h = Math.max(1, Math.round(h));
    let t = this.t[name];
    if (t && t.width === w && t.height === h && t.samples === (o.aa || 0)) return t;
    if (t) {
      if (t.depthTexture) t.depthTexture.dispose();
      t.dispose();
    }
    t = new T.WebGLRenderTarget(w, h, {
      type: T.HalfFloatType,
      samples: o.aa || 0,
      depthBuffer: !!o.depth,
      minFilter: o.near ? T.NearestFilter : T.LinearFilter,
      magFilter: o.near ? T.NearestFilter : T.LinearFilter,
    });
    if (o.depthTex) {
      t.depthTexture = new T.DepthTexture(w, h, T.UnsignedIntType);
    }
    return (this.t[name] = t);
  }
  run(m, target, u) {
    for (const a in u) {
      const v = m.uniforms[a];
      v.value = u[a];
    }
    const size = target || this.size;
    m.uniforms.res.value.set(size.width, size.height);
    m.uniforms.time.value = this.time || 0;
    this.q.material = m;
    this.r.setRenderTarget(target);
    this.r.render(this.s, this.cam);
  }
  scene(sc, cam, t) {
    this.r.setRenderTarget(t);
    this.r.clear();
    this.r.render(sc, cam);
  }
  bloom(src, th, W, H) {
    const a = this.rt('b1', W / 3, H / 3),
      b = this.rt('b1x', W / 3, H / 3),
      c = this.rt('b2', W / 10, H / 10),
      d = this.rt('b2x', W / 10, H / 10);
    this.run(SH.bright, a, { tA: src.texture, th });
    this.run(SH.blur, b, { tA: a.texture, dir: new T.Vector2(1, 0) });
    this.run(SH.blur, a, { tA: b.texture, dir: new T.Vector2(0, 1) });
    this.run(SH.blur, d, { tA: a.texture, dir: new T.Vector2(1.3, 0) });
    this.run(SH.blur, c, { tA: d.texture, dir: new T.Vector2(0, 1.3) });
    return [a, c];
  }
  ao(src, cam, W, H, rad) {
    const o = this.rt('ao', W / 2, H / 2);
    this.run(SH.ao, o, { tD: src.depthTexture, P: cam.projectionMatrix, PI: cam.projectionMatrixInverse, rad });
    return o;
  }
}

/** Draw one frame. The light version skips the reflections and contact shading. */
export function film({ post, scene, cam, kit, W, H, light }, o) {
  const main = post.rt('main', W, H, { aa: light ? 2 : 4, depth: true, depthTex: true }),
    mirror = kit.reflect;
  if (light) mirror.tR.value = mirror.tB.value = null;
  else {
    const R = post.rt('refl', W / 2, H / 2, { depth: true }),
      X = post.rt('reflx', W / 4, H / 4),
      Y = post.rt('refly', W / 4, H / 4),
      shadows = post.r.shadowMap,
      due = shadows.needsUpdate;
    // Draw the room upside down to get the reflection. Shadows must wait for the real pass.
    shadows.needsUpdate = false;
    kit.norefl.forEach((m) => (m.visible = false));
    kit.root.scale.y = -1;
    post.scene(scene, cam, R);
    kit.root.scale.y = 1;
    kit.norefl.forEach((m) => (m.visible = true));
    shadows.needsUpdate = due;
    post.run(SH.blur, X, { tA: R.texture, dir: new T.Vector2(mirror.blur * 0.45, 0) });
    post.run(SH.blur, Y, { tA: X.texture, dir: new T.Vector2(0, mirror.blur) });
    mirror.tR.value = R.texture;
    mirror.tB.value = Y.texture;
    mirror.uRes.value.set(W, H);
  }
  post.scene(scene, cam, main);
  const ao = light ? null : post.ao(main, cam, W, H, o.rad),
    [b1, b2] = post.bloom(main, o.th, W, H);
  post.run(SH.film, null, {
    tA: main.texture,
    tO: ao && ao.texture,
    tB: b1.texture,
    tB2: b2.texture,
    ores: ao ? new T.Vector2(ao.width, ao.height) : new T.Vector2(1, 1),
    aoK: ao ? o.ao : 0,
    bloom: o.bloom,
    expo: o.expo,
    sat: o.sat,
    vig: o.vig,
    lift: V(...o.lift),
    gain: V(...o.gain),
  });
}
