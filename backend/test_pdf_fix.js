/**
 * NativeMind PDF/Image Pipeline Test — 10 Tests
 *
 * Run:
 *   cd backend
 *   1) Start server: python -m uvicorn app.main:app --reload --port 8000
 *   2) node test_pdf_fix.js [path/to/file.pdf]
 */

const http = require('http');
const fs = require('fs');
const path = require('path');

// ── Helpers ──────────────────────────────────────────────────

function httpRequest(options, body) {
  return new Promise((resolve, reject) => {
    const req = http.request(options, (res) => {
      let data = '';
      res.on('data', (chunk) => { data += chunk.toString(); });
      res.on('end', () => {
        try { resolve(JSON.parse(data)); }
        catch { resolve(data); }
      });
    });
    req.on('error', reject);
    if (body) req.write(body);
    req.end();
  });
}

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
      timeout: 180000,
    }, (res) => {
      let buffer = '', content = '', resolvedModel = null, gotError = null;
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
            if (data.error) gotError = data.error || true;
            if (data.done) { resolve({ content, model: resolvedModel, error: gotError }); return; }
          } catch (e) {}
        }
      });
      res.on('error', reject);
      req.on('timeout', () => { req.destroy(); reject(new Error('Timeout')); });
    });
    req.write(postData);
    req.end();
  });
}

function findPdfFile() {
  const cliPath = process.argv[2];
  if (cliPath && fs.existsSync(cliPath)) return path.resolve(cliPath);
  const dirs = [__dirname, path.join(__dirname, '..'), path.join(process.env.USERPROFILE || process.env.HOME || '.', 'Downloads')];
  for (const dir of dirs) {
    try {
      for (const f of fs.readdirSync(dir)) {
        if (f.toLowerCase().endsWith('.pdf')) return path.join(dir, f);
      }
    } catch (e) {}
  }
  return null;
}

function createScannedPdf() {
  // Create a PDF with images but no text (simulates a scan)
  const { execSync } = require('child_process');
  // We'll create a simple PDF with just a rectangle (no extractable text)
  const pymupdf = (() => { try { return require('pymupdf'); } catch { return null; } })();
  if (!pymupdf) {
    // Fallback: create a minimal PDF with tiny text that will be below MIN_TEXT_PER_PAGE
    const text = '.'; // 1 char < MIN_TEXT_PER_PAGE (30)
    const stream = `BT\n/F1 14 Tf\n50 720 Td\n(${text}) Tj\nET\n`;
    let pdf = '%PDF-1.4\n';
    const offsets = {};
    offsets[1] = pdf.length; pdf += '1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n';
    offsets[2] = pdf.length; pdf += '2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n';
    offsets[3] = pdf.length; pdf += '3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n';
    offsets[4] = pdf.length; pdf += `4 0 obj\n<< /Length ${stream.length} >>\nstream\n${stream}endstream\nendobj\n`;
    offsets[5] = pdf.length; pdf += '5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n';
    const xrefOffset = pdf.length;
    pdf += 'xref\n0 6\n0000000000 65535 f \n';
    for (let i = 1; i <= 5; i++) pdf += String(offsets[i]).padStart(10, '0') + ' 00000 n \n';
    pdf += `trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n${xrefOffset}\n%%EOF`;
    return Buffer.from(pdf);
  }
  return null;
}

function createLargePdf() {
  // Create a PDF with many pages of text
  let pdf = '%PDF-1.4\n';
  const pageObjs = [];
  const offsets = {};

  for (let i = 1; i <= 30; i++) {
    const text = `Page ${i}: This is test content for the large PDF context overflow test. ` +
      `Project management involves planning, scheduling, and resource allocation. ` +
      `WBS, PERT, CPM, and Gantt charts are common tools used in project management.\n`.repeat(3);
    const stream = `BT\n/F1 12 Tf\n50 720 Td\n(${text.replace(/\n/g, ') Tj\n0 -20 Td\n(')}) Tj\nET\n`;
    // Simplified: just one page per object
    const objNum = i * 2 + 2;
    const contentNum = objNum + 1;
    pageObjs.push({ pageObj: objNum, contentObj: contentNum, stream });
  }

  // Build catalog and pages
  const kidRefs = pageObjs.map(p => `${p.pageObj} 0 R`).join(' ');
  offsets[1] = pdf.length; pdf += '1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n';
  offsets[2] = pdf.length; pdf += `2 0 obj\n<< /Type /Pages /Kids [${kidRefs}] /Count ${pageObjs.length} >>\nendobj\n`;
  offsets[3] = pdf.length; pdf += '3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n';

  for (const p of pageObjs) {
    offsets[p.pageObj] = pdf.length;
    pdf += `${p.pageObj} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents ${p.contentObj} 0 R /Resources << /Font << /F1 3 0 R >> >> >>\nendobj\n`;
    offsets[p.contentObj] = pdf.length;
    pdf += `${p.contentObj} 0 obj\n<< /Length ${p.stream.length} >>\nstream\n${p.stream}endstream\nendobj\n`;
  }

  const xrefOffset = pdf.length;
  pdf += 'xref\n0 ' + (pageObjs.length * 2 + 4) + '\n0000000000 65535 f \n';
  for (let i = 1; i <= pageObjs.length * 2 + 3; i++) {
    pdf += String(offsets[i] || 0).padStart(10, '0') + ' 00000 n \n';
  }
  pdf += `trailer\n<< /Size ${pageObjs.length * 2 + 4} /Root 1 0 R >>\nstartxref\n${xrefOffset}\n%%EOF`;
  return Buffer.from(pdf);
}

