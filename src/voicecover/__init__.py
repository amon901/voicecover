"""voicecover — AI歌声カバー アプリ（FastAPI）。

レイヤ構成:
  config         パス/定数（env で差し替え可能）
  audio/         純粋な音声処理（FastAPI非依存）: io / analyze / separation / clean / mixing
  services/      業務ロジック（音声処理＋保存をまとめる）: speakers / cover
  integrations/  外部連携: colab（学習・声変換のプロキシ）
  jobs/          長時間処理のジョブ実行
  api/           FastAPI ルータ
  main           アプリ生成・ルータ集約・フロント配信
"""
__version__ = "0.1.0"
