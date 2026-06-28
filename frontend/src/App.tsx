import { useState, useEffect } from 'react'
import Dashboard from './pages/Dashboard'
import Voices from './pages/Voices'
import Cover from './pages/Cover'
import Guide from './pages/Guide'
import Settings from './pages/Settings'
import YouTube from './pages/YouTube'

const NAV = [
  { id: 'dashboard', label: 'ダッシュボード', icon: '◎' },
  { id: 'voices', label: '声データ', icon: '🎙️' },
  { id: 'cover', label: 'カバー作成', icon: '🎵' },
  { id: 'guide', label: '手順 (Colab)', icon: '📖' },
  { id: 'settings', label: '設定', icon: '⚙️' },
]

// ナビに出さない隠しページ。URL直アクセス(#/youtube)でだけ開ける（個人利用専用）。
const HIDDEN_IDS = ['youtube']

const PAGE_IDS = [...NAV.map((n) => n.id), ...HIDDEN_IDS]

// URLのハッシュ（例: #/voices）から現在のページを取り出す。未知の値はダッシュボードに。
function pageFromHash(): string {
  const id = window.location.hash.replace(/^#\/?/, '')
  return PAGE_IDS.includes(id) ? id : 'dashboard'
}

export default function App() {
  // 初期値はURLのハッシュから決める → リロードしても同じページが開く
  const [page, setPage] = useState(pageFromHash)

  useEffect(() => {
    // 初回ロードでハッシュが無ければ、今のページをURLに反映しておく
    if (!window.location.hash) {
      window.history.replaceState(null, '', `#/${page}`)
    }
    // 戻る/進む やハッシュ変更に追従
    const onHashChange = () => setPage(pageFromHash())
    window.addEventListener('hashchange', onHashChange)
    return () => window.removeEventListener('hashchange', onHashChange)
  }, [])

  // ナビゲーションはURLのハッシュを書き換えるだけ。state は hashchange 経由で更新される。
  const navigate = (id: string) => {
    window.location.hash = `/${id}`
  }
  return (
    <div className="flex h-screen">
      {/* サイドバー */}
      <aside className="w-60 shrink-0 glass border-r border-line flex flex-col">
        <div className="px-5 py-6">
          <div className="flex items-center gap-2 text-lg font-extrabold tracking-tight">
            <span className="text-xl">🎤</span>
            <span className="text-gradient">VoiceCover</span>
          </div>
          <div className="text-[11px] text-mute mt-0.5 pl-7">Studio</div>
        </div>
        <nav className="flex-1 px-3 space-y-1">
          {NAV.map((n) => (
            <button
              key={n.id}
              onClick={() => navigate(n.id)}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm transition ${
                page === n.id
                  ? 'bg-brand/15 text-ink glow-brand'
                  : 'text-sub hover:bg-panel2 hover:text-ink'
              }`}
            >
              <span className="w-5 text-center">{n.icon}</span>
              {n.label}
            </button>
          ))}
        </nav>
        <div className="p-4 text-[11px] leading-relaxed text-mute border-t border-line">
          <span className="text-sub">ローカルで動く処理</span><br />
          声の準備・クリーン化・分離・ミックス<br />
          <span className="text-mute">学習/声変換は Colab（手順ページ参照）</span>
        </div>
      </aside>

      {/* メイン */}
      <main className="flex-1 overflow-y-auto">
        <div className="max-w-5xl mx-auto px-8 py-8 animate-fade">
          {page === 'dashboard' && <Dashboard onNav={navigate} />}
          {page === 'voices' && <Voices />}
          {page === 'cover' && <Cover />}
          {page === 'guide' && <Guide />}
          {page === 'settings' && <Settings />}
          {page === 'youtube' && <YouTube />}
        </div>
      </main>
    </div>
  )
}
