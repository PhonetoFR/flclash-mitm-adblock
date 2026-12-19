// Offline tests of the actual bundled FlClash script. No accounts or network.
const fs = require('node:fs');
const zlib = require('node:zlib');
const file = `${__dirname}/../modules/FlClash-Bili-VideoAds.stoverride`;
const source = fs.readFileSync(file, 'utf8').replace(/\r\n/g, '\n');
const [config, block] = source.split('    payload: |\n');
if (!block || config.includes('url:') || !config.includes('max-size: 1048576')) {
  throw Error('expected a size-limited, inline script');
}
// Remove the YAML indentation and keep the single trailing newline of `|`.
const script = block.replace(/^ {6}/gm, '').trimEnd() + '\n';
const invoke = new Function('$response', '$utils', '$done', script);
const pattern = new RegExp(config.match(/match: '([^']+)'/)[1]);
const endpoint = '/bilibili.app.viewunite.v1.View/AIRelateAsync';
for (const host of ['grpc.biliapi.net', 'app.bilibili.com:443']) {
  const url = `https://${host}${endpoint}`;
  if (!pattern.test(url) || pattern.test(`${url}Other`) ||
      pattern.test(url.replace('AIRelateAsync', 'View')) ||
      pattern.test(url.replace(host, `other.${host}`))) throw Error('URL scope');
}

function frame(payload, gzip = false) {
  const bytes = gzip ? zlib.gzipSync(payload) : payload;
  const header = Buffer.alloc(5);
  header[0] = Number(gzip);
  header.writeUInt32BE(bytes.length, 1);
  return Buffer.concat([header, bytes]);
}

let count = 0;
function check(name, body, expected) {
  const original = Buffer.from(body);
  const results = [];
  invoke({body}, {ungzip: bytes => zlib.gunzipSync(bytes, {maxOutputLength: 1048576})},
    result => results.push(result.body));
  if (results.length !== 1 || !body.equals(original) ||
      (expected ? !expected.equals(results[0]) : results[0] !== undefined)) {
    throw Error(name);
  }
  count++;
}

const ad = Buffer.from([10, 3, 65, 68, 83]);
const rec = Buffer.from([18, 3, 82, 69, 67]);
const extra = Buffer.from([24, ...Array(9).fill(255), 1, 33, 0, 1, 2, 3, 4, 5, 6, 7, 45, 8, 9, 10, 11]);
const join = (...parts) => Buffer.concat(parts);
const large = join(Buffer.from([18, 128, 128, 8]), Buffer.alloc(131072, 1));
const banner = join(Buffer.from([10, 128, 96]), Buffer.alloc(12288, 1));
check('remove cm', frame(join(ad, rec, extra)), frame(join(rec, extra)));
check('compressed large response', frame(join(banner, large, extra), true), frame(join(large, extra)));
check('nonzero byte offset', join(ad, frame(join(ad, rec))).subarray(ad.length), frame(rec));
check('out-of-order fields', frame(join(extra, ad, rec)), frame(join(extra, rec)));
check('unknown fields', frame(join(extra, rec, ad)), frame(join(extra, rec)));
check('no cm', frame(rec, true));
check('no module', frame(ad));
check('empty module', frame(join(ad, Buffer.from([18, 0]))));
check('duplicate cm', frame(join(ad, ad, rec)));
check('empty frame', frame(Buffer.alloc(0)));
check('truncated header', Buffer.alloc(4));
check('multiple frames', join(frame(ad), frame(rec)));
check('invalid flag', join(Buffer.from([2]), frame(join(ad, rec)).subarray(1)));
check('unknown compression', join(Buffer.from([1]), frame(join(ad, rec)).subarray(1)));
check('invalid gzip', Buffer.from([1, 0, 0, 0, 3, 31, 139, 1]));
check('decompressed frame over 1 MiB', frame(join(ad, Buffer.from([18, 243, 255, 63]), Buffer.alloc(1048563)), true));
check('invalid length', frame(join(ad, rec, Buffer.from([26, 99, 1]))));
check('invalid tag', frame(join(ad, rec, Buffer.from([0]))));
check('unsupported wire type', frame(join(ad, rec, Buffer.from([27]))));
check('truncated fixed64', frame(join(ad, rec, Buffer.from([25, 1]))));
check('unterminated varint', frame(join(ad, rec, Buffer.from([24, 255]))));
check('uint64 overflow', frame(join(ad, rec, Buffer.from([24, ...Array(9).fill(255), 2]))));
check('uint32 overflow', frame(join(ad, rec, Buffer.from([255, 255, 255, 255, 31]))));
console.log(`URL scope and ${count} gRPC/Protobuf cases passed`);

// Local install for versions that only look for a file when previewing scripts.
if (process.argv[2] === '--export-local') {
  const local = config.replace('脚本随模块内置。', '脚本为本地附件 Bili-Video.js。')
    + '    path: Bili-Video.js\n';
  fs.writeFileSync('Bili-Video.js', script, {flag: 'wx'});
  fs.writeFileSync('Bili-Video-local.stoverride', local, {flag: 'wx'});
}
