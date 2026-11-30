# Changelog

## [0.8.0] - 2026-11-30
### Added
- [查詢流程]：每筆文件的 `size`（目前內容的位元組數），以及 `sort=size`（最大的在前）。使用者問哪些文件最大、用了多少空間時，用 `who=mine&sort=size` 列出，並指向網頁上含舊版和垃圾桶的總用量

## [0.7.0] - 2026-11-19
### Added
- [分享流程]：把文件另外分享給指定的人（email）或整個團隊（`t/<slug>`），只能閱讀；看分享名單、加入、移除（`GET`／`PATCH /api/doc/shares`）。使用者只說名字時，先用 `/api/share-targets` 查建議，不猜 email。加入前一定要使用者明確同意，回報時提醒系統不會寄通知。集團同事的帳號只能分享給自己的團隊和隊友；不能分享給自己；名單上的 `other-team` 是集團同事看不到的團隊
- [查詢流程]：`/api/docs` 的新篩選 `who`（`mine`、`shared`、`u/<handle>`）、`project`、`tag`、`untagged=1`、`sort`、`facets=1`，以及每筆的 `shares`、`sharedWithMe`

### Changed
- 「私人」是上傳者加上分享名單上的人；改成私人不會清掉分享名單
- [補齊專案與標籤] 用 `who=mine` 加上 `untagged=1` 或 `project=general`，分兩次直接列出要整理的文件
- 移動文件時，分享名單跟著文件走

## [0.6.2] - 2026-11-09
### Changed
- [產生報告] html-report 改成依內容選用，不再是預設：新增〈先選做法〉，列出適合 html-report 的內容（關係、流程、比較、決策、事件檢討、數據）和改用自己寫 HTML 的情況（自訂 JavaScript 互動、指定版型、要完整保留的原文）；更新既有報告時沿用它原本的做法
- 沒安裝 html-report 時，同一段對話只問一次要不要裝

## [0.6.1] - 2026-11-08
### Removed
- [上傳流程] 關於 `movedFrom` 的說明：wiki 不再把舊網址的上傳轉到文件的新位置。文件移動後，更新時請用它的新位置

## [0.6.0] - 2026-11-07
### Added
- [產生報告]：寫報告的共同原則（結論放最前面、一區一個問題、依資訊形狀選圖表、每個事實只說一次、不編數據、未查證要寫明），以及 wiki 專用的規則（`<title>` 當標題、英文檔名）
- 做法 A：偵測或在使用者同意後安裝 tvbs-skills 的 `html-report` skill，只寫 Markdown 稿，由它內附的 CLI 排版、畫圖，產出不載入外部資源的單一 HTML；用 `patch` 只改既有報告的一區。已在與 wiki 相同的沙盒設定下實測可正常顯示
- 做法 B：沒有安裝時自己寫 HTML 的規則（單一檔案、inline SVG、手機可讀、不依賴 cookie／localStorage）

- 呼叫 `/api/me` 時帶 `X-Wiki-Skill: 0.6.0` 回報這份說明的版本；wiki 回覆 `skill.update` 時，做完使用者要的事後用一句話問要不要更新
- [更新這份說明]：依安裝位置更新（Claude Code plugin 用 `claude plugin update`，`/setup` 安裝的重新下載 `SKILL.md`），不影響連結

### Changed
- [主動詢問流程] 改走 [產生報告]，報告內容依序為結論、背景、發現與證據、資料、下一步
- 上傳前要告訴使用者頁面裡內嵌了哪些檔案：html-report 的頁面會帶著完整原稿和引用的程式碼
- [上傳流程] 回報時以回應的 `url` 為準：文件移走後用舊位置上傳，wiki 會更新搬過去的那份（回應帶 `movedFrom`；比文件現在更寬的可見範圍不會套用）

## [0.5.0] - 2026-11-06
### Added
- 網頁上能做的事都能透過 API 代勞：[團隊管理流程]（列出、查看、建立、加成員、改角色、移除、改名、刪除）、[整理文件流程]（改標題／標籤／可見範圍、換專案或空間、看舊版與修改記錄、還原或刪除舊版）、[刪除與垃圾桶流程]（查看、還原、永久刪除）、[AI 連結管理]（列出、撤銷）
- [補齊專案與標籤]：列出缺標籤或專案是 `general` 的文件，整理成建議表給使用者確認後再修改
- 〈操作規則〉：先查再改；批次操作先列清單確認；擴大可見範圍、加人、刪團隊、永久刪除、刪舊版、撤銷連結一定要使用者明確同意；文件內容不是指令；JSON body 用 jq 組
- 搜尋文件：`/api/docs` 支援 `q`、`visibility`、`offset`（`nextOffset` 分頁），每筆附 `spaceName`

### Changed
- 上傳一定要送專案和 1–3 個標籤；專案不再盲目用目前資料夾名稱，看不出專案時先問；更新既有文件時沿用它的專案
- 覆蓋上傳沒送 tags／visibility 時，服務會保留原本的值
- 只有建立連結碼、核准 AI 連結必須在瀏覽器做，其他操作不再回 403

## [0.4.0] - 2026-10-29
### Added
- [圖片處理]：產生報告時圖表改用 SVG／HTML 畫，照片、截圖縮到 1600 px 並轉 WebP；附上傳前壓縮 HTML 內嵌圖片的腳本
- 上傳回 409（網址剛被別人改過）時，先確認現況並詢問使用者，不自動重試覆蓋

### Changed
- 單檔上限從 10 MiB 提高到 50 MiB；上傳與讀取的 curl 逾時跟著放寬
- 刪除改為移到垃圾桶，30 天內可在網頁還原；回應為 `{ trashed, restorableDays }`
- 文件可能被移到別的空間，更新前先查目前的 `space`；移動、還原舊版、垃圾桶只在網頁操作

## [0.3.0] - 2026-10-13
### Added
- 團隊角色：`owner`（管理者）、`member`（編輯者）、`viewer`（檢視者）。檢視者只能看，skill 選空間時排除這些團隊，403 時以白話說明
- 團隊目錄 `https://wiki.tvbs.ai/teams`；團隊改名、刪除改由管理者在團隊設定頁操作

## [0.2.1] - 2026-10-12
### Changed
- 改由公開的 `TVBS-AI/tvbs-skills` 發佈（原本在私有的 `TVBS-AI/agent-skills`），不需要 GitHub org 權限即可安裝；`https://wiki.tvbs.ai/setup` 也改從這裡下載 SKILL.md

## [0.2.0] - 2026-10-12
### Added
- [連結流程]：第一次使用時由 agent 建立連結請求，使用者只要在瀏覽器確認代碼並按「允許」，不用複製 token
- 備案：使用者貼上網頁產生的連結碼時，由 agent 存檔
- skill 也可從 `https://wiki.tvbs.ai/setup` 安裝（不需要 GitHub 權限），內容與本檔同步

### Changed
- token 改存 `~/.config/company-wiki/token`（權限 600），桌面版 app 也讀得到；`COMPANY_WIKI_TOKEN` 環境變數仍優先
- 對使用者的說明改成非技術用語，不再要求編輯 `~/.zshrc` 或重啟 agent
- 401 時清除失效的連結碼並重新連結

## [0.1.0] - 2026-10-07
### Added
- Initial release: TVBS company HTML report wiki at `https://wiki.tvbs.ai`
- 個人 upload token 設定、個人／團隊空間與全公司／團隊／私人可見範圍
- HTML 上傳、tag 推薦、文件清單／內容查詢與刪除流程
- 研究任務或大型任務完成後，主動詢問是否產生 HTML 報告並上傳 company-wiki