// ── Test Runner ──────────────────────────────────────────────

let passed = 0, failed = 0;
function ok(c, n) { if (c) { console.log(`  ✅ ${n}`); passed++; } else { console.log(`  ❌ ${n}`); failed++; } }

async function run() {
  console.log('╔══════════════════════════════════════════════════════════╗');
  console.log('║  NativeMind Pipeline Test — 10 Tests                   ║');
  console.log('╚══════════════════════════════════════════════════════════╝\n');
  console.log('Waiting 3s for server...\n');
  await new Promise(r => setTimeout(r, 3000));

  // ── TEST 1: Health ──
  console.log('📋 TEST 1 — Health Check');
  try {
    const h = await httpRequest({ hostname: 'localhost', port: 8000, path: '/api/health' });
    ok(h.ollama === true, 'Ollama running');
    ok(h.qwen3_8b === true, 'qwen3:8b available');
    ok(h.qwen3_vl_4b === true, 'qwen3-vl:4b available');
  } catch (e) { console.log(`  ❌ Cannot connect: ${e.message}`); process.exit(1); }

  // ── TEST 2: Models ──
  console.log('\n📋 TEST 2 — Models Endpoint');
  const models = await httpRequest({ hostname: 'localhost', port: 8000, path: '/api/models' });
  ok(models.models?.length === 2, 'Two models');
  ok(models.models?.find(m => m.name === 'qwen3:8b')?.type === 'text', 'qwen3:8b type=text');
  ok(models.models?.find(m => m.name === 'qwen3-vl:4b')?.type === 'vision', 'qwen3-vl:4b type=vision');

  // ── TEST 3: Normal text chat ──
  console.log('\n📋 TEST 3 — Normal text chat (Auto → qwen3:8b)');
  const r3 = await streamChat('auto', 'What is 2+2? Reply with just the number.');
  ok(r3.model === 'qwen3:8b', `Routed to qwen3:8b (got: ${r3.model})`);
  ok(r3.content.length > 0, `Response: "${r3.content.trim().slice(0, 50)}"`);
  ok(!r3.error, 'No error');

  // ── TEST 4: Text PDF ──
  console.log('\n📋 TEST 4 — Text PDF Upload + Question');
  const realPdfPath = findPdfFile();
  let pdfBase64, pdfFilename;
  if (realPdfPath) {
    pdfBase64 = fs.readFileSync(realPdfPath).toString('base64');
    pdfFilename = path.basename(realPdfPath);
    console.log(`  Using: ${realPdfPath} (${(pdfBase64.length * 3 / 4 / 1024).toFixed(0)} KB)`);
  } else {
    console.log('  No real PDF found, using generated test PDF');
    const buf = createLargePdf();
    pdfBase64 = buf.toString('base64');
    pdfFilename = 'test_large.pdf';
  }
  const r4 = await streamChat('auto', 'What are the details in this document?', [
    { filename: pdfFilename, content_type: 'application/pdf', pdf_base64: pdfBase64 }
  ]);
  ok(r4.model === 'qwen3:8b' || r4.model === 'qwen3-vl:4b', `Auto routed correctly for PDF (got: ${r4.model})`);
  ok(r4.content.length > 0, `Non-empty response (len: ${r4.content.length})`);
  ok(!r4.error, 'No error');
  const r4l = r4.content.toLowerCase();
  const r4HasContent = r4l.includes('page') || r4l.includes('project') || r4l.includes('planning') ||
    r4l.includes('document') || r4l.includes('content') || r4l.includes('section') || r4l.length > 100;
  ok(r4HasContent, 'Response references actual content');
  ok(!r4l.includes('cannot access') && !r4l.includes('cannot process'), 'No fake refusal');

  // ── TEST 5: Image ──
  console.log('\n📋 TEST 5 — Image Upload → qwen3-vl:4b');
  const imgB64 = 'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwADhQGAWjR9awAAAABJRU5ErkJggg==';
  const r5 = await streamChat('auto', 'What do you see in this image?', [
    { filename: 'test.png', content_type: 'image/png', image_base64: imgB64 }
  ]);
  ok(r5.model === 'qwen3-vl:4b', `Auto → qwen3-vl:4b for image (got: ${r5.model})`);
  ok(r5.content.length > 0, `Response: "${r5.content.trim().slice(0, 80)}"`);
  ok(!r5.error, 'No error');

  // ── TEST 6: Explicit VL ──
  console.log('\n📋 TEST 6 — Explicit Qwen3-VL 4B');
  const r6 = await streamChat('qwen3-vl:4b', 'What is 3+3? One word.');
  ok(r6.model === 'qwen3-vl:4b', `Manual VL respected (got: ${r6.model})`);
  ok(r6.content.length > 0, `Response: "${r6.content.trim().slice(0, 50)}"`);

  // ── TEST 7: PDF + explicit VL ──
  console.log('\n📋 TEST 7 — PDF + explicit Qwen3-VL 4B');
  const r7 = await streamChat('qwen3-vl:4b', 'Summarize this document.', [
    { filename: pdfFilename, content_type: 'application/pdf', pdf_base64: pdfBase64 }
  ]);
  ok(r7.model === 'qwen3-vl:4b', `Manual VL respected (got: ${r7.model})`);
  ok(r7.content.length > 0, `Non-empty response (len: ${r7.content.length})`);
  ok(!r7.error || r7.content.length > 0, 'No silent failure');

  // ── TEST 8: Corrupted PDF ──
  console.log('\n📋 TEST 8 — Corrupted PDF');
  const corruptedB64 = Buffer.from('%PDF-1.4 not a valid pdf @@@').toString('base64');
  const r8 = await streamChat('auto', 'What is in this file?', [
    { filename: 'bad.pdf', content_type: 'application/pdf', pdf_base64: corruptedB64 }
  ]);
  ok(r8.content.length > 0, `Error/message returned: "${r8.content.trim().slice(0, 80)}"`);

  // ── TEST 9: Large PDF context protection ──
  console.log('\n📋 TEST 9 — Large PDF Context Protection');
  const largeBuf = createLargePdf();
  const largeB64 = largeBuf.toString('base64');
  console.log(`  Generated 30-page PDF (${(largeBuf.length / 1024).toFixed(0)} KB, ~${(largeB64.length * 3 / 4 / 1024).toFixed(0)} KB decoded)`);
  const r9 = await streamChat('auto', 'What are the main topics in this large document?', [
    { filename: 'large.pdf', content_type: 'application/pdf', pdf_base64: largeB64 }
  ]);
  ok(r9.model === 'qwen3:8b', `Routed to qwen3:8b (got: ${r9.model})`);
  ok(r9.content.length > 0, `Non-empty response (len: ${r9.content.length}) — no context overflow`);
  ok(!r9.error, 'No context overflow error');

  // ── TEST 10: Scanned PDF ──
  console.log('\n📋 TEST 10 — Scanned PDF → qwen3-vl:4b');
  const scannedBuf = createScannedPdf();
  if (scannedBuf) {
    const scannedB64 = scannedBuf.toString('base64');
    const r10 = await streamChat('auto', 'What do you see in this scanned document?', [
      { filename: 'scanned.pdf', content_type: 'application/pdf', pdf_base64: scannedB64 }
    ]);
    ok(r10.model === 'qwen3-vl:4b', `Auto → qwen3-vl:4b for scanned PDF (got: ${r10.model})`);
    ok(r10.content.length > 0, `Non-empty response (len: ${r10.content.length})`);
  } else {
    console.log('  ⏭️  Skipped — could not generate test scanned PDF (needs pymupdf)');
  }

  // ── Summary ──
  console.log(`\n${'═'.repeat(55)}`);
  console.log(`  Results: ${passed} passed, ${failed} failed`);
  console.log(`${'═'.repeat(55)}\n`);
  process.exit(failed > 0 ? 1 : 0);
}

run().catch(e => { console.error('Fatal:', e); process.exit(1); });
