import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { PageHeader, Card, SectionTitle, Button, Badge, Input } from '../components/ui'

export default function Settings() {
  const [url, setUrl] = useState('')
  const [key, setKey] = useState('')
  const [hasKey, setHasKey] = useState(false)
  const [saved, setSaved] = useState(false)
  const [testing, setTesting] = useState(false)
  const [result, setResult] = useState<{ ok: boolean; msg: string } | null>(null)

  useEffect(() => {
    // 合言葉(api_key)はサーバーから返さない。設定済みか(has_api_key)だけ受け取る。
    api.colabGetConfig().then((c: any) => {
      setUrl(c.colab_url || '')
      setHasKey(!!c.has_api_key)
    }).catch(() => {})
  }, [])

  async function save() {
    const r = await api.colabSetConfig(url.trim(), key.trim())
    setHasKey(!!r?.has_api_key)
    setKey('')   // 入力欄には残さない（合言葉を画面に留めない）
    setSaved(true)
    setTimeout(() => setSaved(false), 2000)
  }

  async function test() {
    setTesting(true)
    setResult(null)
    try {
      await api.colabSetConfig(url.trim(), key.trim()) // テスト前に保存
      const h = await api.colabHealth()
      setResult({ ok: true, msg: `接続OK / GPU: ${h.gpu}` })
    } catch (e: any) {
      setResult({ ok: false, msg: e.message || '接続できませんでした' })
    } finally {
      setTesting(false)
    }
  }

  return (
    <>
      <PageHeader title="設定" desc="GPUが要る「学習」と「声変換」を動かす Colab サーバーとつなぎます。" />

      <Card className="mb-5">
        <SectionTitle hint="voicecover_colab.ipynb の②セルで表示された値">Colab連携</SectionTitle>

        <div className="space-y-4">
          <div>
            <label className="block text-xs text-mute mb-1.5">Colab サーバー URL</label>
            <Input
              value={url}
              onChange={(e: any) => setUrl(e.target.value)}
              placeholder="https://xxxx.ngrok-free.app"
            />
          </div>
          <div>
            <label className="block text-xs text-mute mb-1.5">合言葉 (api_key)</label>
            <Input
              type="password"
              value={key}
              onChange={(e: any) => setKey(e.target.value)}
              placeholder={hasKey ? '設定済み（変更する場合のみ入力）' : '② セルで決めた api_key（例 vc-1234）'}
            />
          </div>

          <div className="flex items-center gap-3">
            <Button onClick={test} disabled={testing || !url.trim()}>
              {testing ? '接続中…' : '接続テスト'}
            </Button>
            <Button variant="ghost" onClick={save} disabled={!url.trim()}>
              {saved ? '保存しました ✓' : '保存'}
            </Button>
            {result && (
              <span className="text-sm flex items-center gap-2">
                <Badge tone={result.ok ? 'good' : 'bad'}>{result.ok ? '成功' : '失敗'}</Badge>
                <span className={result.ok ? 'text-good' : 'text-bad'}>{result.msg}</span>
              </span>
            )}
          </div>
        </div>

        <div className="text-[11px] text-mute mt-5 leading-relaxed border-t border-line pt-4">
          つなぎ方：Colabで <code className="text-brand2">voicecover_colab.ipynb</code> を開き、「① Setup Applio」→「② APIサーバー」を実行 →
          表示された <span className="text-sub">URL</span> と <span className="text-sub">合言葉</span> をここに貼って「接続テスト」。
          GPU名が出れば準備OKです。Colabを起動するたびに②セルの実行は必要ですが、URL固定なら貼り直しは不要です。
        </div>
      </Card>
    </>
  )
}
