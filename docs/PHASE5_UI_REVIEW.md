# Phase 5 — 実機UIレビュー

- 翻訳DB: 397 件（訳文あり 395 件）
- 実機5ラン + 自動巡回（研究ラボ / マーケット / オプション / グラフィック / 統計）

## 状態の内訳

| 状態 | 件数 | 意味 |
|---|---:|---|
| PASS | 163 | 実機で描画を確認 |
| PASS_VIA_DUPLICATE | 38 | 同一英文の別IDが画面で確認済み（engine は最初のIDに集計するため別IDは加算されない） |
| DYNAMIC | 16 | 条件・乱数・進行依存（ジャックポット、保存中など） |
| NOT_REACHED | 54 | 研究ノードのカードはホバー時のみ描画。ツリーはキャンバスより広く、自動巡回では全ノードに到達できない |
| NOT_REACHABLE | 15 | 実セーブを壊さずには到達できない（アセンション、新規ゲーム確認、クラッシュ画面） |
| DEV_ONLY | 0 | 開発用。翻訳対象外 |
| UNOBSERVED | 109 | 今回の巡回では描画されなかった |

> UNOBSERVED は「翻訳失敗」ではない。研究ツリーは全73ノードのうち
> ホバーで触れた範囲しか描画されないため、未観測が残るのは仕様上避けられない。

## レイアウト検査（DOM実測）

| 画面 | テキストノード | はみ出し |
|---|---:|---:|
| options | 187 | 7 |
| graphics | 192 | 7 |
| stats | 241 | 7 |

### はみ出していた要素

- `1715050.3Q` — `<span>` 70x15
- `644083` — `<span>` 50x15
- `225751` — `<span>` 50x15
- `122529` — `<span>` 50x15
- `100894` — `<span>` 50x15
- `302995` — `<span>` 50x15
- `144184` — `<span>` 50x15
- `644514` — `<span>` 50x15
- `225797` — `<span>` 50x15
- `122432` — `<span>` 50x15
- `100990` — `<span>` 50x15
- `303067` — `<span>` 50x15
- `144248` — `<span>` 50x15
- `645051` — `<span>` 50x15
- `225847` — `<span>` 50x15
- `122295` — `<span>` 50x15
- `101138` — `<span>` 50x15
- `303174` — `<span>` 50x15
- `144331` — `<span>` 50x15

**いずれもゲーム本来の数値カウンタ**（パーティクル所持数）であり、
日本語化とは無関係の既存挙動。翻訳文によるはみ出しは検出されなかった。

## Phase 5 で修正した項目

| ID | 問題 | 修正 | 状態 |
|---|---|---|---|
| `research.*.description` (33件) | ゲームが英語を単語分割してから描画するため未翻訳 | `measureText` を誘導して日本語の行数どおりに改行させる CJK折り返しを実装 | FIXED |
| `extractor.upgrade_speed` | 「速度アップグレー」でボタン幅に収まらず切れる | 「速度アップ」に短縮（用語集に短縮形を明記） | FIXED |
| `trader.select_item` | 「アイテムを選 択」で不自然に折り返す | 「アイテム選択」に短縮 | FIXED |
| `ui.select_seller_item` | 同上 | 「売却アイテム選択」に短縮 | FIXED |
| `research.trader-overdrive-2.description` | 312px で 296px 超過 | CJK折り返しで2行に分割 | FIXED |
| 研究カードの残り期間 `4Y 8M` | 1文字リテラルのため置換不能 | 全文アンカーの正規表現ルールを追加 → `4年8ヶ月` | FIXED |
| CJK折り返しの禁則処理 | 行頭禁則の追い出しで 296.2px 超過 | 追い出しは上限内に収まる場合のみ実行 | FIXED |

## カテゴリ別 一覧

### ascension (10)

  NOT_REACHABLE=7  UNOBSERVED=3

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `ascension.ascend` | Ascend! | アセンド！ | NOT_REACHABLE |
| `ascension.choose_one` | Choose one | 1つ選択 | NOT_REACHABLE |
| `ascension.gamewinnium_is_mined` | GAMEWINNIUM IS MINED! | ゲームウィニウム採掘達成！ | NOT_REACHABLE |
| `ascension.industry_specialist` | Industry Specialist | 産業スペシャリスト | NOT_REACHABLE |
| `ascension.iron_man` | Iron Man | アイアンマン | NOT_REACHABLE |
| `ascension.merchant` | Merchant | 商人 | NOT_REACHABLE |
| `ascension.scientist` | Scientist | 科学者 | NOT_REACHABLE |
| `data.ascension.iron-man.name` | Iron Man | アイアンマン | UNOBSERVED |
| `data.ascension.merchant.name` | Merchant | 商人 | UNOBSERVED |
| `data.ascension.scientist.name` | Scientist | 科学者 | UNOBSERVED |

