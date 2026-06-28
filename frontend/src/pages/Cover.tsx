import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import {
  PageHeader, Card, SectionTitle, Button, Badge, Empty, useJob, JobBar, Audio,
} from '../components/ui'

// スライダー1行（ラベル・値・説明つき）
function Slider({ label, value, onChange, min, max, step, hint }: any) {
  return (
    <div className="flex items-center gap-3 text-xs">
      <span className="text-mute w-28 shrink-0">{label}</span>
      <input
        type="range" min={min} max={max} step={step} value={value}
        onChange={(e) => onChange(Number(e.target.value))}
        className="flex-1 accent-[var(--color-brand)]"
      />
      <span className="text-sub w-10 text-right tabular-nums">{value}</span>
      {hint && <span className="text-mute w-44 shrink-0 leading-tight">{hint}</span>}
    </div>
  )
}

// 1曲ぶんの声変換カード。設定は曲ごとにサーバへ保存される。
function ConvertRow({ w, models, onDone, onDelete, uploadConverted }: any) {
  const init = w.settings || {}
  const [speaker, setSpeaker] = useState(init.speaker || (models[0]?.speaker ?? ''))
  const [pitch, setPitch] = useState(init.pitch ?? 0)
  const [indexRate, setIndexRate] = useState(init.index_rate ?? 0.7)
  const [protect, setProtect] = useState(init.protect ?? 0.4)
  const [volEnv, setVolEnv] = useState(init.volume_envelope ?? 0.25)
  const [open, setOpen] = useState(false)
  const conv = useJob()
  const running = conv.job?.status === 'running'

  // モデル一覧が後から届いたら、声が未選択なら先頭を既定にする（表示と状態のズレを防ぐ）
  useEffect(() => {
    if (!speaker && models.length) setSpeaker(models[0].speaker)
  }, [models])

  function persist(over: any = {}) {
    api.saveConvertSettings(w.song, {
      speaker, pitch, index_rate: indexRate, protect, volume_envelope: volEnv, ...over,
    }).catch(() => {})
  }
  // setter と保存をまとめる（最新値を over で渡す）
  const upd = (setter: any, key: string) => (v: any) => { setter(v); persist({ [key]: v }) }
  // ピッチは半音単位。-24〜+24 にクランプして保存。
  const setPitchVal = (v: number) => upd(setPitch, 'pitch')(Math.max(-24, Math.min(24, Math.round(v) || 0)))

  function convert() {
    if (!speaker) { alert('変換に使う声（モデル）がありません。先に「声データ」でColab学習をしてください。'); return }
    api.colabConvert(w.song, { speaker, pitch, index_rate: indexRate, protect, volume_envelope: volEnv })
      .then(({ job }) => conv.start(job, onDone))
      .catch((e: any) => alert(e.message))
  }

  return (
    <div className="bg-bg2 border border-line rounded-xl p-4">
      <div className="flex items-center gap-2 mb-2">
        <span className="text-sm font-medium flex-1 truncate">{w.song}</span>
        {w.vocal ? <Badge tone="good">vocal ✓</Badge> : <Badge tone="bad">vocalなし</Badge>}
        {w.inst ? <Badge tone="good">inst ✓</Badge> : <Badge tone="bad">instなし</Badge>}
        {w.converted ? <Badge tone="brand">変換済 ✓</Badge> : <Badge>未変換</Badge>}
        <button onClick={() => onDelete(w.song)} className="text-xs text-mute hover:text-bad ml-1">削除</button>
      </div>

      {w.vocal && (
        <div className="mb-2">
          <div className="text-[11px] text-mute mb-0.5">元ボーカル（変換前）</div>
          <Audio path={`cover_work/${w.song}/vocal.wav`} />
        </div>
      )}
      {w.converted && (
        <div className="mb-2">
          <div className="text-[11px] text-mute mb-0.5">変換後（あなたの声）</div>
          <Audio path={`cover_work/${w.song}/converted_vocal.wav`} v={w.converted_mtime} />
        </div>
      )}

      {w.vocal && (
        <>
          {/* よく変える2つは常に表示 */}
          <div className="flex items-center gap-3 text-xs flex-wrap mt-1 mb-2">
            <span className="text-mute">声</span>
            {models.length > 0 ? (
              <select value={speaker} onChange={(e) => upd(setSpeaker, 'speaker')(e.target.value)}
                className="bg-panel2 border border-line rounded-lg px-2 py-1.5 text-sub">
                {models.map((m: any) => <option key={m.speaker} value={m.speaker}>{m.speaker}</option>)}
              </select>
            ) : <span className="text-warn">モデルなし（要学習）</span>}
            <span className="text-mute ml-2">ピッチ</span>
            <div className="inline-flex items-center rounded-lg border border-line bg-panel2">
              <button onClick={() => setPitchVal(pitch - 1)}
                className="px-2.5 py-1.5 text-sub hover:text-ink hover:bg-line rounded-l-lg">−</button>
              <input
                type="number" value={pitch} min={-24} max={24} step={1}
                onChange={(e) => setPitchVal(Number(e.target.value))}
                className="w-12 bg-transparent text-center text-sub text-sm outline-none border-x border-line py-1.5 [appearance:textfield]"
              />
              <button onClick={() => setPitchVal(pitch + 1)}
                className="px-2.5 py-1.5 text-sub hover:text-ink hover:bg-line rounded-r-lg">＋</button>
            </div>
            <span className="text-[10px] text-mute">半音単位 / +12=男→女曲・-12=女→男曲</span>
            <button onClick={() => setOpen((o) => !o)} className="text-mute hover:text-ink ml-1">
              {open ? '詳細設定 ⌃' : '詳細設定 ⌄'}
            </button>
          </div>

          {open && (
            <div className="space-y-2 mb-3 rounded-lg bg-panel2/50 border border-line p-3">
              <Slider label="寄せ具合" value={indexRate} onChange={upd(setIndexRate, 'index_rate')}
                min={0} max={1} step={0.05} hint="高=学習した声に寄る / 低=原曲の歌い方が残る" />
              <Slider label="子音/息の保護" value={protect} onChange={upd(setProtect, 'protect')}
                min={0} max={0.5} step={0.05} hint="高いほどサ行/息が荒れにくい" />
              <Slider label="音量追従" value={volEnv} onChange={upd(setVolEnv, 'volume_envelope')}
                min={0} max={1} step={0.05} hint="高いほど原曲の音量の上下に従う" />
              <div className="text-[10px] text-mute pt-1">※ 音量追従は更新版ノートブックが必要（古いままだと無視されます）</div>
            </div>
          )}

          <div className="flex items-center gap-3">
            <Button onClick={convert} disabled={running || !speaker}>
              {running ? '変換中…' : w.converted ? '変換し直す' : '声に変換'}
            </Button>
            <label className="text-[11px] text-mute hover:text-ink cursor-pointer">
              手動で取り込む
              <input type="file" className="hidden" accept=".wav"
                onChange={(e) => { const f = e.target.files?.[0]; if (f) uploadConverted(w.song, f) }} />
            </label>
          </div>
          {/* 成功も失敗も表示し続ける（失敗が一瞬で消えないように） */}
          <JobBar job={conv.job} />
          {conv.job?.status === 'error' && (
            <div className="text-[11px] text-bad mt-1 leading-relaxed">
              変換に失敗しました。Colabが起動しているか（⚙️設定の接続テストが緑か）確認してください。
            </div>
          )}
        </>
      )}
    </div>
  )
}

