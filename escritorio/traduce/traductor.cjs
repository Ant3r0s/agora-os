// Traduce entre español e inglés con el motor de Firefox, dentro de este PC. Una petición por línea:  {"id":1,"a":"en","textos":["Hola"]}  →  {"id":1,"textos":["Hello"]}
'use strict';
const fs = require('fs'), path = require('path'), vm = require('vm');
const home = process.argv[2], ALIGN = {model: 256, lex: 64, vocab: 64};
const load = vm.runInThisContext(`(function (require, process, __dirname, __filename, performance) {${fs.readFileSync(path.join(__dirname, 'bergamot-translator.js'), 'utf8')}\nreturn loadBergamot;})`)(require, process, __dirname, __filename, performance);
const CONFIG = Object.entries({'beam-size': 1, normalize: '1.0', 'word-penalty': 0, 'max-length-break': 128, 'mini-batch-words': 1024, workspace: 24, 'max-length-factor': '2.0', 'skip-cost': true, 'cpu-threads': 0,
  quiet: true, 'quiet-translation': true, 'gemm-precision': 'int8shiftAlphaAll', alignment: 'soft'}).map(([k, v]) => `            ${k}: ${v}\n`).join('');
const models = {};

function model(b, from, to) {
  const pair = from + to;
  if (!models[pair]) {
    const got = {};
    for (const kind of Object.keys(ALIGN)) {
      const raw = fs.readFileSync(path.join(home, pair, kind));
      got[kind] = new b.AlignedMemory(raw.length, ALIGN[kind]);
      got[kind].getByteArrayView().set(raw);
    }
    const vocabs = new b.AlignedMemoryList();
    vocabs.push_back(got.vocab);
    models[pair] = new b.TranslationModel(from, to, `\n${CONFIG}            `, got.model, got.lex, vocabs, null);
  }
  return models[pair];
}

function run(b, service, texts, to) {
  const out = texts.map(() => ''), full = texts.map((t, k) => k).filter(k => texts[k].trim());       // un párrafo vacío rompe el motor
  if (!full.length) return out;
  const list = new b.VectorString(), options = new b.VectorResponseOptions();
  for (const k of full) { list.push_back(texts[k]); options.push_back({qualityScores: false, alignment: false, html: false}); }
  const got = service.translate(model(b, to === 'en' ? 'es' : 'en', to), list, options);
  full.forEach((k, n) => { out[k] = got.get(n).getTranslatedText(); });
  got.delete(); list.delete(); options.delete();
  return out;
}

const b = load({INITIAL_MEMORY: 41943040, print() {}, printErr() {}, wasmBinary: fs.readFileSync(path.join(home, 'bergamot.wasm')), onAbort() { process.exit(2); }, async onRuntimeInitialized() {
  await null;
  const service = new b.BlockingService({cacheSize: 0});
  for await (const line of require('readline').createInterface({input: process.stdin})) {
    let ask = {};
    try { ask = JSON.parse(line); console.log(JSON.stringify({id: ask.id, textos: run(b, service, ask.textos, ask.a)})); }
    catch (error) { console.log(JSON.stringify({id: ask.id, fallo: String(error).slice(0, 200)})); }
  }
}});
