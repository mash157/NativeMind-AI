const http = require('http');
const fs = require('fs');

function streamChat(model, messageText, attachments = []) {
  return new Promise((resolve, reject) => {
    const postData = JSON.stringify({
      model,
      messages: [{ role: 'user', content: messageText }],
      attachments,
    });
    const req = http.request({
      hostname: 'localhost', port: 8000, path: '/api/chat', method: 'POST',
      headers: { 'Content-Type': 'application/json', 'Content-Length': Buffer.byteLength(postData) },
    }, (res) => {
      let buffer = '', content = '', resolvedModel = null;
      res.on('data', (chunk) => {
        buffer += chunk.toString();
        const lines = buffer.split('\n');
        buffer = lines.pop();
        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          try {
            const data = JSON.parse(line.slice(6));
            if (data.content) content += data.content;
            if (data.model && !resolvedModel) resolvedModel = data.model;
            if (data.error) content = `[ERROR] ${data.error}`;
            if (data.done) { resolve({ content, model: resolvedModel }); return; }
          } catch (e) {}
        }
      });
      res.on('error', reject);
    });
    req.write(postData);
    req.end();
  });
}

async function run() {
  let p = 0, f = 0;
  const ok = (c, n) => { if (c) { console.log(`  ✅ ${n}`); p++; } else { console.log(`  ❌ ${n}`); f++; } };

  // Wait for server
  await new Promise(r => setTimeout(r, 3000));

  // Health
  const healthData = await new Promise((res, rej) => {
    http.get('http://localhost:8000/api/health', r => {
      let d = ''; r.on('data', c => d += c); r.on('end', () => res(JSON.parse(d)));
    }).on('error', rej);
  });
  console.log('\n📋 Health Check');
  ok(healthData.ollama, 'Ollama running');
  ok(healthData.qwen3_8b, 'qwen3:8b available');
  ok(healthData.qwen3_vl_4b, 'qwen3-vl:4b available');

  // Models
  const modelsData = await new Promise((res, rej) => {
    http.get('http://localhost:8000/api/models', r => {
      let d = ''; r.on('data', c => d += c); r.on('end', () => res(JSON.parse(d)));
    }).on('error', rej);
  });
  console.log('\n📋 Models Endpoint');
  ok(modelsData.models.length === 2, 'Two models returned');
  const q8 = modelsData.models.find(m => m.name === 'qwen3:8b');
  const qv = modelsData.models.find(m => m.name === 'qwen3-vl:4b');
  ok(q8?.available && q8?.type === 'text', 'qwen3:8b type=text available=true');
  ok(qv?.available && qv?.type === 'vision', 'qwen3-vl:4b type=vision available=true');

  // TEST 3: Normal text (Auto → qwen3:8b)
  console.log('\n📋 TEST 3 — Normal text chat (Auto → qwen3:8b)');
  const r3 = await streamChat('auto', 'What is 2+2? Reply in one word.');
  ok(r3.model === 'qwen3:8b', `Routed to qwen3:8b (got: ${r3.model})`);
  ok(r3.content.length > 0, `Response: "${r3.content.trim().slice(0, 50)}"`);

  // TEST 4: Explicit Qwen3 8B
  console.log('\n📋 TEST 4 — Explicit Qwen3 8B');
  const r4 = await streamChat('qwen3:8b', 'What color is the sky? One word.');
  ok(r4.model === 'qwen3:8b', `Explicit qwen3:8b (got: ${r4.model})`);

  // TEST 5: Explicit Qwen3-VL (text only, manual override respected)
  console.log('\n📋 TEST 5 — Explicit Qwen3-VL 4B (text only)');
  const r5 = await streamChat('qwen3-vl:4b', 'What is 1+1? Reply in one word.');
  ok(r5.model === 'qwen3-vl:4b', `Manual VL respected (got: ${r5.model})`);

  // TEST 6: Image with Auto (→ qwen3-vl:4b)
  console.log('\n📋 TEST 6 — Image + Auto → qwen3-vl:4b');
  const imgB64 = Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPgPAAEBAQBEt9WBAAAAABJRU5ErkJggg==', 'base64').toString('base64');
  const r6 = await streamChat('auto', 'What do you see in this image?', [
    { filename: 'test.png', content_type: 'image/png', image_base64: imgB64 },
  ]);
  ok(r6.model === 'qwen3-vl:4b', `Auto routed to VL for image (got: ${r6.model})`);
  ok(r6.content.length > 0 && !r6.content.includes('[ERROR]'), `Response: "${r6.content.trim().slice(0, 80)}"`);

  // TEST 7: Image with explicit Qwen3 8B (override)
  console.log('\n📋 TEST 7 — Image + explicit Qwen3 8B (manual override)');
  const r7 = await streamChat('qwen3:8b', 'Describe this image.', [
    { filename: 'test.png', content_type: 'image/png', image_base64: imgB64 },
  ]);
  ok(r7.model === 'qwen3:8b', `Override respected (got: ${r7.model})`);

  // TEST 8: Image-only (no text, default instruction)
  console.log('\n📋 TEST 8 — Image-only (no text, default instruction)');
  const r8 = await streamChat('auto', '', [
    { filename: 'test.png', content_type: 'image/png', image_base64: imgB64 },
  ]);
  ok(r8.model === 'qwen3-vl:4b', `Auto routed to VL for image-only (got: ${r8.model})`);

  console.log(`\n${'='.repeat(50)}`);
  console.log(`Results: ${p} passed, ${f} failed`);
  console.log(`${'='.repeat(50)}\n`);
  process.exit(f > 0 ? 1 : 0);
}
run().catch(e => { console.error(e); process.exit(1); });