export default function Cover() {
  const [sources, setSources] = useState<any[]>([])
  const [works, setWorks] = useState<any[]>([])
  const [outputs, setOutputs] = useState<any[]>([])
  const [uploading, setUploading] = useState(false)
  const sepJob = useJob()
  const [karaokeModel, setKaraokeModel] = useState('best')
  const [vocalGain, setVocalGain] = useState(0)
  const [busyMix, setBusyMix] = useState(false)
  const [models, setModels] = useState<any[]>([])

  async function reload() {
    setSources(await api.sources().catch(() => []))
    setWorks(await api.works().catch(() => []))
    setOutputs(await api.outputs().catch(() => []))
    setModels(await api.colabModels().catch(() => []))
  }
  useEffect(() => { reload() }, [])

  // カバー元の曲はユーザーが手持ちの音源をアップロードして用意する。
  async function uploadSource(f: File) {
    setUploading(true)
    try {
      await api.uploadSource(f)
      await reload()
    } catch (e: any) {
      alert(e.message)
    } finally {
      setUploading(false)
    }
  }
  function separate(file: string) {
    api.separate(file, karaokeModel).then(({ job }) => sepJob.start(job, () => reload()))
  }
  async function uploadConverted(song: string, f: File) {
    await api.uploadConverted(song, f)
    reload()
  }
  async function mix(song: string) {
    setBusyMix(true)
    try {
      await api.mix(song, 'converted_vocal.wav', vocalGain, 0)
      reload()
    } catch (e: any) { alert(e.message) } finally { setBusyMix(false) }
  }
  async function delWork(song: string) {
    if (!confirm(`「${song}」の作業ファイル（vocal/inst/変換）を全部消してやり直しますか？`)) return
    await api.delWork(song); reload()
  }
  async function delConverted(song: string) { await api.delConverted(song); reload() }
  async function delOutput(name: string) { await api.delOutput(name); reload() }

  return (
    <>
      <PageHeader title="カバー作成" desc="曲をアップロード → 分離 → (Colabで声変換) → ミックスして完成。" />

      {/* 1. 曲を用意（手持ちの音源をアップロード） */}
      <Card className="mb-5">
        <SectionTitle hint="手持ちの音源ファイル">① 曲をアップロード</SectionTitle>
        <div className="flex items-center gap-3 flex-wrap">
          <label className={`inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-sm font-medium transition cursor-pointer bg-panel2 text-ink hover:bg-line border border-line ${uploading ? 'opacity-40 pointer-events-none' : ''}`}>
            {uploading ? 'アップロード中…' : '音源ファイルを選ぶ'}
            <input
              type="file" className="hidden"
              accept="audio/*,.mp3,.wav,.m4a,.flac,.ogg,.opus,.aac,.webm"
              disabled={uploading}
              onChange={(e) => { const f = e.target.files?.[0]; if (f) uploadSource(f); e.currentTarget.value = '' }}
            />
          </label>
          <span className="text-[11px] text-mute leading-tight">
            mp3 / wav / m4a / flac など。カバーしたい曲を用意してアップロードしてください。
          </span>
        </div>
      </Card>

      {/* 2. 分離 */}
      <Card className="mb-5">
        <SectionTitle hint="vocal / inst に分ける">② 分離</SectionTitle>
        <div className="flex items-center gap-2 mb-3 text-xs">
          <span className="text-mute">ハモリ分離</span>
          <select
            value={karaokeModel}
            onChange={(e) => setKaraokeModel(e.target.value)}
            className="bg-bg2 border border-line rounded-lg px-2 py-1.5 text-sub"
          >
            <option value="best">最高精度 roformer（推奨・遅い）</option>
            <option value="balanced">標準 6_HP（バランス）</option>
            <option value="fast">高速 MDX（弱め・速い）</option>
            <option value="none">使わない（Demucsのみ）</option>
          </select>
          <span className="text-mute">
            メインの歌だけ残し、ハモリ/コーラスを別に分けます。roformerはCPUだと数分かかります。
          </span>
        </div>
        {sources.length === 0 && <Empty>cover_src に曲がありません。まず①でアップロード。</Empty>}
        <div className="space-y-2">
          {sources.map((s) => (
            <div key={s.name} className="flex items-center gap-3 bg-bg2 border border-line rounded-xl p-3">
              <span className="text-sm flex-1 truncate">{s.name}</span>
              <Button variant="ghost" onClick={() => separate(s.name)} disabled={sepJob.job?.status === 'running'}>
                分離する
              </Button>
            </div>
          ))}
        </div>
        <JobBar job={sepJob.job} />
      </Card>

      {/* 3. 声変換（Colabで自動・曲ごとに詳細設定） */}
      <Card className="mb-5">
        <SectionTitle hint="曲ごとに設定して変換">③ 声に変換</SectionTitle>
        {models.length === 0 && (
          <div className="text-xs text-warn mb-3">
            使える声（モデル）がありません。「声データ」でColab学習をすると、ここで選べるようになります。
          </div>
        )}
        {works.length === 0 && <Empty>分離済みの曲がありません。②で分離してください。</Empty>}
        <div className="space-y-3">
          {works.map((w) => (
            <ConvertRow
              key={w.song}
              w={w}
              models={models}
              onDone={reload}
              onDelete={delWork}
              uploadConverted={uploadConverted}
            />
          ))}
        </div>
      </Card>

      {/* 4. ミックス */}
      <Card className="mb-5">
        <SectionTitle hint="変換した声＋伴奏">④ ミックスして完成</SectionTitle>
        {works.filter((w) => w.converted && w.inst).length === 0 && (
          <Empty>変換済み(converted_vocal)＋伴奏が揃った曲がありません。</Empty>
        )}
        <div className="space-y-2">
          {works.filter((w) => w.converted && w.inst).map((w) => (
            <div key={w.song} className="flex items-center gap-3 bg-bg2 border border-line rounded-xl p-3">
              <span className="text-sm flex-1 truncate">{w.song}</span>
              <Button variant="cyan" onClick={() => mix(w.song)} disabled={busyMix}>ミックス</Button>
            </div>
          ))}
        </div>
        <div className="flex items-center gap-3 mt-3 text-xs text-mute">
          <span>ボーカル音量</span>
          <input type="range" min={-6} max={6} step={1} value={vocalGain} onChange={(e) => setVocalGain(Number(e.target.value))} className="accent-[var(--color-brand)]" />
          <span className="text-sub w-10">{vocalGain > 0 ? `+${vocalGain}` : vocalGain} dB</span>
        </div>
      </Card>

      {/* 完成カバー */}
      <Card>
        <SectionTitle hint={`${outputs.length}曲`}>🎉 完成したカバー</SectionTitle>
        {outputs.length === 0 && <Empty>まだありません</Empty>}
        <div className="space-y-2">
          {outputs.map((o) => (
            <div key={o.name} className="flex items-center gap-3 bg-bg2 border border-line rounded-xl p-3">
              <span className="text-sm flex-1 truncate">{o.name}</span>
              <Audio path={`cover_out/${o.name}`} v={o.mtime} />
              <button onClick={() => delOutput(o.name)} className="text-xs text-mute hover:text-bad shrink-0">削除</button>
            </div>
          ))}
        </div>
      </Card>
    </>
  )
}
