// Finds what a ray hits among many triangles. All arrays are shared, so every worker can use the same ones.

const shared = (Type, length) => new Type(new SharedArrayBuffer(length * Type.BYTES_PER_ELEMENT));

/** Sort the triangles into a tree of boxes. points: x, y, z of each point. index: three points per triangle. */
export function buildTree(points, index) {
  const count = index.length / 3, order = new Uint32Array(count).map((_, i) => i);
  const lo = new Float32Array(count * 3), hi = new Float32Array(count * 3), mid = new Float32Array(count * 3);
  for (let i = 0; i < count; i++) for (let axis = 0; axis < 3; axis++) {
    const a = points[index[i * 3] * 3 + axis], b = points[index[i * 3 + 1] * 3 + axis], c = points[index[i * 3 + 2] * 3 + axis];
    lo[i * 3 + axis] = Math.min(a, b, c);
    hi[i * 3 + axis] = Math.max(a, b, c);
    mid[i * 3 + axis] = (lo[i * 3 + axis] + hi[i * 3 + axis]) / 2;
  }
  // Each box: low corner, first child or triangle, high corner, number of triangles (0 for a box of boxes).
  const boxes = shared(Float32Array, count * 16 + 8), links = new Int32Array(boxes.buffer);
  const BINS = 12, binCount = new Int32Array(BINS), binBox = new Float64Array(BINS * 6);
  const area = (b, o) => { const x = b[o + 3] - b[o], y = b[o + 4] - b[o + 1], z = b[o + 5] - b[o + 2]; return x < 0 ? 0 : x * y + y * z + z * x; };
  const grow = (b, o, i) => { for (let a = 0; a < 3; a++) { b[o + a] = Math.min(b[o + a], lo[i * 3 + a]); b[o + 3 + a] = Math.max(b[o + 3 + a], hi[i * 3 + a]); } };
  const join = (b, o, c, p) => { for (let a = 0; a < 3; a++) { b[o + a] = Math.min(b[o + a], c[p + a]); b[o + 3 + a] = Math.max(b[o + 3 + a], c[p + 3 + a]); } };
  const empty = (b, o) => { b.fill(Infinity, o, o + 3); b.fill(-Infinity, o + 3, o + 6); };
  let used = 1;
  const work = [[0, 0, count]], box = new Float64Array(6), left = new Float64Array(6), right = new Float64Array(6), rightArea = new Float64Array(BINS), rightCount = new Int32Array(BINS);
  while (work.length) {
    const [node, from, to] = work.pop(), n = to - from, at = node * 8;
    empty(box, 0);
    const cl = [Infinity, Infinity, Infinity], ch = [-Infinity, -Infinity, -Infinity];
    for (let k = from; k < to; k++) {
      const i = order[k];
      grow(box, 0, i);
      for (let a = 0; a < 3; a++) { cl[a] = Math.min(cl[a], mid[i * 3 + a]); ch[a] = Math.max(ch[a], mid[i * 3 + a]); }
    }
    for (let a = 0; a < 3; a++) { boxes[at + a] = box[a]; boxes[at + 4 + a] = box[a + 3]; }
    let best = area(box, 0) * n, bestAxis = -1, bestBin = 0;
    if (n > 3) for (let axis = 0; axis < 3; axis++) {
      const width = ch[axis] - cl[axis];
      if (width < 1e-7) continue;
      binCount.fill(0);
      for (let b = 0; b < BINS; b++) empty(binBox, b * 6);
      for (let k = from; k < to; k++) {
        const i = order[k], b = Math.min(BINS - 1, Math.floor(((mid[i * 3 + axis] - cl[axis]) / width) * BINS));
        binCount[b]++;
        grow(binBox, b * 6, i);
      }
      empty(right, 0);
      for (let b = BINS - 1, sum = 0; b > 0; b--) { join(right, 0, binBox, b * 6); sum += binCount[b]; rightArea[b] = area(right, 0); rightCount[b] = sum; }
      empty(left, 0);
      for (let b = 1, sum = 0; b < BINS; b++) {
        join(left, 0, binBox, (b - 1) * 6);
        sum += binCount[b - 1];
        const cost = area(left, 0) * sum + rightArea[b] * rightCount[b] + area(box, 0) * 0.7;
        if (sum && rightCount[b] && cost < best) [best, bestAxis, bestBin] = [cost, axis, b];
      }
    }
    if (bestAxis < 0) {
      if (n > 12) [bestAxis, bestBin] = [-2, 0];
      else { links[at + 3] = from; links[at + 7] = n; continue; }
    }
    let split = from;
    if (bestAxis === -2) split = (from + to) >> 1;
    else {
      const width = ch[bestAxis] - cl[bestAxis];
      for (let k = from; k < to; k++) {
        const i = order[k];
        if (Math.min(BINS - 1, Math.floor(((mid[i * 3 + bestAxis] - cl[bestAxis]) / width) * BINS)) < bestBin) { order[k] = order[split]; order[split++] = i; }
      }
    }
    links[at + 3] = used;
    links[at + 7] = 0;
    work.push([used, from, split], [used + 1, split, to]);
    used += 2;
  }
  const corners = shared(Float32Array, count * 9), names = shared(Uint32Array, count);
  for (let k = 0; k < count; k++) {
    const i = order[k], a = index[i * 3] * 3, b = index[i * 3 + 1] * 3, c = index[i * 3 + 2] * 3;
    names[k] = i;
    for (let axis = 0; axis < 3; axis++) {
      corners[k * 9 + axis] = points[a + axis];
      corners[k * 9 + 3 + axis] = points[b + axis] - points[a + axis];
      corners[k * 9 + 6 + axis] = points[c + axis] - points[a + axis];
    }
  }
  return { boxes: boxes.buffer, corners: corners.buffer, names: names.buffer };
}

