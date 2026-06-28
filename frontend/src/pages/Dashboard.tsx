import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { PageHeader, Card, SectionTitle } from '../components/ui'

function Stat({ label, value, unit }: any) {
  return (
    <div className="glass rounded-2xl p-5">
      <div className="text-xs text-mute mb-1">{label}</div>
      <div className="text-3xl font-bold">
        {value}
        <span className="text-sm text-sub ml-1">{unit}</span>
      </div>
    </div>
  )
}

const STEPS = [
  { n: 1, t: '声を準備', d: '自分や友達の歌声を話者ごとに集める', page: 'voices' },
  { n: 2, t: 'クリーン化', d: '伴奏を除いて声だけに（必要かは自動判定）', page: 'voices' },
  { n: 3, t: 'Colabで学習', d: '声モデルを作る（GPU）', page: 'guide' },
  { n: 4, t: '曲を分離', d: 'カバーしたい曲を vocal / inst に', page: 'cover' },
  { n: 5, t: 'Colabで変換', d: '原曲ボーカルを自分の声に', page: 'guide' },
  { n: 6, t: 'ミックス', d: '変換した声＋伴奏で完成', page: 'cover' },
]

function QuickLink({ onClick, icon, title, desc }: any) {
  return (
    <button onClick={onClick} className="glass rounded-2xl p-5 text-left hover:glow-brand transition">
      <div className="text-2xl mb-2">{icon}</div>
      <div className="font-semibold">{title}</div>
      <div className="text-xs text-sub mt-1 leading-relaxed">{desc}</div>
    </button>
  )
}

export default function Dashboard({ onNav }: any) {
  const [speakers, setSpeakers] = useState<any[]>([])
  const [outputs, setOutputs] = useState<any[]>([])
  useEffect(() => {
    api.speakers().then(setSpeakers).catch(() => {})
    api.outputs().then(setOutputs).catch(() => {})
  }, [])
  const totalMin = speakers.reduce((s, x) => s + (x.minutes || 0), 0)
  return (
    <>
      <PageHeader title="ダッシュボード" desc="自分の声で歌うAIカバーを作るワークスペース" />
      <div className="grid grid-cols-3 gap-4 mb-6">
        <Stat label="話者 (声)" value={speakers.length} unit="人" />
        <Stat label="学習データ合計" value={totalMin.toFixed(1)} unit="分" />
        <Stat label="完成カバー" value={outputs.length} unit="曲" />
      </div>

      <Card className="mb-6">
        <SectionTitle hint="クリックで各ページへ">全体の流れ</SectionTitle>
        <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
          {STEPS.map((s) => (
            <button
              key={s.n}
              onClick={() => onNav(s.page)}
              className="text-left glass rounded-xl p-4 hover:glow-brand transition"
            >
              <div className="flex items-center gap-2 mb-1.5">
                <span className="w-6 h-6 rounded-full bg-brand/20 text-brand text-xs flex items-center justify-center font-bold">
                  {s.n}
                </span>
                <span className="font-semibold text-sm">{s.t}</span>
              </div>
              <div className="text-xs text-sub leading-relaxed">{s.d}</div>
            </button>
          ))}
        </div>
      </Card>

      <div className="grid grid-cols-3 gap-4">
        <QuickLink onClick={() => onNav('voices')} icon="🎙️" title="声データ" desc="声の追加・クリーン化・話者管理" />
        <QuickLink onClick={() => onNav('cover')} icon="🎵" title="カバー作成" desc="曲のDL・分離・ミックス" />
        <QuickLink onClick={() => onNav('guide')} icon="📖" title="手順 (Colab)" desc="学習・変換のやり方" />
      </div>

      <p className="text-[11px] text-mute mt-6 leading-relaxed">
        ※ このアプリはローカル処理（声の準備・分離・ミックス）を担当します。GPUが要る「学習」と「声変換」は
        無料Colabで行います（手順ページ参照）。
      </p>
    </>
  )
}
