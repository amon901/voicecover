import { useEffect, useRef, useState } from 'react'
import { api } from '../lib/api'
import {
  PageHeader, Card, SectionTitle, Button, Badge, Input, Empty, useJob, JobBar, Audio,
} from '../components/ui'

function Drop({ onFile }: any) {
  const [over, setOver] = useState(false)
  return (
    <label
      onDragOver={(e) => { e.preventDefault(); setOver(true) }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => { e.preventDefault(); setOver(false); const f = e.dataTransfer.files[0]; if (f) onFile(f) }}
      className={`block border-2 border-dashed rounded-2xl p-8 text-center cursor-pointer transition ${
        over ? 'border-brand bg-brand/5' : 'border-line hover:border-brand/50'
      }`}
    >
      <input
        type="file"
        className="hidden"
        accept=".wav,.mp3,.m4a,.flac,.webm,.ogg,audio/*"
        onChange={(e) => { const f = e.target.files?.[0]; if (f) onFile(f) }}
      />
      <div className="text-3xl mb-2">🎙️</div>
      <div className="text-sm text-sub">ここに音声をドロップ、またはクリックして選択</div>
      <div className="text-[11px] text-mute mt-1">wav / mp3 / m4a / flac / webm（伴奏入りでもOK）</div>
    </label>
  )
}

// 読み上げ/歌唱のガイド文。録音のとっかかり用（自由録音でもOK）。
const PROMPTS = [
  'あらゆる現実を、すべて自分のほうへねじ曲げたのだ。',
  '吾輩は猫である。名前はまだ無い。',
  '小さな鳥が、朝日の中をまっすぐに飛んでいく。',
  '今日はいい天気だから、すこし遠くまで歩いてみよう。',
  '好きな歌のサビを、いつものように口ずさんでみてください。',
]

function fmtTime(s: number) {
  const m = Math.floor(s / 60)
  const r = s % 60
  return `${m}:${r.toString().padStart(2, '0')}`
}

// 追加前のローカルファイル(録音クリップ等)を試聴する。ObjectURL は破棄まで面倒を見る。
function LocalAudio({ file }: { file: File }) {
  const [url, setUrl] = useState('')
  useEffect(() => {
    const u = URL.createObjectURL(file)
    setUrl(u)
    return () => URL.revokeObjectURL(u)
  }, [file])
  return url ? (
    <audio key={url} controls src={url} className="h-8 w-full max-w-xs">
      <track kind="captions" />
    </audio>
  ) : null
}

// ブラウザのマイクから録音し、停止すると 1クリップを File にして onClip に渡す。
// 録音データは伴奏が無いので、追加時は mode='raw'（整形のみ）で取り込む。
function Recorder({ disabled, onClip }: { disabled?: boolean; onClip: (f: File) => void }) {
  const [recording, setRecording] = useState(false)
  const [secs, setSecs] = useState(0)
  const [idx, setIdx] = useState(0)
  const mrRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const timerRef = useRef<number | null>(null)

  function stopTimer() {
    if (timerRef.current) { clearInterval(timerRef.current); timerRef.current = null }
  }
  useEffect(() => () => stopTimer(), [])

  async function start() {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: false, noiseSuppression: false, autoGainControl: false },
      })
      const mr = new MediaRecorder(stream)
      chunksRef.current = []
      mr.ondataavailable = (e) => { if (e.data.size) chunksRef.current.push(e.data) }
      mr.onstop = () => {
        stream.getTracks().forEach((t) => t.stop())
        const type = mr.mimeType || 'audio/webm'
        const blob = new Blob(chunksRef.current, { type })
        const ext = type.includes('ogg') ? 'ogg' : 'webm'
        onClip(new File([blob], `rec_${Date.now()}.${ext}`, { type }))
      }
      mr.start()
      mrRef.current = mr
      setRecording(true)
      setSecs(0)
      timerRef.current = window.setInterval(() => setSecs((s) => s + 1), 1000)
    } catch (e: any) {
      alert('マイクにアクセスできませんでした。ブラウザのマイク許可を確認してください。\n' + (e?.message || ''))
    }
  }

  function stop() {
    mrRef.current?.stop()
    mrRef.current = null
    setRecording(false)
    stopTimer()
  }

  return (
    <div className="rounded-2xl border border-line bg-bg2 p-5">
      <div className="text-xs text-mute mb-2">読む文（タップで切替・自由でもOK）</div>
      <button
        onClick={() => setIdx((i) => (i + 1) % PROMPTS.length)}
        disabled={recording}
        className="w-full text-left text-sm leading-relaxed rounded-xl bg-panel2 px-4 py-3 mb-4 hover:text-ink text-sub disabled:opacity-60"
      >
        “{PROMPTS[idx]}”
      </button>

      <div className="flex items-center gap-3">
        {!recording ? (
          <Button onClick={start} disabled={disabled} className="flex-1">
            ● 録音する
          </Button>
        ) : (
          <Button variant="cyan" onClick={stop} className="flex-1">
            ■ 停止して追加
          </Button>
        )}
        <div className={`font-mono text-sm tabular-nums ${recording ? 'text-bad' : 'text-mute'}`}>
          {recording && <span className="inline-block w-2 h-2 rounded-full bg-bad mr-2 animate-pulse align-middle" />}
          {fmtTime(secs)}
        </div>
      </div>
      <div className="text-[11px] text-mute mt-2 leading-relaxed">
        静かな部屋で、口とマイクの距離を一定に。1クリップ 5〜15秒くらいを何本も録ると安定します。
      </div>
    </div>
  )
}

