// Reads a file from office/bake: a short description, then long lists of numbers.

/** Returns { head, take }. take(Type, count, width) gives the next list. */
export async function unpack(url) {
  const { body } = await fetch(url);
  const data = await new Response(body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  const length = new DataView(data).getUint32(0, true), head = JSON.parse(new TextDecoder().decode(new Uint8Array(data, 4, length)));
  let at = Math.ceil((4 + length) / 4) * 4;
  const take = (Type, count, width) => {
    const list = new Type(data, at, count);
    at += list.byteLength;
    // Numbers are stored as the difference from the one before.
    for (let i = width; i < count; i++) list[i] += list[i - width];
    return list;
  };
  return { head, take };
}
