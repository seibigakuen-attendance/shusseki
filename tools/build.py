"""
拠点一覧（sites.csv）から、拠点ごとの入口ページを作る。

  sites.csv の1行 = 1拠点
    フォルダ名 : 英小文字・数字・ハイフン（例 shinjuku）。空欄の行はトップ（今の試し拠点）
    拠点名     : メモ用（画面には出ない。画面の拠点名は各拠点の「設定」シートから出る）
    提携校（アカウント） : その拠点のスプレッドシートを持つ出席用アカウント（メモ用。拠点一覧.md に出る）
    公開URL    : その拠点の Apps Script ウェブアプリの URL（…/exec）。空欄なら「準備中」としてページは作らない

  template/ の4画面に公開URLを入れて、フォルダ名/ に書き出す。
  sites.csv から消した拠点のフォルダは、このスクリプトが作ったもの（.generated の印あり）だけ消す。
  拠点一覧.md に、各拠点の入口ページURL（「設定」シートに入れるもの）と準備状況の表を書き出す。

  使い方: python3 tools/build.py   （GitHub に sites.csv を保存すると自動で動く）
"""
import csv
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / 'template'
PAGES = ['index.html', 'family.html', 'teacher.html', 'display.html']
MARK = '.generated'  # このスクリプトが作ったフォルダの印
RESERVED = {'template', 'tools', 'docs', 'assets'}
FOLDER_RE = re.compile(r'^[a-z0-9][a-z0-9-]{0,39}$')
EXEC_RE = re.compile(r'^https://script\.google\.com/macros/s/[A-Za-z0-9_-]{20,}/exec$')


def read_sites():
    errors, sites, seen_f, seen_u = [], [], {}, {}
    with open(ROOT / 'sites.csv', encoding='utf-8-sig', newline='') as fp:
        rows = list(csv.reader(fp))
    if not rows or [c.strip() for c in rows[0][:3]] != ['フォルダ名', '拠点名', '公開URL']:
        sys.exit('sites.csv の1行目は「フォルダ名,拠点名,公開URL」にしてください。')
    for n, row in enumerate(rows[1:], start=2):
        if not any(c.strip() for c in row):
            continue
        row = [c.strip() for c in row] + ['', '', '', '']
        folder, name, url, acct = row[0], row[1], row[2], row[3]
        where = f'{n}行目（{name or folder or "名前なし"}）'
        if folder and (not FOLDER_RE.match(folder) or folder in RESERVED):
            errors.append(f'{where}: フォルダ名「{folder}」は使えません。英小文字・数字・ハイフンで付けてください（例 shinjuku）。')
        if url and not EXEC_RE.match(url):
            errors.append(f'{where}: 公開URLが「https://script.google.com/macros/s/…/exec」の形ではありません。')
        if not folder and not url:
            errors.append(f'{where}: トップの行（フォルダ名が空欄）には公開URLが必要です。')
        if folder in seen_f:
            errors.append(f'{where}: フォルダ名「{folder or "（空欄＝トップ）"}」が {seen_f[folder]}行目と重なっています。')
        if url and url in seen_u:
            errors.append(f'{where}: 公開URLが {seen_u[url]}行目と同じです。拠点ごとに別のURLのはずです。')
        seen_f[folder], seen_u[url] = n, n
        sites.append((folder, name, url, acct))
    if errors:
        sys.exit('sites.csv に直すところがあります。\n' + '\n'.join(errors))
    return sites


def render(page, url, folder):
    text = (TEMPLATE / page).read_text(encoding='utf-8')
    for ph in ('__EXEC__', '__NS__'):
        if ph not in text:
            sys.exit(f'template/{page} に {ph} が見つかりません。')
    # 同じ github.io の中で拠点どうしの保存キーが混ざらないように、フォルダ名で分ける（トップは今のまま）
    return text.replace('__EXEC__', url).replace('__NS__', ':' + folder if folder else '')


def main():
    sites = read_sites()
    wanted = set()
    for folder, name, url, acct in sites:
        if not url:
            print(f'準備中: /{folder}/（{name}）')
            continue
        out = ROOT / folder if folder else ROOT
        out.mkdir(exist_ok=True)
        for page in PAGES:
            (out / page).write_text(render(page, url, folder), encoding='utf-8')
        shutil.copyfile(TEMPLATE / 'icon.png', out / 'icon.png')
        if folder:
            (out / MARK).write_text(name + '\n', encoding='utf-8')
            wanted.add(folder)
        print(f'作成: /{folder + "/" if folder else ""}（{name}）')
    for d in sorted(ROOT.iterdir()):
        if d.is_dir() and (d / MARK).exists() and d.name not in wanted:
            shutil.rmtree(d)
            print(f'削除: /{d.name}/（拠点一覧から消えたか、公開URLが空欄のため）')
    write_list(sites)


BASE = 'https://seibigakuen-attendance.github.io/shusseki/'


def write_list(sites):
    real = [s for s in sites if s[0]]  # トップ（試し拠点）は数えない
    ready = sum(1 for s in real if s[2])
    rows = ['# 拠点一覧（自動で作られます。直すときは sites.csv を直してください）', '',
            f'公開済み {ready} ／ 全 {len(real)} 拠点（このほかにトップの試し拠点）', '',
            '「入口ページURL」は、その拠点のスプレッドシートの「設定」シートの **入口ページURL** に、最後の `/` まで入れます。', '',
            '| 拠点名 | フォルダ名 | 提携校（アカウント） | 状態 | 入口ページURL |', '|---|---|---|---|---|']
    for folder, name, url, acct in sites:
        link = BASE + (folder + '/' if folder else '')
        rows.append(f'| {name} | {folder or "（トップ）"} | {acct or "－"} | {"公開中" if url else "準備中（公開URL未登録）"} | {link if url else "－"} |')
    (ROOT / '拠点一覧.md').write_text('\n'.join(rows) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