### canvas (11)

  DYNAMIC=1  PASS=4  UNOBSERVED=6

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `canvas.popup.crit` | crit | クリティカル | PASS |
| `canvas.popup.interest` | $ interest | $ 利息 | PASS |
| `canvas.popup.jammed` | jammed! | 詰まった！ | DYNAMIC |
| `canvas.research_duration` | (n)Y (n)M | (n)年(n)ヶ月 | PASS |
| `canvas.research_status.another_research_in_progress` | another research in progress | 他の研究が進行中 | UNOBSERVED |
| `canvas.research_status.click_to_enqueue_research` | click to enqueue research | クリックで研究を予約 | UNOBSERVED |
| `canvas.research_status.click_to_queue_research` | click to queue research | クリックで研究を予約 | UNOBSERVED |
| `canvas.research_status.click_to_start_research` | click to start research | クリックで研究開始 | UNOBSERVED |
| `canvas.research_status.not_enough_resources` | not enough resources | 資源不足 | UNOBSERVED |
| `canvas.research_status.researched` | Researched | 研究済み | PASS |
| `canvas.research_status.researching` | researching... | 研究中… | UNOBSERVED |

### error (4)

  NOT_REACHABLE=4

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `error.copy_error_code` | Copy Error Code | エラーコードをコピー | NOT_REACHABLE |
| `error.error_code` | Error code: | エラーコード： | NOT_REACHABLE |
| `error.reload` | Reload | 再読み込み | NOT_REACHABLE |
| `error.uh_oh_particul_encountered_a_critical_er` | Uh-oh, Particul encountered a critical error! | おっと、Particulで重大なエラーが発生しました！ | NOT_REACHABLE |

### extractor (8)

  PASS=4  PASS_VIA_DUPLICATE=1  UNOBSERVED=3

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `data.extractor.all_extractors_and_their.consDescription` | All Extractors and their upgrades cost x5 | すべての採掘機とそのアップグレードのコストが5倍 | UNOBSERVED |
| `data.extractor.extractors.name` | Extractors | 採掘機 | UNOBSERVED |
| `extractor.buy_extractor0_1` | buy extractor{0} ({1}) | 採掘機を購入{0}（{1}） | PASS |
| `extractor.buy_extractor_01_2` | buy extractor #{0}{1} ({2}) | 採掘機#{0}{1}購入（{2}） | PASS |
| `extractor.extractor` | Extractor | 採掘機 | PASS |
| `extractor.jammed` | Jammed! | 詰まった！ | UNOBSERVED |
| `extractor.upgrade_speed` | upgrade speed | 速度アップ | PASS |
| `extractor.upgrade_speed_2` | upgrade speed | 速度アップ | PASS_VIA_DUPLICATE |

### gambling (23)

  DYNAMIC=4  PASS=8  PASS_VIA_DUPLICATE=6  UNOBSERVED=5

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `data.gambling.gambler.name` | Gambler | ギャンブラー | PASS |
| `data.gambling.industry-specialist.prosDescription` | Start with 3 additional extractors mining 10 particles per s | 採掘機3台（毎秒10パーティクル採掘）、採掘機効率、採掘機オーバードライブを取得した状態で開始。採掘機枠は最大13。 | UNOBSERVED |
| `gambling.0_spins_per_year` | {0} spins per year | {0}回/年スピン | UNOBSERVED |
| `gambling.all_boots_re_spin` | ALL BOOTS... RE-SPIN! | 全部ブーツ…再スピン！ | DYNAMIC |
| `gambling.all_boots_re_spin_2` | ALL BOOTS... RE-SPIN! | 全部ブーツ…再スピン！ | DYNAMIC |
| `gambling.gambler` | Gambler | ギャンブラー | PASS_VIA_DUPLICATE |
| `gambling.gambler_2` | Gambler | ギャンブラー | PASS_VIA_DUPLICATE |
| `gambling.jackpot` | JACKPOT! | ジャックポット！ | DYNAMIC |
| `gambling.jackpot_2` | JACKPOT! | ジャックポット！ | DYNAMIC |
| `gambling.price_wheel` | Price Wheel | プライスホイール | PASS_VIA_DUPLICATE |
| `gambling.re_spin_0` | Re-spin! ({0}) | 再スピン！（{0}） | PASS |
| `gambling.re_spin_0_2` | Re-spin! ({0}) | 再スピン！（{0}） | PASS_VIA_DUPLICATE |
| `gambling.select_max_spins_per_year` | Select Max Spins per year | 年間スピン上限を選択 | UNOBSERVED |
| `gambling.slot` | Slot | スロット | PASS |
| `gambling.slot_machine` | Slot Machine | スロットマシン | PASS_VIA_DUPLICATE |
| `gambling.slot_spins` | Slot Spins –  | スロットスピン –  | UNOBSERVED |
| `gambling.spin_0` | Spin! ({0}) | スピン！（{0}） | PASS |
| `gambling.spin_0_2` | Spin! ({0}) | スピン！（{0}） | PASS_VIA_DUPLICATE |
| `gambling.spins_0` | Spins {0} | スピン：{0} | PASS |
| `gambling.total_slot_spins` | Total Slot Spins –  | 累計スロットスピン –  | PASS |
| `gambling.total_wheel_rolls` | Total Wheel Rolls –  | 累計ホイールロール –  | PASS |
| `gambling.wheel` | Wheel | ホイール | PASS |
| `gambling.wheel_rolls` | Wheel Rolls –  | ホイールロール –  | UNOBSERVED |

### hud (12)

  PASS=12

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `date.month.01` | Jan | 1月 | PASS |
| `date.month.02` | Feb | 2月 | PASS |
| `date.month.03` | Mar | 3月 | PASS |
| `date.month.04` | Apr | 4月 | PASS |
| `date.month.05` | May | 5月 | PASS |
| `date.month.06` | Jun | 6月 | PASS |
| `date.month.07` | Jul | 7月 | PASS |
| `date.month.08` | Aug | 8月 | PASS |
| `date.month.09` | Sep | 9月 | PASS |
| `date.month.10` | Oct | 10月 | PASS |
| `date.month.11` | Nov | 11月 | PASS |
| `date.month.12` | Dec | 12月 | PASS |

