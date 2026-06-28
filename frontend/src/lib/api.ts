// FastAPI バックエンド (/api/*) を叩く薄いクライアント。
// すべて cache:'no-store' で、一覧の更新が即UIに反映されるようにする。

async function J(r: Response) {
  if (!r.ok) {
    const t = await r.text().catch(() => r.statusText)
    throw new Error(t || r.statusText)
  }
  const ct = r.headers.get('content-type') || ''
  return ct.includes('json') ? r.json() : r.text()
}

function form(obj: Record<string, any>) {
  const f = new FormData()
  for (const k in obj) {
    if (obj[k] !== undefined && obj[k] !== null) f.append(k, obj[k])
  }
  return f
}

const NS: RequestInit = { cache: 'no-store' }
const get = (url: string) => fetch(url, NS).then(J)
const post = (url: string, body?: any) => fetch(url, { method: 'POST', body, ...NS }).then(J)
const del = (url: string) => fetch(url, { method: 'DELETE', ...NS }).then(J)

export const api = {
  // 話者
  speakers: () => get('/api/speakers'),
  addSpeaker: (name: string) => post('/api/speakers', form({ name })),
  delSpeaker: (name: string) => del(`/api/speakers/${encodeURIComponent(name)}`),
  files: (name: string) => get(`/api/speakers/${encodeURIComponent(name)}/files`),
  delVoice: (name: string, fn: string) =>
    del(`/api/speakers/${encodeURIComponent(name)}/files/${encodeURIComponent(fn)}`),
  analyze: (file: File) => post('/api/analyze', form({ file })),
  addVoice: (name: string, file: File, mode: string) =>
    post(`/api/speakers/${encodeURIComponent(name)}/voices`, form({ file, mode })),
  zip: (name: string) => post(`/api/speakers/${encodeURIComponent(name)}/zip`),

  // カバー
  // download(YouTube等)は通常UIから外し、隠しページ #/youtube からのみ使う（個人利用専用）
  download: (url: string, name?: string) => post('/api/cover/download', form({ url, name })),
  uploadSource: (file: File) => post('/api/cover/upload-source', form({ file })),
  separate: (file: string, model = 'best') =>
    post('/api/cover/separate', form({ file, karaoke_model: model })),
  uploadConverted: (song: string, file: File) =>
    post('/api/cover/upload-converted', form({ song, file })),
  mix: (song: string, vocal: string, vocal_gain: number, inst_gain: number) =>
    post('/api/cover/mix', form({ song, vocal, vocal_gain, inst_gain })),
  sources: () => get('/api/cover/sources'),
  works: () => get('/api/cover/works'),
  outputs: () => get('/api/cover/outputs'),
  delWork: (song: string) => del(`/api/cover/works/${encodeURIComponent(song)}`),
  delConverted: (song: string) => del(`/api/cover/works/${encodeURIComponent(song)}/converted`),
  delOutput: (name: string) => del(`/api/cover/outputs/${encodeURIComponent(name)}`),

  // Colab連携（学習・声変換をColab GPUで自動実行）
  colabGetConfig: () => get('/api/colab/config'),
  colabSetConfig: (colab_url: string, api_key: string) =>
    post('/api/colab/config', form({ colab_url, api_key })),
  colabHealth: () => get('/api/colab/health'),
  colabModels: () => get('/api/colab/models'),
  colabTrain: (speaker: string, opts: Record<string, any> = {}) =>
    post('/api/colab/train', form({ speaker, ...opts })),
  colabConvert: (song: string, opts: Record<string, any>) =>
    post('/api/colab/convert', form({ song, ...opts })),
  saveConvertSettings: (song: string, opts: Record<string, any>) =>
    post(`/api/cover/works/${encodeURIComponent(song)}/settings`, form(opts)),

  // 共通
  job: (jid: string) => get(`/api/jobs/${jid}`),
  guide: () => fetch('/api/guide', NS).then((r) => r.text()),
  audioUrl: (path: string) => `/api/audio?path=${encodeURIComponent(path)}`,
}