export default function Voices() {
  const [speakers, setSpeakers] = useState<any[]>([])
  const [active, setActive] = useState('')
  const [files, setFiles] = useState<any[]>([])
  const [newName, setNewName] = useState('')
  const [pending, setPending] = useState<File | null>(null)
  const [fromRec, setFromRec] = useState(false)
  const [analysis, setAnalysis] = useState<any>(null)
  const [mode, setMode] = useState('auto')
  const { job, start, clear } = useJob()
  const train = useJob()

  async function loadSpeakers(select?: string) {
    const s = await api.speakers()
    setSpeakers(s)
    const next = select || active || (s[0] && s[0].name) || ''
    setActive(next)
  }
  async function loadFiles(name: string) {
    if (name) setFiles(await api.files(name))
    else setFiles([])
  }
  useEffect(() => { loadSpeakers() }, [])
  useEffect(() => { loadFiles(active) }, [active])

  async function onPick(f: File, isRec = false) {
    setPending(f)
    setFromRec(isRec)
    setAnalysis(null)
    // 録音データは伴奏が無いので「整形のみ」が既定。アップロードは自動判定。
    setMode(isRec ? 'raw' : 'auto')
    try { setAnalysis(await api.analyze(f)) } catch {}
  }

  async function addVoice() {
    if (!pending || !active) return
    const { job: jid } = await api.addVoice(active, pending, mode)
    start(jid, () => {
      setPending(null); setAnalysis(null); clear()
      loadFiles(active); loadSpeakers()
    })
  }

  async function createSpeaker() {
    if (!newName.trim()) return
    const r = await api.addSpeaker(newName.trim())
    setNewName('')
    await loadSpeakers(r.name)
  }

  function trainOnColab() {
    if (!active) return
    if (!confirm(`「${active}」の声で Colab で学習を始めます。\n数十分かかります。Colab のタブは開いたままにしてください。`)) return
    api.colabTrain(active)
      .then(({ job: jid }) => train.start(jid, () => loadSpeakers()))
      .catch((e: any) => alert(e.message))
  }

  const totalMin = files.reduce((s, f) => s + (f.duration || 0), 0) / 60

  return (
    <>
      <PageHeader title="声データ" desc="話者ごとに歌声を管理。追加時に「クリーン化が必要か」を自動で判定します。" />

      {/* 話者タブ */}
      <div className="flex items-center gap-2 mb-5 flex-wrap">
        {speakers.map((s) => (
          <button
            key={s.name}
            onClick={() => setActive(s.name)}
            className={`px-4 py-2 rounded-xl text-sm transition ${
              active === s.name ? 'bg-brand/20 text-ink glow-brand' : 'bg-panel2 text-sub hover:text-ink'
            }`}
          >
            {s.name} <span className="text-[11px] text-mute ml-1">{s.minutes}分</span>
          </button>
        ))}
        <div className="flex items-center gap-2 ml-2">
          <Input
            value={newName}
            onChange={(e: any) => setNewName(e.target.value)}
            placeholder="新しい話者 (例: friend)"
            className="!w-44"
          />
          <Button variant="ghost" onClick={createSpeaker}>＋ 追加</Button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        {/* 声を追加 */}
        <Card>
          <SectionTitle hint={active ? `追加先: ${active}` : '話者を選択'}>声を追加</SectionTitle>
          {!pending && (
            <div className="space-y-3">
              <Recorder disabled={!active || job?.status === 'running'} onClip={(f) => onPick(f, true)} />
              <div className="flex items-center gap-3 text-[11px] text-mute">
                <span className="flex-1 h-px bg-line" />または<span className="flex-1 h-px bg-line" />
              </div>
              <Drop onFile={onPick} />
            </div>
          )}
          {pending && (
            <div className="animate-fade">
              <div className="flex items-center justify-between mb-3">
                <div className="text-sm font-medium truncate">{fromRec ? '🎙️ 録音クリップ' : pending.name}</div>
                <button onClick={() => { setPending(null); setAnalysis(null); clear() }} className="text-xs text-mute hover:text-ink">✕ 取消</button>
              </div>

              {fromRec ? (
                <div className="rounded-xl bg-bg2 border border-line p-4 mb-3 text-sm animate-fade">
                  <Badge tone="good">録音データ</Badge>
                  <div className="text-sub mt-2 text-xs leading-relaxed">
                    伴奏が無いので、整形のみ（モノ / 44.1kHz / 音量そろえ）で追加します。
                  </div>
                  {analysis && (
                    <div className="text-[11px] text-mute mt-2">
                      {analysis.duration}s ・ {analysis.samplerate}Hz ・ {analysis.channels}ch ・ peak {analysis.peak}
                    </div>
                  )}
                  <div className="mt-2"><LocalAudio file={pending} /></div>
                </div>
              ) : analysis && (
                <div className="rounded-xl bg-bg2 border border-line p-4 mb-3 text-sm">
                  {analysis.needs_cleaning ? (
                    <div>
                      <Badge tone="warn">クリーン化を推奨</Badge>
                      <div className="text-sub mt-2 text-xs leading-relaxed">
                        理由: {analysis.reasons.join(' / ')}<br />
                        伴奏が混ざっている可能性があります。声だけに分離して整えます。
                      </div>
                    </div>
                  ) : (
                    <div>
                      <Badge tone="good">そのまま使えます</Badge>
                      <div className="text-sub mt-2 text-xs">
                        モノラル / 44.1kHz / 非クリップ。整形のみで追加します。
                      </div>
                    </div>
                  )}
                  <div className="text-[11px] text-mute mt-2">
                    {analysis.duration}s ・ {analysis.samplerate}Hz ・ {analysis.channels}ch ・ peak {analysis.peak}
                  </div>
                </div>
              )}

              <div className="flex items-center gap-2 mb-3 text-xs">
                <span className="text-mute">処理:</span>
                {[
                  { v: 'auto', l: '自動判定' },
                  { v: 'clean', l: '強制クリーン化' },
                  { v: 'raw', l: '整形のみ' },
                ].map((m) => (
                  <button
                    key={m.v}
                    onClick={() => setMode(m.v)}
                    className={`px-2.5 py-1 rounded-lg ${mode === m.v ? 'bg-brand/20 text-brand' : 'bg-panel2 text-sub'}`}
                  >
                    {m.l}
                  </button>
                ))}
              </div>

              <Button onClick={addVoice} disabled={job?.status === 'running'} className="w-full">
                {job?.status === 'running' ? '処理中…' : `${active} に追加`}
              </Button>
              <JobBar job={job} />
            </div>
          )}
        </Card>

        {/* ファイル一覧 */}
        <Card>
          <SectionTitle hint={`${files.length}件 / 計${totalMin.toFixed(1)}分`}>
            {active || '—'} の音声
          </SectionTitle>
          {files.length === 0 && <Empty>まだ音声がありません</Empty>}
          <div className="space-y-2 max-h-[360px] overflow-y-auto">
            {files.map((f) => (
              <div key={f.name} className="flex items-center gap-3 bg-bg2 border border-line rounded-xl p-3">
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2">
                    <span className="text-sm truncate">{f.name}</span>
                    {f.is_clean ? <Badge tone="good">clean</Badge> : <Badge tone="warn">要確認</Badge>}
                  </div>
                  <div className="text-[11px] text-mute mt-0.5">
                    {f.duration}s ・ {f.samplerate}Hz ・ {f.channels}ch
                  </div>
                  <div className="mt-1.5"><Audio path={`dataset/${active}/${f.name}`} /></div>
                </div>
                <button
                  onClick={async () => { await api.delVoice(active, f.name); loadFiles(active); loadSpeakers() }}
                  className="text-xs text-mute hover:text-bad shrink-0"
                >
                  削除
                </button>
              </div>
            ))}
          </div>

          {files.length > 0 && (
            <div className="mt-4 pt-4 border-t border-line">
              <Button
                variant="cyan"
                onClick={trainOnColab}
                disabled={train.job?.status === 'running'}
                className="w-full"
              >
                {train.job?.status === 'running' ? '学習中…' : `この声で Colab で学習する（${totalMin.toFixed(1)}分）`}
              </Button>
              <JobBar job={train.job} />
              <div className="text-[11px] text-mute mt-2 leading-relaxed">
                Colab（<span className="text-sub">設定ページ</span>で接続）で学習し、できたモデルを自動で取り込みます。数十分かかります。
                Colab の「② APIサーバー」セルを実行したままにしておいてください。
              </div>
            </div>
          )}
        </Card>
      </div>
    </>
  )
}