### marketplace (18)

  DYNAMIC=1  PASS=5  PASS_VIA_DUPLICATE=1  UNOBSERVED=11

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `data.marketplace.all_base_base_prices_for.consDescription` | All base base prices for particles -50% | すべてのパーティクルの基本価格が-50% | UNOBSERVED |
| `data.marketplace.gambler.prosDescription` | Start with 100000$ and Slot Machine, Price Wheel, Market Neg | 100000$、スロットマシン、プライスホイール、価格交渉、ロイヤリティ制度を取得した状態で開始。スロットマシンのスピン | UNOBSERVED |
| `data.marketplace.iron-man.consDescription` | All Marketplace rates x100 | すべてのマーケットレートが100倍 | UNOBSERVED |
| `data.marketplace.merchant.prosDescription` | Start with two traders selling twice per second, Term Deposi | トレーダー2人（毎秒2回売却）、定期預金、トレーダーオーバードライブ、採掘機効率、マウスドリルIVを取得した状態で開始。 | UNOBSERVED |
| `data.marketplace.traders.name` | Traders | トレーダー | UNOBSERVED |
| `marketplace.hire_trader_0` | hire trader ({0}) | トレーダーを雇用（{0}） | UNOBSERVED |
| `marketplace.hire_trader_0_1` | hire trader {0} ({1}) | トレーダーを雇用{0}（{1}） | UNOBSERVED |
| `marketplace.market_negotiations` | Market Negotiations –  | 価格交渉 –  | UNOBSERVED |
| `marketplace.marketplace` | Marketplace | マーケット | PASS |
| `marketplace.marketplace_2` | Marketplace | マーケット | PASS_VIA_DUPLICATE |
| `marketplace.negotiate_0_prices1234` | Negotiate {0} prices{1}({2}){3}{4} | {0}の価格を交渉{1}（{2}）{3}{4} | UNOBSERVED |
| `marketplace.negotiatiating_prices` | Negotiatiating prices... | 価格交渉中… | DYNAMIC |
| `marketplace.negotiation_price` | negotiation price | 交渉価格 | UNOBSERVED |
| `marketplace.rates` | rates | レート | UNOBSERVED |
| `marketplace.select_resource_to_negotiate_prices` | Select resource to negotiate prices | 価格交渉する資源を選択 | PASS |
| `marketplace.total_market_negotiations` | Total Market Negotiations –  | 累計価格交渉 –  | PASS |
| `marketplace.trade` | TRADE | 取引 | PASS |
| `marketplace.trader` | Trader | トレーダー | PASS |

### menu (16)

  NOT_REACHABLE=4  PASS=6  PASS_VIA_DUPLICATE=6

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `menu.are_you_sure_you_want_to_start_a_new_gam` | Are you sure you want to start a new game? | 新しいゲームを開始しますか？ | NOT_REACHABLE |
| `menu.close` | Close | 閉じる | PASS |
| `menu.close_2` | close | 閉じる | PASS |
| `menu.close_3` | close | 閉じる | PASS_VIA_DUPLICATE |
| `menu.close_4` | close | 閉じる | PASS_VIA_DUPLICATE |
| `menu.close_5` | Close | 閉じる | PASS_VIA_DUPLICATE |
| `menu.close_6` | Close | 閉じる | PASS_VIA_DUPLICATE |
| `menu.continue` | Continue | 続ける | PASS_VIA_DUPLICATE |
| `menu.continue_2` | Continue | 続ける | PASS |
| `menu.exit` | Exit | 終了 | PASS |
| `menu.new_game` | New Game | 新しいゲーム | PASS_VIA_DUPLICATE |
| `menu.new_game_2` | New Game | 新しいゲーム | PASS |
| `menu.no` | No | いいえ | NOT_REACHABLE |
| `menu.no_runs_recorded_yet` | No runs recorded yet | 記録されたプレイはまだありません | NOT_REACHABLE |
| `menu.save_game` | Save Game | ゲームを保存 | PASS |
| `menu.yes` | Yes | はい | NOT_REACHABLE |

