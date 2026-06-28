import { useEffect, useState } from 'react'
import { api } from '../lib/api'
import { PageHeader } from '../components/ui'

function CodeBlock({ code }: { code: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <div className="relative my-3 group">
      <pre className="bg-bg2 border border-line rounded-xl p-4 pr-20 text-xs overflow-x-auto text-brand2">
        <code>{code}</code>
      </pre>
      <button
        onClick={() => {
          navigator.clipboard.writeText(code)
          setCopied(true)
          setTimeout(() => setCopied(false), 1500)
        }}
        className="absolute top-2 right-2 text-[11px] px-2 py-1 rounded-lg bg-panel2 text-sub hover:text-ink border border-line"
      >
        {copied ? '✓ コピー済' : 'コピー'}
      </button>
    </div>
  )
}

// インライン装飾: `code` と **bold**
function inline(text: string) {
  const parts: any[] = []
  const re = /(`[^`]+`|\*\*[^*]+\*\*)/g
  let last = 0
  let m: RegExpExecArray | null
  let key = 0
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) parts.push(text.slice(last, m.index))
    const tok = m[0]
    if (tok.startsWith('`')) {
      parts.push(
        <code key={key++} className="px-1.5 py-0.5 rounded bg-bg2 border border-line text-brand2 text-[0.85em]">
          {tok.slice(1, -1)}
        </code>,
      )
    } else {
      parts.push(<strong key={key++} className="text-ink font-semibold">{tok.slice(2, -2)}</strong>)
    }
    last = m.index + tok.length
  }
  if (last < text.length) parts.push(text.slice(last))
  return parts
}

function splitRow(r: string): string[] {
  return r.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map((c) => c.trim())
}
const isSep = (cells: string[]) => cells.every((x) => /^:?-{2,}:?$/.test(x.replace(/\s/g, '')))

function Table({ rows }: { rows: string[] }) {
  const parsed = rows.map(splitRow)
  let header: string[] | null = null
  const body: string[][] = []
  parsed.forEach((c, idx) => {
    if (idx === 0) header = c
    else if (idx === 1 && isSep(c)) {
      /* 区切り行はスキップ */
    } else body.push(c)
  })
  return (
    <div className="my-4 overflow-x-auto rounded-xl border border-line">
      <table className="w-full text-sm border-collapse">
        {header && (
          <thead>
            <tr className="bg-panel2">
              {header.map((h, j) => (
                <th key={j} className="text-left text-ink font-semibold px-3 py-2 border-b border-line">
                  {inline(h)}
                </th>
              ))}
            </tr>
          </thead>
        )}
        <tbody>
          {body.map((r, ri) => (
            <tr key={ri} className="odd:bg-bg2/40">
              {r.map((c, ci) => (
                <td key={ci} className="px-3 py-2 text-sub align-top border-b border-line/40">
                  {inline(c)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function render(md: string) {
  const lines = md.split('\n')
  const out: any[] = []
  let i = 0
  let key = 0
  while (i < lines.length) {
    const l = lines[i]

    // コードブロック
    if (l.startsWith('```')) {
      const buf: string[] = []
      i++
      while (i < lines.length && !lines[i].startsWith('```')) {
        buf.push(lines[i])
        i++
      }
      out.push(<CodeBlock key={key++} code={buf.join('\n')} />)
      i++
      continue
    }

    // 表（| で始まる連続行をまとめる）
    if (l.trim().startsWith('|')) {
      const rows: string[] = []
      while (i < lines.length && lines[i].trim().startsWith('|')) {
        rows.push(lines[i])
        i++
      }
      out.push(<Table key={key++} rows={rows} />)
      continue
    }

    // 箇条書き（- ）
    if (l.trim().startsWith('- ')) {
      const items: string[] = []
      while (i < lines.length && lines[i].trim().startsWith('- ')) {
        items.push(lines[i].trim().slice(2))
        i++
      }
      out.push(
        <ul key={key++} className="list-disc pl-5 my-2 space-y-1">
          {items.map((it, j) => <li key={j} className="text-sm text-sub leading-relaxed">{inline(it)}</li>)}
        </ul>,
      )
      continue
    }

    // 番号付きリスト（1. ）
    if (/^\d+\.\s/.test(l.trim())) {
      const items: string[] = []
      while (i < lines.length && /^\d+\.\s/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s/, ''))
        i++
      }
      out.push(
        <ol key={key++} className="list-decimal pl-5 my-2 space-y-1">
          {items.map((it, j) => <li key={j} className="text-sm text-sub leading-relaxed">{inline(it)}</li>)}
        </ol>,
      )
      continue
    }

    // 見出し・引用・区切り・段落
    if (l.startsWith('# ')) out.push(<h1 key={key++} className="text-2xl font-bold mt-6 mb-2">{inline(l.slice(2))}</h1>)
    else if (l.startsWith('## ')) out.push(<h2 key={key++} className="text-lg font-bold mt-6 mb-2"><span className="text-gradient">{l.slice(3)}</span></h2>)
    else if (l.startsWith('### ')) out.push(<h3 key={key++} className="text-base font-semibold mt-4 mb-1 text-ink">{inline(l.slice(4))}</h3>)
    else if (l.trim() === '---') out.push(<hr key={key++} className="border-line my-5" />)
    else if (l.startsWith('> ')) out.push(<div key={key++} className="border-l-2 border-brand/50 pl-3 my-2 text-sm text-sub">{inline(l.slice(2))}</div>)
    else if (l.trim() === '') out.push(<div key={key++} className="h-1.5" />)
    else out.push(<p key={key++} className="text-sm text-sub leading-relaxed">{inline(l)}</p>)
    i++
  }
  return out
}

export default function Guide() {
  const [md, setMd] = useState('読み込み中…')
  useEffect(() => {
    api.guide().then(setMd).catch(() => setMd('# 手順を読み込めませんでした'))
  }, [])
  return (
    <>
      <PageHeader
        title="手順 (Colab)"
        desc="GPUが要る「学習」と「声変換」は無料Colabで。下に全手順をまとめています（値はコピーできます）。"
      />
      <a
        href="https://colab.research.google.com/github/iahispano/applio/blob/master/assets/Applio_NoUI.ipynb"
        target="_blank"
        rel="noreferrer"
        className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-brand text-white text-sm font-medium glow-brand hover:brightness-110 mb-5"
      >
        🚀 Applio_NoUI を Colab で開く
      </a>
      <div className="glass rounded-2xl p-6">{render(md)}</div>
    </>
  )
}
