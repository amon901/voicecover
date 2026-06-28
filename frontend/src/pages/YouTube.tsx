import { useState } from 'react'
import { api } from '../lib/api'
import { PageHeader, Card, SectionTitle, Button, Input, JobBar, useJob } from '../components/ui'

// 隠しページ。ナビには出さず、URL直アクセス(#/youtube)でだけ開ける個人利用専用ツール。
// YouTube等から cover_src に曲を取り込む。通常のカバー作成は「①曲をアップロード」を使う。
export default function YouTube() {
  const [url, setUrl] = useState('')
  const [name, setName] = useState('')
  const dlJob = useJob()

  function download() {
    if (!url.trim()) return
    api.download(url.trim(), name.trim() || undefined)
      .then(({ job }) => dlJob.start(job, () => { setUrl(''); setName('') }))
      .catch((e: any) => alert(e.message))
  }

  return (
    <>
      <PageHeader
        title="YouTube取り込み（個人用・非公開）"
        desc="URLから曲を cover_src に取り込みます。通常のカバー作成ページには表示されません。"
      />
      <Card>
        <SectionTitle hint="YouTube等のURL">曲をダウンロード</SectionTitle>
        <div className="flex gap-2 flex-wrap">
          <Input value={url} onChange={(e: any) => setUrl(e.target.value)}
            placeholder="https://www.youtube.com/watch?v=..." className="!w-96 flex-1" />
          <Input value={name} onChange={(e: any) => setName(e.target.value)}
            placeholder="保存名(任意, 半角英数)" className="!w-52" />
          <Button onClick={download} disabled={dlJob.job?.status === 'running'}>ダウンロード</Button>
        </div>
        <JobBar job={dlJob.job} />

        <div className="text-[11px] text-warn mt-3 leading-relaxed">
          ⚠️ この機能は<b>あなた個人の利用</b>専用です。取り込んだ曲は権利の都合上、
          <b>公開・配布・収益化しないでください</b>。一般向けのカバー作成では
          「①曲をアップロード」（権利を持つ音源）を使ってください。
        </div>
        <div className="text-[11px] text-mute mt-2">
          取り込んだら <a className="text-brand underline" href="#/cover">カバー作成</a> の「② 分離」から続けられます。
        </div>
      </Card>
    </>
  )
}