### particle (21)

  DYNAMIC=1  PASS=4  UNOBSERVED=16

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `data.particle.all_base_chances_for_par.consDescription` | All base chances for particles drop +50% | すべてのパーティクルの基本ドロップ率が+50% | UNOBSERVED |
| `data.particle.chance_upgrade_roll.title` | Chance upgrade roll | ドロップ率アップグレードロール | UNOBSERVED |
| `data.particle.iron-man.prosDescription` | Remove Sand from the game. Iron becomes the base particle wi | 砂をゲームから削除。鉄が基本パーティクルとなり、ドロップ率は1/1。鉄の基本価格が+200% | UNOBSERVED |
| `particle.all_chances_are_maxxed` | All chances are maxxed! | すべてのドロップ率が最大です！ | DYNAMIC |
| `particle.chance` | Chance+ | ドロップ率+ | UNOBSERVED |
| `particle.chance_2` | chance+ | ドロップ率+ | PASS |
| `particle.copium` | copium | コーピウム | UNOBSERVED |
| `particle.copper` | copper | 銅 | UNOBSERVED |
| `particle.diamond` | diamond | ダイヤモンド | UNOBSERVED |
| `particle.emerald` | emerald | エメラルド | UNOBSERVED |
| `particle.gamewinnium` | gamewinnium | ゲームウィニウム | UNOBSERVED |
| `particle.gold` | gold | 金 | UNOBSERVED |
| `particle.hopium` | hopium | ホーピウム | PASS |
| `particle.iron` | iron | 鉄 | UNOBSERVED |
| `particle.ruby` | ruby | ルビー | UNOBSERVED |
| `particle.sand` | sand | 砂 | PASS |
| `particle.sapphire` | sapphire | サファイア | UNOBSERVED |
| `particle.select_resource_to_increase_chance` | Select Resource to increase chance | ドロップ率を上げる資源を選択 | UNOBSERVED |
| `particle.silver` | silver | 銀 | UNOBSERVED |
| `particle.use_0_1to_increase_2_chance_by_3` | Use {0} {1}To increase {2} chance by {3} | {0} {1}を使用して{2}のドロップ率を+{3} | UNOBSERVED |
| `particle.warning_if_you_have_already_started_the` | Warning! If you have already started the simulation on a big | 警告！大きい画面でシミュレーションを開始済みの場合、小さい画面に移すとパーティクルが失われる可能性があります。 | PASS |

### research (13)

  DYNAMIC=1  PASS=3  PASS_VIA_DUPLICATE=1  UNOBSERVED=8

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `data.research.research.name` | Research | 研究 | UNOBSERVED |
| `data.research.scientist.prosDescription` | Start with Lab Equipment III, Research Queue and Parallel Re | 実験設備III、研究キュー、並列研究を取得した状態で開始。すべての研究コストが-50% | UNOBSERVED |
| `research.0_1_available` | {0} {1} available | {0} {1} 所持 | PASS |
| `research.0_1_available_2` | {0} {1} available | {0} {1} 所持 | PASS_VIA_DUPLICATE |
| `research.boost` | Boost | ブースト | UNOBSERVED |
| `research.boost_2` | BOOST | ブースト | UNOBSERVED |
| `research.boost_3` | boost | ブースト | PASS |
| `research.no_research_in_progress` | No research in progress | 進行中の研究はありません | DYNAMIC |
| `research.queue` | queue | 予約 | UNOBSERVED |
| `research.research_by` |  research by  | の研究を加速 + | UNOBSERVED |
| `research.research_lab` | Research Lab | 研究ラボ | PASS |
| `research.select_what_to_boost` | Select what to boost | ブーストする対象を選択 | UNOBSERVED |
| `research.to_boost` | to boost  | を使用して | UNOBSERVED |

