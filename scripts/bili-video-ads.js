// AIRelateAsyncReply: 1 = cm, 2 = module。其余字段逐字节保留。
function withoutAd(frame) {
  if (!(frame instanceof Uint8Array) || frame.length < 5 || frame[0] > 1) return;
  const head = new DataView(frame.buffer, frame.byteOffset, frame.byteLength);
  if (head.getUint32(1) !== frame.length - 5) return;
  // 不改服务器压缩协商，只解压这一个 gRPC 消息。输出帧的压缩位为 0。
  let data = frame.subarray(5);
  if (frame[0] === 1) {
    if (data[0] !== 31 || data[1] !== 139) return;
    data = $utils.ungzip(data);
    if (!data || data.length > 1048571) return;
  }
  let pos = 0;
  function readUint32() {
    let value = 0;
    for (let shift = 0; shift <= 28 && pos < data.length; shift += 7) {
      const byte = data[pos++];
      if (shift === 28 && byte > 15) break;
      value += (byte & 127) * (2 ** shift);
      if (byte < 128) return value;
    }
    throw new Error("invalid uint32");
  }
  let adStart, adEnd;
  let hasRecommendations = false;
  while (pos < data.length) {
    const start = pos;
    const key = readUint32();
    const field = key >>> 3;
    if (!field) return;
    switch (key & 7) {
      case 0: {
        // A scalar may be a 64-bit varint. Skip it without converting to Number.
        let count = 0;
        let byte;
        do {
          if (pos === data.length || ++count > 10) return;
          byte = data[pos++];
          if (count === 10 && byte > 1) return;
        } while (byte >= 128);
        break;
      }
      case 1: pos += 8; break;
      case 5: pos += 4; break;
      case 2: {
        const length = readUint32();
        pos += length;
        if (field === 1) {
          if (adStart !== undefined) return;
          adStart = start;
          adEnd = pos;
        }
        if (field === 2 && length > 0) hasRecommendations = true;
        break;
      }
      default: return;
    }
    if (pos > data.length) return;
  }
  if (!hasRecommendations || adStart === undefined) return;
  const result = new Uint8Array(5 + data.length - (adEnd - adStart));
  result.set(data.subarray(0, adStart), 5);
  result.set(data.subarray(adEnd), 5 + adStart);
  new DataView(result.buffer).setUint32(1, result.length - 5);
  return result;
}
let filtered;
try {
  filtered = withoutAd($response.body);
} catch (_) {
  // Malformed or unfamiliar messages pass through unchanged.
}
$done(filtered ? {body: filtered} : {});
