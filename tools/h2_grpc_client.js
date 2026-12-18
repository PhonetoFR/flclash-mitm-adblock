// 通过 HTTP 代理 CONNECT + TLS(ALPN h2) 发送一个 gRPC 风格的 POST，打印响应。
// 用法: node tools/h2_grpc_client.js <proxyPort> <targetPort> <caFile> <path>
const net = require('net');
const tls = require('tls');
const http2 = require('http2');
const fs = require('fs');

const [proxyPort, targetPort, caFile, path] = process.argv.slice(2);
const frame = Buffer.from([0, 0, 0, 0, 5, ...Buffer.from('hello')]);

const sock = net.connect(Number(proxyPort), '127.0.0.1');
let connected = false;

sock.on('error', (e) => {
  console.log(JSON.stringify({ stage: 'proxy-connect', error: String(e) }));
  process.exit(1);
});

sock.on('data', function onData(chunk) {
  if (connected) return;
  const text = chunk.toString('latin1');
  if (!/^HTTP\/1\.[01] 200/.test(text)) {
    console.log(JSON.stringify({ stage: 'connect-response', head: text.slice(0, 200) }));
    process.exit(1);
  }
  connected = true;
  sock.removeListener('data', onData);

  const tlsSock = tls.connect({
    socket: sock,
    servername: 'test.local',
    ALPNProtocols: ['h2'],
    ca: fs.readFileSync(caFile),
    rejectUnauthorized: false,
  });

  tlsSock.on('error', (e) => {
    console.log(JSON.stringify({ stage: 'tls', error: String(e) }));
    process.exit(1);
  });

  tlsSock.on('secureConnect', () => {
    const alpn = tlsSock.alpnProtocol;
    const client = http2.connect(`https://test.local:${targetPort}`, {
      createConnection: () => tlsSock,
    });
    client.on('error', (e) => {
      console.log(JSON.stringify({ stage: 'h2-session', alpn, error: String(e) }));
      process.exit(1);
    });
    const req = client.request({
      ':method': 'POST',
      ':path': path,
      'content-type': 'application/grpc',
      te: 'trailers',
    });
    let body = Buffer.alloc(0);
    let headers = null;
    let trailers = null;
    req.on('response', (h) => { headers = h; });
    req.on('trailers', (t) => { trailers = t; });
    req.on('data', (d) => { body = Buffer.concat([body, d]); });
    req.on('error', (e) => {
      console.log(JSON.stringify({ stage: 'request', alpn, error: String(e) }));
      process.exit(1);
    });
    req.on('end', () => {
      console.log(JSON.stringify({
        stage: 'done',
        alpn,
        status: headers && headers[':status'],
        headers,
        trailers,
        bodyHex: body.toString('hex'),
        bodyText: body.toString('latin1'),
      }));
      client.close();
      process.exit(0);
    });
    req.write(frame);
    req.end();
  });
});

sock.write(`CONNECT test.local:${targetPort} HTTP/1.1\r\nHost: test.local:${targetPort}\r\n\r\n`);
setTimeout(() => {
  console.log(JSON.stringify({ stage: 'timeout' }));
  process.exit(1);
}, 25000);