### research_description (73)

  NOT_REACHED=26  PASS=39  PASS_VIA_DUPLICATE=8

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `research.better-rolls-1.description` | Improves the Slot Machine spins and Price Wheel rolls slight | スロットマシンのスピンとプライスホイールのロールが少し改善 | PASS |
| `research.better-rolls-2.description` | Improves the Slot Machine spins and Price Wheel rolls signif | スロットマシンのスピンとプライスホイールのロールがかなり改善 | PASS |
| `research.better-rolls-3.description` | Improves the Slot Machine spins and Price Wheel rolls substa | スロットマシンのスピンとプライスホイールのロールが大幅に改善 | PASS |
| `research.better-rolls-4.description` | Greatly improves the Slot Machine spins and Price Wheel roll | スロットマシンのスピンとプライスホイールのロールが非常に大きく改善 | NOT_REACHED |
| `research.better-rolls-5.description` | Dramatically improves the Slot Machine spins and Price Wheel | スロットマシンのスピンとプライスホイールのロールが劇的に改善 | NOT_REACHED |
| `research.extra-clicker-slot-1.description` | Allows buying a second extractor! | 2台目の採掘機を購入可能！ | PASS |
| `research.extra-clicker-slot-2.description` | Allows buying a third extractor! | 3台目の採掘機を購入可能！ | NOT_REACHED |
| `research.extra-clicker-slot-3.description` | Allows buying a fourth and fifth extractor! | 4台目と5台目の採掘機を購入可能！ | NOT_REACHED |
| `research.extra-clicker-slot-4.description` | Allows buying a sixth and seventh extractor! | 6台目と7台目の採掘機を購入可能！ | NOT_REACHED |
| `research.extra-clicker-slot-5.description` | Unlocks three extra extractor slots, up to 10! | 採掘機枠を3つ追加、最大10枠に！ | NOT_REACHED |
| `research.extra-seller-slot-1.description` | Allows hiring a second trader! | 2人目のトレーダーを雇用可能！ | PASS |
| `research.extra-seller-slot-2.description` | Allows hiring a third trader! | 3人目のトレーダーを雇用可能！ | PASS |
| `research.extra-seller-slot-3.description` | Allows hiring a fourth and fifth trader! | 4人目と5人目のトレーダーを雇用可能！ | NOT_REACHED |
| `research.extra-seller-slot-4.description` | Allows hiring a sixth and seventh trader! | 6人目と7人目のトレーダーを雇用可能！ | NOT_REACHED |
| `research.extra-seller-slot-5.description` | Unlocks three extra trader slots, up to 10! | トレーダー枠を3つ追加、最大10枠に！ | NOT_REACHED |
| `research.extra-slots-1.description` | Adds another column to the Slot Machine | スロットマシンに列を1つ追加 | PASS |
| `research.extra-slots-2.description` | Adds one more column to the Slot Machine | スロットマシンにさらに列を1つ追加 | NOT_REACHED |
| `research.extra-slots-3.description` | Adds yet another column to the Slot Machine | スロットマシンにもう1つ列を追加 | NOT_REACHED |
| `research.extractor-efficiency-1.description` | Increases Extractor speed | 採掘機の速度が上昇 | PASS |
| `research.extractor-efficiency-2.description` | Increases Extractor speed | 採掘機の速度が上昇 | PASS_VIA_DUPLICATE |
| `research.extractor-efficiency-3.description` | Increases Extractor speed | 採掘機の速度が上昇 | PASS_VIA_DUPLICATE |
| `research.extractor-efficiency-4.description` | Increases Extractor speed | 採掘機の速度が上昇 | PASS_VIA_DUPLICATE |
| `research.extractor-efficiency-5.description` | Increases Extractor speed | 採掘機の速度が上昇 | PASS_VIA_DUPLICATE |
| `research.extractor-overdrive-1.description` | Gives the extractor a small chance to mine two particles at  | 採掘機が低確率でパーティクルを2個同時に採掘。ただし、より低い確率で0.5秒間詰まる | PASS |
| `research.extractor-overdrive-2.description` | Gives extractor a small chance to mine two particles at the  | 採掘機が低確率でパーティクルを2個同時に採掘。ただし、より低い確率で0.5秒間詰まる | PASS |
| `research.extractor-overdrive-3.description` | Gives extractor a small chance to mine two particles at the  | 採掘機が低確率でパーティクルを2個同時に採掘。ただし、より低い確率で0.5秒間詰まる | PASS_VIA_DUPLICATE |
| `research.gamewinnium.description` | Unlocks the Gamewinnium, the final particle which wins the g | ゲームウィニウムが解禁。ドロップするとゲームクリアとなる最終パーティクル。コーピウムでこの研究を加速でき、ホーピウムでド | NOT_REACHED |
| `research.gemstone-mastery-1.description` | Improves the base drop chance of all gemstones by 15% | すべての宝石の基本ドロップ率が15%上昇 | NOT_REACHED |
| `research.gemstone-mastery-2.description` | Improves the base drop chance of all gemstones by 25% | すべての宝石の基本ドロップ率が25%上昇 | NOT_REACHED |
| `research.gemstone-mastery-3.description` | Improves the base drop chance of all gemstones by 50% | すべての宝石の基本ドロップ率が50%上昇 | NOT_REACHED |
| `research.hope-cope-technology.description` | Unlocks two special particles: hopium and copium | 特殊パーティクル2種（ホーピウムとコーピウム）が解禁 | NOT_REACHED |
| `research.interest-1.description` | Earn 1% interest on your balance at the end of each year | 毎年末に残高の1%を利息として獲得 | PASS |
| `research.interest-2.description` | Earn 3% interest on your balance at the end of each year | 毎年末に残高の3%を利息として獲得 | PASS |
| `research.interest-3.description` | Earn 5% interest on your balance at the end of each year | 毎年末に残高の5%を利息として獲得 | PASS |
| `research.loyalty-program-2.description` | Reduces the cost of the Slot Machine spin and Price Wheel ro | 毎年、スロットマシンのスピンとプライスホイールのロールのコストが2段階下がる | NOT_REACHED |
| `research.loyalty-program-3.description` | Reduces the cost of the Slot Machine spin and Price Wheel to | 毎年、スロットマシンのスピンとプライスホイールのロールのコストが基本価格に戻る | PASS |
| `research.loyalty-program.description` | Reduces the cost of the Slot Machine spin and Price Wheel ro | 毎年、スロットマシンのスピンとプライスホイールのロールのコストが1段階下がる | NOT_REACHED |
| `research.lubricant-1.description` | Reduces the jam chance by a third | 詰まる確率が3分の1減少 | NOT_REACHED |
| `research.lubricant-2.description` | Reduces the jam chance by two thirds | 詰まる確率が3分の2減少 | NOT_REACHED |
| `research.lubricant-3.description` | Eliminates Extractor jamming problems! | 採掘機の詰まりが完全になくなる！ | NOT_REACHED |
| `research.market-negotiation.description` | Adds the ability to negotiate marketplace rates | マーケットのレートを交渉できるようになる | PASS |
| `research.marketplace.description` | Unlocks exchanging common resources for rarer ones. Fair rat | 一般資源を希少資源と交換可能に。レートは公正！ | PASS |
| `research.mouse-drill-speed-1.description` | Increases Mouse Drill speed | マウスドリルの速度が上昇 | PASS |
| `research.mouse-drill-speed-2.description` | Increases Mouse Drill speed | マウスドリルの速度が上昇 | PASS_VIA_DUPLICATE |
| `research.mouse-drill-speed-3.description` | Increases Mouse Drill speed | マウスドリルの速度が上昇 | PASS_VIA_DUPLICATE |
| `research.mouse-drill-speed-4.description` | Increases Mouse Drill speed | マウスドリルの速度が上昇 | PASS_VIA_DUPLICATE |
| `research.mouse-drill.description` | Lets you hold the mouse button to spawn new particles | マウスボタンを押し続けてパーティクルを生成できる | PASS |
| `research.negotiation-mastery-1.description` | Improves your negotiation skills a bit | 交渉スキルが少し向上 | PASS |
| `research.negotiation-mastery-2.description` | Improves your negotiation skills considerably | 交渉スキルがかなり向上 | PASS |
| `research.negotiation-mastery-3.description` | Improves your negotiation skills greatly | 交渉スキルが大きく向上 | PASS |
| `research.negotiation-mastery-4.description` | Improves your negotiation skills tremendously | 交渉スキルが飛躍的に向上 | PASS |
| `research.negotiation-mastery-5.description` | Makes you a master negotiator | 交渉の達人になる | NOT_REACHED |
| `research.parallel-research.description` | Allows running 2 researches in parallel at 75% speed | 2つの研究を75%の速度で並行実行できる | PASS |
| `research.particul.description` | Shows all particles, their drop chances, and their prices | 全パーティクルのドロップ率と価格を表示 | PASS |
| `research.price-wheel.description` | Enables spinning the price wheel to raise prices for resourc | プライスホイールをロールして資源の価格を上げられる | PASS |
| `research.professional-gambler-1.description` | Automatically spins the Slot Machine and Price Wheel once pe | スロットマシンとプライスホイールを年1回自動で回す | NOT_REACHED |
| `research.professional-gambler-2.description` | Automatically spins the Slot Machine and Price Wheel twice p | スロットマシンとプライスホイールを年2回自動で回す | NOT_REACHED |
| `research.professional-gambler-3.description` | Automatically spins the Slot Machine and Price Wheel when yo | 資金が十分あるとき、スロットマシンとプライスホイールを自動で回す | PASS |
| `research.research-queue.description` | Allows you to queue research | 研究を予約できるようになる | PASS |
| `research.research-speed-1.description` | Speeds up research time by 25% | 研究速度が25%上昇 | PASS |
| … | 他 13 件 | | |

