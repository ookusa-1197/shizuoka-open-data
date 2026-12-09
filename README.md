# external-data

官公庁などが公開している統計データを、自動で取得・整形する置き場です。
公開データとそれを整形したもの以外は置きません。

## いま取得しているデータ

| データ | 取得元 | 更新 | 保存先 |
| --- | --- | --- | --- |
| 5歳階級別・町名別人口 | [静岡市](https://www.city.shizuoka.lg.jp/000_001587.html) | 3か月ごと | `data/raw/shizuoka_city/machi_5sai_年-月.xls` |
| 1歳階級別・区別人口 | 同上 | 3か月ごと | `data/raw/shizuoka_city/ku_1sai_年-月.xls` |
| 静岡県の市区町村別・年齢（各歳）別人口（静岡県年齢別人口推計、各年10月1日） | [統計センターしずおか](https://toukei.pref.shizuoka.jp/jinkoushugyouhan/data/02-040/60-28nenreibetu.html)（CC BY 2.1） | 年1回 | `data/raw/shizuoka_pref_age/` |
| 浜松市の町字別・年齢別人口（区ごと、各年10月1日） | [浜松市](https://www.city.hamamatsu.shizuoka.jp/gyousei/library/1_jinkou-setai/007_nenreibetsu.html) | 年2回（使うのは10月1日現在） | `data/raw/hamamatsu_city_age/年-10-01_区.xls(x)` |
| 静岡県公立高校の学校・学科ごとの募集定員・志願者数（志願状況（志願変更後）） | [静岡県教育委員会](https://www.pref.shizuoka.jp/kodomokyoiku/school/kyoiku/1003764/1003891/index.html) | 年1回（2月ごろ） | `data/raw/shizuoka_koukou/shigan_入学年度.pdf` |
| 国公立大学の学科別学生数・入学者数（大学基本情報 8-D、各年5月1日） | [大学改革支援・学位授与機構](https://portal.niad.ac.jp/ptrt/table.html) | 年1回 | `data/raw/niad_daigaku/8D_年.xlsx` |
| 市区町村別・男女5歳階級別の将来推計人口（2020～2050年、5年おき） | [国立社会保障・人口問題研究所](https://www.ipss.go.jp/pp-shicyoson/j/shicyoson23/t-page.asp) | 5年に1回程度 | `data/raw/ipss_suikei/suikei2023_shizuoka.xlsx` |
| 指定自動車教習所の免許の種類別・教習所別の運転免許取得者数 | [静岡県警察](https://www.pref.shizuoka.jp/police/shinse/menkyo/kyoshusho/jikosharitsu.html) | 年1回 | `data/raw/shizuoka_police/jikosharitsu.html` |

取得した時点・元のURL・取得日時は `data/raw/shizuoka_city/manifest.json` に記録されます。

## 整形済みのデータ（`data/processed/`）

| ファイル | 中身 |
| --- | --- |
| `shizuoka_machi_15-19.csv` | 町ごとの15～19歳人口と総人口（時点×町） |
| `shizuoka_machi_5sai.csv` | 町ごと・性別ごとの5歳階級別人口（時点×町×性別） |
| `shizuoka_ku_1sai.csv` | 区ごとの1歳刻み人口（時点×区×日本人/外国人×性別×年齢）。18歳人口などに使う |
| `shizuoka_population_check.csv` | 検算の結果（町の合計＝市の合計、町名別＝区別） |
| `population_18sai.csv` | 静岡市の18歳人口（各年9月末、住民基本台帳） |
| `pref_age_shichoson.csv` | 県内の市区町村別・年齢（各歳）別人口（各年10月1日、男女計）。市区町村名は郡名を付けない形（例：清水町、静岡市葵区） |
| `pref_age_check.csv` | 検算の結果（市町の合計＝県計、区の合計＝市） |
| `hamamatsu_machi_age.csv` | 浜松市の町字ごとの13～19歳（各歳）・15～19歳・総人口（各年10月1日）。2024年の区の再編をまたいで比べられるよう「現在の区」を付け、町名は最新の表記（ヶ→ケ、園→薗など）にそろえている。秘匿された町字は空欄で、秘匿グループの番号で合算先と対応する |
| `hamamatsu_machi_15-19.csv` | 上を入校分析アプリ用に、静岡市の `shizuoka_machi_15-19.csv` と同じ列の形にしたもの（区は現在の区） |
| `hamamatsu_age_check.csv` | 検算の結果（町字の合計＝地区、地区の合計＝区、区の合計＝市） |
| `shizuoka_koukou_teiin.csv` | 静岡県公立高校の学校・学科ごとの募集定員と志願者数（入学年度×課程×学校×学科）。全日制・定時制・単位制による定時制。特別選抜の表は学校の重複になるので含めない。併設型中高一貫校（沼津市立沼津・清水南・浜松西）は、募集定員に中等部からの入学予定者を含まないので、その人数を別の列に入れている（1学年の人数＝両方の合計） |
| `shizuoka_koukou_check.csv` | 検算の結果（学校・学科の合計＝表の合計行） |
| `niad_daigaku_shizuoka.csv` | 静岡県内にある国公立大学の学部ごとの学年別学生数・学生数・入学者数（年度×大学×キャンパスの市×学部、男女計）。キャンパスの市は元データの「所在地」から |
| `niad_daigaku_check.csv` | 検算の結果（学部の「計」の行＝学科の合計） |
| `ipss_suikei_shizuoka.csv` | 静岡県の市区町村ごとの5歳階級別の将来推計人口（男女計、2020年は国勢調査の実績）。政令市は市と区の両方（浜松市の区は2024年の再編前の7区） |
| `ipss_suikei_check.csv` | 検算の結果（年齢階級の合計＝総数、市町の合計＝県、区の合計＝市） |
| `shizuoka_police_kyoshusho.csv` | 教習所別の運転免許取得者数・事故人員・事故者率（免許の種類×年×教習所、暦年） |
| `police_futsu.csv` | 上のうち普通自動車免許の取得者数だけ（番号・教習所・年・取得者数） |
| `shizuoka_police_check.csv` | 検算の結果（教習所の合計＝表の合計行） |

県警の表で空欄のところ（その年の公表がない教習所）は、0ではなく空欄のままにしています。

- Excel やCSVを開くソフトでそのまま開けます（文字化けしない形式で保存しています）。
- 「時点」は `2025-09` のように「年-月」で、その月の末日時点の住民基本台帳人口です。
- 人数の少ない町は市が「×」で伏せ、近くの町に合算しています。伏せられた町は人口が空欄で、
  「秘匿グループ」の番号が同じ町に人数が含まれています。
- 2020年12月の女性10～14歳だけ、町の合計が市の合計より3人少なくなっています（元データのとおり）。

## 自動で動くタイミング

**毎月10日 午前9時17分ごろ**（日本時間）に自動で動きます（静岡市。県警は9時27分、静岡県は9時37分、浜松市は9時47分、県の高校の募集定員は9時57分、国公立大学の学生数は10時07分、将来推計人口は10時17分ごろ）。
市のデータは3か月ごと（3月末・6月末・9月末・12月末時点）の更新です。新しいデータがない月は、何も保存されません。
失敗したときは、GitHub に登録しているメールアドレスに GitHub から通知が届きます。

## 手で動かす方法

1. このリポジトリの GitHub 画面で、上の **「Actions」** タブを開く
2. 左の一覧から **「静岡市 人口データの取得」** または **「静岡県警 取得者数の取得」** を選ぶ
3. 右の **「Run workflow」** → 緑の **「Run workflow」** を押す
4. 数分で終わります。新しいデータがあれば `data/` に自動で保存されます

## 結果の見方

- 緑のチェック：成功
- 赤のバツ：失敗。押すと、どの手順で止まったか表示されます。
  よくある原因は「市のページの構成が変わった」ことです。その場合は Claude に直しを依頼してください。

## 安全のための仕組み

- `.gitignore` で、Excel・CSV・PDF などは原則この置き場に入らないようにしています（取得プログラムの保存先だけ例外）。
- 実行のたびに `scripts/check_no_private_data.py` が、非公開データや個人情報らしいファイルがないか点検し、見つかれば止まります。
