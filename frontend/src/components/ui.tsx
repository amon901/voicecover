import { useEffect, useRef, useState } from 'react'
import { api } from '../lib/api'

export function PageHeader({ title, desc }: { title: string; desc?: string }) {
  return (
    <div className="mb-6">
      <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
      {desc && <p className="text-sub text-sm mt-1.5">{desc}</p>}
    </div>
  )
}

export function Card({ children, className = '' }: any) {
  return <div className={`glass rounded-2xl p-5 ${className}`}>{children}</div>
}

export function SectionTitle({ children, hint }: any) {
  return (
    <div className="flex items-center justify-between mb-3">
      <h2 className="text-sm font-semibold text-sub uppercase tracking-wider">{children}</h2>
      {hint && <span className="text-[11px] text-mute">{hint}</span>}
    </div>
  )
}

export function Button({ children, onClick, variant = 'primary', disabled, className = '' }: any) {
  const base =
    'inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-sm font-medium transition disabled:opacity-40 disabled:cursor-not-allowed'
  const styles: any = {
    primary: 'bg-brand text-white hover:brightness-110 glow-brand',
    cyan: 'bg-brand2 text-black hover:brightness-110 glow-cyan',
    ghost: 'bg-panel2 text-ink hover:bg-line border border-line',
    danger: 'bg-bad/15 text-bad hover:bg-bad/25',
  }
  return (
    <button onClick={onClick} disabled={disabled} className={`${base} ${styles[variant]} ${className}`}>
      {children}
    </button>
  )
}

export function Badge({ children, tone = 'default' }: any) {
  const tones: any = {
    default: 'bg-panel2 text-sub',
    good: 'bg-good/15 text-good',
    warn: 'bg-warn/15 text-warn',
    bad: 'bg-bad/15 text-bad',
    brand: 'bg-brand/15 text-brand',
  }
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded-md text-[11px] font-medium ${tones[tone]}`}>
      {children}
    </span>
  )
}

export function Spinner() {
  return <span className="inline-block w-4 h-4 border-2 border-brand border-t-transparent rounded-full animate-spin" />
}

export function Input(props: any) {
  return (
    <input
      {...props}
      className={`w-full bg-bg2 border border-line rounded-xl px-3.5 py-2.5 text-sm text-ink placeholder:text-mute outline-none focus:border-brand transition ${props.className || ''}`}
    />
  )
}

export function Empty({ children }: any) {
  return <div className="text-sm text-mute py-8 text-center">{children}</div>
}

// 長時間ジョブをポーリングする hook
export function useJob() {
  const [job, setJob] = useState<any>(null)
  const timer = useRef<any>(null)
  function start(jid: string, onDone?: (r: any) => void, onError?: (e: string) => void) {
    setJob({ status: 'running', message: '開始しています…' })
    clearInterval(timer.current)
    timer.current = setInterval(async () => {
      try {
        const j = await api.job(jid)
        setJob(j)
        if (j.status === 'done' || j.status === 'error') {
          clearInterval(timer.current)
          if (j.status === 'done') onDone?.(j.result)
          else onError?.(j.error || 'エラー')
        }
      } catch {
        /* ポーリング失敗は無視して継続 */
      }
    }, 1000)
  }
  useEffect(() => () => clearInterval(timer.current), [])
  return { job, start, clear: () => setJob(null) }
}

export function JobBar({ job }: any) {
  if (!job) return null
  const tone =
    job.status === 'error' ? 'text-bad' : job.status === 'done' ? 'text-good' : 'text-brand2'
  return (
    <div className="mt-3 flex items-center gap-2.5 text-sm">
      {job.status === 'running' && <Spinner />}
      <span className={tone}>{job.message}</span>
    </div>
  )
}

export function Audio({ path, v }: { path: string; v?: number | string }) {
  // v(更新時刻など)を付けると、ファイル差し替え時に src が変わり最新が再生される。
  const src = api.audioUrl(path) + (v != null ? `&v=${v}` : '')
  return (
    <audio key={src} controls src={src} className="h-8 w-full max-w-xs">
      <track kind="captions" />
    </audio>
  )
}