### research_name (72)

  NOT_REACHED=28  PASS=44

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `research.better-rolls-1.name` | Better Rolls | ロール強化 | PASS |
| `research.better-rolls-2.name` | Better Rolls II | ロール強化II | PASS |
| `research.better-rolls-3.name` | Better Rolls III | ロール強化III | PASS |
| `research.better-rolls-4.name` | Better Rolls IV | ロール強化IV | NOT_REACHED |
| `research.better-rolls-5.name` | Better Rolls V | ロール強化V | NOT_REACHED |
| `research.extra-clicker-slot-1.name` | Extra Extractor Slot | 採掘機枠追加 | PASS |
| `research.extra-clicker-slot-2.name` | Extra Extractor Slot II | 採掘機枠追加II | NOT_REACHED |
| `research.extra-clicker-slot-3.name` | Extra Extractor Slots III | 採掘機枠追加III | NOT_REACHED |
| `research.extra-clicker-slot-4.name` | Extra Extractor Slots IV | 採掘機枠追加IV | NOT_REACHED |
| `research.extra-clicker-slot-5.name` | Extra Extractor Slots V | 採掘機枠追加V | NOT_REACHED |
| `research.extra-seller-slot-1.name` | Extra Trader Spot | トレーダー枠追加 | PASS |
| `research.extra-seller-slot-2.name` | Extra Trader Spot II | トレーダー枠追加II | PASS |
| `research.extra-seller-slot-3.name` | Extra Trader Spots III | トレーダー枠追加III | NOT_REACHED |
| `research.extra-seller-slot-4.name` | Extra Trader Spots IV | トレーダー枠追加IV | NOT_REACHED |
| `research.extra-seller-slot-5.name` | Extra Trader Spots V | トレーダー枠追加V | NOT_REACHED |
| `research.extra-slots-1.name` | Extra Slot Column | スロット列追加 | PASS |
| `research.extra-slots-2.name` | Extra Slot Column II | スロット列追加II | NOT_REACHED |
| `research.extra-slots-3.name` | Extra Slot Column III | スロット列追加III | NOT_REACHED |
| `research.extractor-efficiency-1.name` | Extractor Efficiency | 採掘機効率 | PASS |
| `research.extractor-efficiency-2.name` | Extractor Efficiency II | 採掘機効率II | PASS |
| `research.extractor-efficiency-3.name` | Extractor Efficiency III | 採掘機効率III | NOT_REACHED |
| `research.extractor-efficiency-4.name` | Extractor Efficiency IV | 採掘機効率IV | NOT_REACHED |
| `research.extractor-efficiency-5.name` | Extractor Efficiency V | 採掘機効率V | NOT_REACHED |
| `research.extractor-overdrive-1.name` | Extractor Overdrive | 採掘機オーバードライブ | PASS |
| `research.extractor-overdrive-2.name` | Extractor Overdrive II | 採掘機オーバードライブII | PASS |
| `research.extractor-overdrive-3.name` | Extractor Overdrive III | 採掘機オーバードライブIII | PASS |
| `research.gamewinnium.name` | The Gamewinnium | ゲームウィニウム | PASS |
| `research.gemstone-mastery-1.name` | Gemstone Mastery | 宝石熟練 | NOT_REACHED |
| `research.gemstone-mastery-2.name` | Gemstone Mastery II | 宝石熟練II | NOT_REACHED |
| `research.gemstone-mastery-3.name` | Gemstone Mastery III | 宝石熟練III | NOT_REACHED |
| `research.hope-cope-technology.name` | Hope/Cope Technology | ホープ/コープ技術 | NOT_REACHED |
| `research.interest-1.name` | Term Deposit | 定期預金 | PASS |
| `research.interest-2.name` | Investment Strategy | 投資戦略 | PASS |
| `research.interest-3.name` | Hedge Fund | ヘッジファンド | PASS |
| `research.loyalty-program-2.name` | Loyalty Program II | ロイヤリティ制度II | PASS |
| `research.loyalty-program-3.name` | Loyalty Program III | ロイヤリティ制度III | PASS |
| `research.loyalty-program.name` | Loyalty Program | ロイヤリティ制度 | PASS |
| `research.lubricant-1.name` | Lubricants | 潤滑剤 | NOT_REACHED |
| `research.lubricant-2.name` | Lubricants II | 潤滑剤II | NOT_REACHED |
| `research.lubricant-3.name` | Lubricants III | 潤滑剤III | NOT_REACHED |
| `research.market-negotiation.name` | Market Negotiation | 価格交渉 | PASS |
| `research.marketplace.name` | The Marketplace | マーケット | PASS |
| `research.mouse-drill-speed-1.name` | Mouse Drill Speed I | マウスドリル速度I | PASS |
| `research.mouse-drill-speed-2.name` | Mouse Drill Speed II | マウスドリル速度II | PASS |
| `research.mouse-drill-speed-3.name` | Mouse Drill Speed III | マウスドリル速度III | NOT_REACHED |
| `research.mouse-drill-speed-4.name` | Mouse Drill Speed IV | マウスドリル速度IV | NOT_REACHED |
| `research.mouse-drill.name` | Mouse Drill | マウスドリル | PASS |
| `research.negotiation-mastery-1.name` | Negotiation Mastery | 交渉熟練 | PASS |
| `research.negotiation-mastery-2.name` | Negotiation Mastery II | 交渉熟練II | PASS |
| `research.negotiation-mastery-3.name` | Negotiation Mastery III | 交渉熟練III | PASS |
| `research.negotiation-mastery-4.name` | Negotiation Mastery IV | 交渉熟練IV | PASS |
| `research.negotiation-mastery-5.name` | Negotiation Mastery V | 交渉熟練V | NOT_REACHED |
| `research.parallel-research.name` | Parallel Research | 並列研究 | PASS |
| `research.price-wheel.name` | Price Wheel | プライスホイール | PASS |
| `research.professional-gambler-1.name` | Professional Gambler | プロギャンブラー | PASS |
| `research.professional-gambler-2.name` | Professional Gambler II | プロギャンブラーII | NOT_REACHED |
| `research.professional-gambler-3.name` | Professional Gambler III | プロギャンブラーIII | NOT_REACHED |
| `research.research-queue.name` | Research Queue | 研究キュー | PASS |
| `research.research-speed-1.name` | Lab Equipment | 実験設備 | PASS |
| `research.research-speed-2.name` | Lab Equipment II | 実験設備II | PASS |
| … | 他 12 件 | | |