/** hit: { t, triangle, u, v } of the nearest thing a ray meets. */
export function tracer(tree) {
  const boxes = new Float32Array(tree.boxes), links = new Int32Array(tree.boxes), corners = new Float32Array(tree.corners), names = new Uint32Array(tree.names);
  const stack = new Int32Array(128), nears = new Float64Array(128), hit = { t: 0, triangle: -1, u: 0, v: 0 };
  /** Returns true when something is closer than far. With any, it stops at the first thing it finds. */
  function trace(ox, oy, oz, dx, dy, dz, far, any = false) {
    const ix = 1 / (dx || 1e-12), iy = 1 / (dy || 1e-12), iz = 1 / (dz || 1e-12);
    // The side of each box that the ray reaches first
    const x0 = ix < 0 ? 4 : 0, y0 = iy < 0 ? 5 : 1, z0 = iz < 0 ? 6 : 2, x1 = 4 - x0, y1 = 6 - y0, z1 = 8 - z0;
    let top = 0, node = 0, best = far, found = -1, bu = 0, bv = 0;
    for (;;) {
      const at = node * 8, n = links[at + 7], first = links[at + 3];
      if (n) {
        for (let c = first * 9, end = c + n * 9; c < end; c += 9) {
          const e1x = corners[c + 3], e1y = corners[c + 4], e1z = corners[c + 5], e2x = corners[c + 6], e2y = corners[c + 7], e2z = corners[c + 8];
          const px = dy * e2z - dz * e2y, py = dz * e2x - dx * e2z, pz = dx * e2y - dy * e2x, det = e1x * px + e1y * py + e1z * pz;
          if (det > -1e-14 && det < 1e-14) continue;
          const inv = 1 / det, tx = ox - corners[c], ty = oy - corners[c + 1], tz = oz - corners[c + 2], u = (tx * px + ty * py + tz * pz) * inv;
          if (u < 0 || u > 1) continue;
          const qx = ty * e1z - tz * e1y, qy = tz * e1x - tx * e1z, qz = tx * e1y - ty * e1x, v = (dx * qx + dy * qy + dz * qz) * inv;
          if (v < 0 || u + v > 1) continue;
          const t = (e2x * qx + e2y * qy + e2z * qz) * inv;
          if (t <= 1e-5 || t >= best) continue;
          if (any) return true;
          best = t;
          found = c / 9;
          bu = u;
          bv = v;
        }
      } else {
        const a = first * 8, b = a + 8;
        let near = (boxes[a + x0] - ox) * ix, end = (boxes[a + x1] - ox) * ix, t = (boxes[a + y0] - oy) * iy;
        if (t > near) near = t;
        t = (boxes[a + y1] - oy) * iy;
        if (t < end) end = t;
        t = (boxes[a + z0] - oz) * iz;
        if (t > near) near = t;
        t = (boxes[a + z1] - oz) * iz;
        if (t < end) end = t;
        const hitA = end >= near && end >= 0 && near < best, nearA = near;
        near = (boxes[b + x0] - ox) * ix;
        end = (boxes[b + x1] - ox) * ix;
        t = (boxes[b + y0] - oy) * iy;
        if (t > near) near = t;
        t = (boxes[b + y1] - oy) * iy;
        if (t < end) end = t;
        t = (boxes[b + z0] - oz) * iz;
        if (t > near) near = t;
        t = (boxes[b + z1] - oz) * iz;
        if (t < end) end = t;
        const hitB = end >= near && end >= 0 && near < best;
        if (hitA && hitB) {
          const swap = near < nearA;
          stack[top] = swap ? first : first + 1;
          nears[top++] = swap ? nearA : near;
          node = swap ? first + 1 : first;
          continue;
        }
        if (hitA || hitB) {
          node = hitA ? first : first + 1;
          continue;
        }
      }
      do {
        if (!top) {
          if (found < 0) return false;
          hit.t = best;
          hit.triangle = names[found];
          hit.u = bu;
          hit.v = bv;
          return true;
        }
        node = stack[--top];
      } while (nears[top] >= best);
    }
  }
  return { trace, hit };
}
