// Builds the furniture of the office without a browser, so its light can be computed.
import { register } from 'node:module';

const three = new URL('../web/vendor/three.module.min.js', import.meta.url).href;
register(`data:text/javascript,${encodeURIComponent(`export const resolve = (name, context, next) => (name === 'three' ? { url: ${JSON.stringify(three)}, shortCircuit: true } : next(name, context));`)}`);

/** A canvas that only remembers its main color. */
function createElement() {
  const canvas = { width: 0, height: 0 }, context = {
    canvas,
    fillRect(x, y, w, h) { if (!canvas.color && w >= canvas.width && h >= canvas.height) canvas.color = this.fillStyle; },
    createImageData: (w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }),
    measureText: () => ({ width: 10 }),
  };
  const nothing = () => new Proxy({}, { get: () => () => {} });
  canvas.getContext = () => new Proxy(context, { get: (own, key) => own[key] ?? nothing });
  return canvas;
}
globalThis.document = { createElement };
globalThis.self = globalThis;

/** The office with everything that stands still, but nobody in it. */
export async function office() {
  const T = await import('three'), { golden } = await import('../web/golden.js'), { buildOffice } = await import('../web/kit.js');
  const kit = buildOffice({ ...golden, person: () => ({ mesh: null }) }, null, new T.Scene());
  return { T, kit, still: kit.root.children.filter((mesh) => mesh.geometry?.attributes.spot) };
}