### settings (13)

  PASS=10  PASS_VIA_DUPLICATE=2  UNOBSERVED=1

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `settings.0_text` | {0} Text | {0} | PASS |
| `settings.0_text_2` | {0} Text | {0} | PASS_VIA_DUPLICATE |
| `settings.borderless_window` | Borderless Window | ボーダーレスウィンドウ | PASS |
| `settings.fullscreen` | Fullscreen | フルスクリーン | PASS |
| `settings.graphics` | Graphics | グラフィック | PASS |
| `settings.hide` | Hide | テキスト非表示 | PASS |
| `settings.hide_2` | Hide | テキスト非表示 | PASS_VIA_DUPLICATE |
| `settings.hide_ui` | Hide UI | UIを隠す | PASS |
| `settings.music_vol` | music vol | 音量 | PASS |
| `settings.options` | options | オプション | PASS |
| `settings.select_monitor` | Select Monitor | モニターを選択 | PASS |
| `settings.select_window_mode` | Select Window Mode | ウィンドウモードを選択 | PASS |
| `settings.show_ui` | Show UI | UIを表示 | UNOBSERVED |

### stats (13)

  PASS=6  PASS_VIA_DUPLICATE=2  UNOBSERVED=5

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `stats.playtime` | Playtime | プレイ時間 | UNOBSERVED |
| `stats.playtime_0` | Playtime: {0} | プレイ時間：{0} | UNOBSERVED |
| `stats.playtime_2` | Playtime –  | プレイ時間 –  | PASS |
| `stats.run_history` | Run History | プレイ履歴 | PASS |
| `stats.run_history_2` | Run History | プレイ履歴 | PASS_VIA_DUPLICATE |
| `stats.score_x_0` | score x {0} | スコア倍率 {0} | UNOBSERVED |
| `stats.stats` | Stats | 統計 | PASS |
| `stats.stats_2` | Stats | 統計 | PASS_VIA_DUPLICATE |
| `stats.total_bought` | Total Bought | 累計購入 | PASS |
| `stats.total_mined` | Total Mined | 累計採掘 | PASS |
| `stats.total_score` | Total score: | 合計スコア： | UNOBSERVED |
| `stats.total_score_0` | Total Score: {0} | 合計スコア：{0} | UNOBSERVED |
| `stats.total_sold` | Total Sold | 累計売却 | PASS |

