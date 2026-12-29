// Service models use name; downloader catalog and plan entries use id.
// Keep the wire title, model IDs and user-assigned deployment names intact.
const englishModelTitles = new Map([
  ['wenetspeech_u2pp_conformer_libtorch', 'WeNet WenetSpeech · Quantized'],
  ['sos5537_wenetspeech_u2pp_conformer_libtorch', 'WeNet WenetSpeech · Full precision'],
  ['funasr_paraformer_zh', 'FunASR Paraformer · Chinese'],
  ['funasr_paraformer_en', 'FunASR Paraformer · English'],
  ['funasr_ct_punc', 'FunASR CT-Transformer · Automatic punctuation'],
]);
function modelTitle(model) {
  if (document.documentElement.lang === 'en') {
    const title = englishModelTitles.get(model.id || model.name);
    if (title) return title;
  }
  return model.title || model.name || model.id;
}