### trader (3)

  PASS=3

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `trader.select_item` | select item | アイテム選択 | PASS |
| `trader.sell_cap_0` | sell cap: {0} | 売却上限：{0} | PASS |
| `trader.sells_15_0_every_1_s` | sells 15 {0} every {1}  s | {0}を15個、{1}秒ごとに売却 | PASS |

### ui (85)

  DYNAMIC=8  PASS=15  PASS_VIA_DUPLICATE=11  UNOBSERVED=51

| ID | 原文 | 日本語 | 状態 |
|---|---|---|---|
| `data.ui.boot.name` | boot | ブーツ | UNOBSERVED |
| `data.ui.boot.name_2` | boot | ブーツ | UNOBSERVED |
| `data.ui.industry-specialist.name` | Industrial Specialist | 産業スペシャリスト | UNOBSERVED |
| `data.ui.money.title` | money | 資金 | UNOBSERVED |
| `data.ui.price_upgrade_roll.title` | Price upgrade roll | 価格アップグレードロール | UNOBSERVED |
| `data.ui.sand.name` | sand | 砂 | PASS_VIA_DUPLICATE |
| `data.ui.scientist.consDescription` | One month takes twice as long in real time | 実時間で1ヶ月にかかる時間が2倍 | UNOBSERVED |
| `ui.01_base_price` | {0}+{1}% base price | {0}+{1}% 基本価格 | PASS |
| `ui.01_base_price_2` | {0}+{1}% base price | {0}+{1}% 基本価格 | PASS_VIA_DUPLICATE |
| `ui.0_base` | {0} base | {0}（基本） | UNOBSERVED |
| `ui.0_base_2` | {0} base | {0}（基本） | UNOBSERVED |
| `ui.0_bonus` |  - {0} bonus |  - ボーナス{0} | UNOBSERVED |
| `ui.1_in_0` | 1 in {0} | 1/{0} | PASS |
| `ui.all` | ALL | すべて | PASS |
| `ui.and` |  and  | と | UNOBSERVED |
| `ui.bought` | Bought | 購入 | UNOBSERVED |
| `ui.by_100_for` |  by 100%
 for  | を100%ブースト
 期間  | UNOBSERVED |
| `ui.dump_all_hopium_for_10000_per_piece` | Dump all Hopium for 10000$ per piece | ホーピウムを1個10000$ですべて売却 | UNOBSERVED |
| `ui.effectiveness` | % effectiveness | % 効果 | UNOBSERVED |
| `ui.free` | Free | 無料 | UNOBSERVED |
| `ui.free_2` | Free | 無料 | UNOBSERVED |
| `ui.free_3` | Free | 無料 | UNOBSERVED |
| `ui.free_4` | Free | 無料 | UNOBSERVED |
| `ui.h` |  h  | 時間 | PASS |
| `ui.h_2` |  h  | 時間 | PASS_VIA_DUPLICATE |
| `ui.h_3` |  h  | 時間 | PASS_VIA_DUPLICATE |
| `ui.item` | Item | アイテム | PASS |
| `ui.item_2` | Item | アイテム | PASS_VIA_DUPLICATE |
| `ui.max` |  (MAX) |  （最大） | UNOBSERVED |
| `ui.max_2` | MAX | 最大 | PASS |
| `ui.max_3` | MAX | 最大 | PASS_VIA_DUPLICATE |
| `ui.max_4` |  (MAX) |  （最大） | PASS |
| `ui.max_5` |  (MAX) |  （最大） | PASS_VIA_DUPLICATE |
| `ui.max_6` |  (MAX) |  （最大） | PASS_VIA_DUPLICATE |
| `ui.mega` | MEGA | メガ | DYNAMIC |
| `ui.mega_2` | MEGA | メガ | DYNAMIC |
| `ui.min` |  min) | 分） | UNOBSERVED |
| `ui.min_2` |  min) | 分） | UNOBSERVED |
| `ui.min_3` |  min) | 分） | UNOBSERVED |
| `ui.mined` | Mined | 採掘 | UNOBSERVED |
| `ui.months` |  months ( | ヶ月（ | UNOBSERVED |
| `ui.months_2` |  months  | ヶ月 | UNOBSERVED |
| `ui.months_3` |  months ( | ヶ月（ | UNOBSERVED |
| `ui.months_4` |  months  | ヶ月 | UNOBSERVED |
| `ui.months_5` |  months ( | ヶ月（ | UNOBSERVED |
| `ui.months_6` |  months  | ヶ月 | UNOBSERVED |
| `ui.months_7` |  months | ヶ月 | UNOBSERVED |
| `ui.off` | off | オフ | PASS |
| `ui.off_2` | OFF | 切 | UNOBSERVED |
| `ui.off_3` | OFF | 切 | UNOBSERVED |
| `ui.on` | on | オン | UNOBSERVED |
| `ui.on_2` | ON | 入 | PASS |
| `ui.on_3` | ON | 入 | PASS_VIA_DUPLICATE |
| `ui.once_a_year` | once a year | 年1回 | UNOBSERVED |
| `ui.s` | /s | /秒 | PASS |
| `ui.s_2` | /s | /秒 | PASS_VIA_DUPLICATE |
| `ui.saved` | Saved! | 保存しました！ | DYNAMIC |
| `ui.saving` | Saving... | 保存中… | DYNAMIC |
| `ui.seconds` |  seconds) | 秒） | UNOBSERVED |
| `ui.seconds_2` |  seconds) | 秒） | UNOBSERVED |
| … | 他 25 件 | | |

