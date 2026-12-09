在這個 skill 裡一律用 SKILL.md 說的 CLI（或備用的 `scripts/nra.sh`）送出；下面的 curl 指令不檢查主機，不要直接執行。CLI 與腳本都不顯示回應的 header，所以下面說看 `Retry-After` 的地方，改等 429 的 `error.hint` 寫的秒數。

# 錯誤代碼與修正方式

每個失敗的回應都是同一個形狀。依 `error.code` 決定怎麼處理，有 `error.hint` 時照著修正；`retryable` 是 false 時，不修改請求就重送也沒有用。

## 目錄

- 錯誤的形狀
- 錯誤代碼
- 範例
- meta.warnings

## 錯誤的形狀

型別 `ErrorResponse`：每個失敗的回應都是這個形狀。

| 欄位 | 型別 | 說明 |
|---|---|---|
| `error` | `<ErrorDetail>` | 錯誤的內容。 |

### ErrorDetail

一個錯誤：穩定的代碼、給人讀的訊息，以及怎麼修正。

| 欄位 | 型別 | 說明 |
|---|---|---|
| `code` | `enum(invalid_argument, query_too_long, date_range_too_wide, too_many_buckets, invalid_cursor, unauthenticated, permission_denied, not_found, conflict, approval_required, vector_unavailable, rate_limited, backend_unavailable, backend_timeout, internal, access_denied, expired_token, key_limit_reached, slow_down)` | 穩定的機器代碼；依它決定怎麼處理，HTTP status 只是輔助。 |
| `message` | `string` | 給人讀的說明。文字可能調整，程式不要比對它，要比對 code。 |
| `hint` | `string｜null` | 怎麼修正這個請求；沒有建議時是 null。 |
| `retryable` | `boolean` | true：同一個請求稍後重送可能成功（依 Retry-After 或等幾秒）。false：不修改請求，重送也沒有用。 |
| `field` | `string｜null` | 出問題的參數，例如 filters.date_from；不是某一個參數的問題時是 null。 |
| `request_id` | `string` | 這次請求的 id，也在 header X-Request-Id；回報問題時附上。 |

### ErrorCode

錯誤代碼：依它決定怎麼處理，hint 會說怎麼修正。
invalid_argument：參數不合法。query_too_long：q 或 text 太長。date_range_too_wide：時間範圍太寬。
invalid_cursor：cursor 不能用。unauthenticated：沒帶 key，或 key 無效、過期。
permission_denied：這把 key 沒有這個端點要的 scope。not_found：沒有這個端點、文章或來源。
vector_unavailable：那篇文章沒有可用的向量。rate_limited：超過每分鐘的次數。
backend_unavailable：搜尋後端暫時無法使用。backend_timeout：查詢逾時。internal：服務端的錯誤。
access_denied：使用者在瀏覽器拒絕了這次配對。expired_token：device_code 不存在、已過期或已經用過。
key_limit_reached：這個帳號已有 10 把有效的個人 key。slow_down：輪詢得比 interval 快。
too_many_buckets：統計桶數超過上限。
conflict、approval_required：保留給尚未提供的端點，目前不會出現。

值：`invalid_argument`、`query_too_long`、`date_range_too_wide`、`too_many_buckets`、`invalid_cursor`、`unauthenticated`、`permission_denied`、`not_found`、`conflict`、`approval_required`、`vector_unavailable`、`rate_limited`、`backend_unavailable`、`backend_timeout`、`internal`、`access_denied`、`expired_token`、`key_limit_reached`、`slow_down`

## 錯誤代碼

| code | HTTP | 可重試 | 怎麼修 |
|---|---|---|---|
| `invalid_argument` | 400 | 否 | 照 `hint` 與 `field` 修正那個參數後重送；參數的範圍見該端點的說明 |
| `query_too_long` | 400 | 否 | 縮短 `q` 或 `text`（上限 4,000 字）；要比對長文請用摘要或標題 |
| `date_range_too_wide` | 400 | 否 | 縮小 `date_from` 到 `date_to` 的範圍；上限寫在 `hint` 裡 |
| `too_many_buckets` | 400 | 否 | 依 hint 改用較粗的 interval，或降低 size、縮小時間範圍與指定關鍵字數量 |
| `invalid_cursor` | 400 | 否 | cursor 只能原樣帶回，而且決定結果的參數要與取得它的那個請求相同（哪些可以改，見該端點的說明）；不行就從第一頁重新開始 |
| `unauthenticated` | 401 | 否 | 以 header `Authorization: Bearer <key>` 帶上這個環境的 key；沒有 key 就照 /llms.txt 的說明取得 |
| `permission_denied` | 403 | 否 | 這把 key 少了 `hint` 寫出的 scope：改用有這個 scope 的那一把；沒有的話，照 /llms.txt 的說明取得。不要換端點重試 |
| `not_found` | 404 | 否 | 路徑打錯時對照 /llms.txt 的端點列表；文章或來源查不到時照 `hint`（用網址查不到不代表沒收，改用標題搜尋） |
| `conflict`（保留） | 409 | 否 | 保留，目前不會出現 |
| `approval_required`（保留） | 409 | 否 | 保留，目前不會出現 |
| `vector_unavailable` | 422 | 否 | 這篇文章沒有可用的向量：改用 `text`（放它的標題或摘要）找相似的報導 |
| `rate_limited` | 429 | 是 | 等 `Retry-After` 秒後再送；把請求合併（lookup 一次最多 100 筆）或放慢頻率 |
| `backend_unavailable` | 503 | 是 | 搜尋後端暫時無法使用：等幾秒後重試，最多重試 2 次，仍失敗就回報 `request_id` |
| `backend_timeout` | 504 | 是 | 查詢逾時：縮小時間範圍或 `size` 後重試，最多重試 2 次 |
| `internal` | 500 | 否 | 服務端的錯誤，重送沒有用：把 `request_id` 回報給 TVBS AI 部門 |
| `access_denied` | 403 | 否 | 使用者拒絕了這次配對：不要自動重試，先問使用者要不要再試一次，要的話重新 `POST /v1/auth/pairings` |
| `expired_token` | 404 | 否 | `device_code` 不存在、已過期（配對 10 分鐘有效）或已經用過：重新 `POST /v1/auth/pairings`，把新的 `user_code` 給使用者 |
| `key_limit_reached` | 409 | 否 | 這個帳號已有 10 把有效的個人 key：請使用者撤銷用不到的（`DELETE /v1/auth/keys/{key_id}`）；撤銷之後再重新 `POST /v1/auth/pairings` |
| `slow_down` | 429 | 是 | 輪詢得比 `interval` 快：等 `Retry-After` 秒，之後每次輪詢的間隔加 5 秒 |

請求的大小有上限：request body 最多 1,048,576 bytes（1 MiB），超過回 400 `invalid_argument`。

## 範例

### 要了個人 key 拿不到的 scope

端點：`POST /v1/auth/pairings`

```bash
curl -q -sS "$NEWSRADAR_API_URL/v1/auth/pairings" -H 'Content-Type: application/json' -d '{"scopes": ["everything"]}'
```

回應：HTTP 400

```json
{
  "error": {
    "code": "invalid_argument",
    "message": "要的 scope 不在個人 key 可以取得的範圍內",
    "hint": "可以要的 scope：articles:read、sources:read",
    "retryable": false,
    "field": "scopes",
    "request_id": "req_0f5e56983623ea2e76e40718a68e9407"
  }
}
```

### device_code 的格式不對

端點：`POST /v1/auth/pairings/poll`

```bash
curl -q -sS "$NEWSRADAR_API_URL/v1/auth/pairings/poll" -H 'Content-Type: application/json' -d '{"device_code": "not-a-device-code"}'
```

回應：HTTP 400

```json
{
  "error": {
    "code": "invalid_argument",
    "message": "device_code 的格式不對",
    "hint": "把開始配對時回的 device_code 原樣帶回；它屬於這個環境，以 nrd_ 開頭",
    "retryable": false,
    "field": "device_code",
    "request_id": "req_cc60af8b4a7515640520656fa8f3e833"
  }
}
```

### 參數名稱打錯

端點：`GET /v1/dimensions/{name}`

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/dimensions/category?min_cout=5"
```

回應：HTTP 400

```json
{
  "error": {
    "code": "invalid_argument",
    "message": "有這個端點沒有的參數",
    "hint": "可用的參數：date_from、date_to、min_count。參數與範圍見 /docs/reference/articles.md",
    "retryable": false,
    "field": null,
    "request_id": "req_07c23cfe91a743114e84d210b974dc6f"
  }
}
```

### top 不接受 baseline_days

端點：`GET /v1/trends/keywords`

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/trends/keywords?baseline_days=7"
```

回應：HTTP 400

```json
{
  "error": {
    "code": "invalid_argument",
    "message": "baseline_days 只適用於 rising",
    "hint": "改用 rank=rising 或移除 baseline_days",
    "retryable": false,
    "field": "baseline_days",
    "request_id": "req_a17573d47549dabc0257a6f683fe5688"
  }
}
```

### hybrid 不能依時間排序

端點：`POST /v1/articles/search`

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/articles/search" -H 'Content-Type: application/json' -d '{"q": "颱風", "mode": "hybrid", "sort": "published_at"}'
```

回應：HTTP 400

```json
{
  "error": {
    "code": "invalid_argument",
    "message": "mode: hybrid 只能依相關度排序",
    "hint": "要依 published_at 排序請改用 mode: keyword（q 當成比對條件，可用 cursor 走到底）；或改用 sort: relevance",
    "retryable": false,
    "field": "sort",
    "request_id": "req_235bc5e4d9e8b56030e1eec89b4564c5"
  }
}
```

### since 早於 feed 開始提供的時間：改用 search 依發布時間取

端點：`GET /v1/articles/feed`

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/articles/feed?since=2026-11-01T04%3A25%3A32Z"
```

回應：HTTP 400

```json
{
  "error": {
    "code": "invalid_argument",
    "message": "since 不能早於 2026-12-01T04:25:32Z",
    "hint": "這個時間之前寫入的文章不在 feed 裡。更早的文章用 POST /v1/articles/search 取：{\"sort\": \"published_at\"}，以 filters.date_from／date_to 指定發布時間，再用 cursor 逐頁取；收到 2026-11-01T04:25:32Z",
    "retryable": false,
    "field": "since",
    "request_id": "req_72d40027eb0c57c942468e94aec7a616"
  }
}
```

### ids 與 urls 都是空的

端點：`POST /v1/articles/lookup`

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/articles/lookup" -H 'Content-Type: application/json' -d '{"ids": [], "urls": []}'
```

回應：HTTP 400

```json
{
  "error": {
    "code": "invalid_argument",
    "message": "請求內容不合法",
    "hint": "ids 與 urls 合計要 1 到 100 個，收到 0 個；欄位與範圍見 /docs/reference/articles.md",
    "retryable": false,
    "field": null,
    "request_id": "req_92d3f1b5ea66967868e3312407fb25de"
  }
}
```

### 這個端點沒有參數

端點：`GET /v1/sources`

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/sources?env=prod"
```

回應：HTTP 400

```json
{
  "error": {
    "code": "invalid_argument",
    "message": "有這個端點沒有的參數",
    "hint": "這個端點不接受 query 參數。參數與範圍見 /docs/reference/operations.md",
    "retryable": false,
    "field": null,
    "request_id": "req_ff4043fa77d1cd891126daeb0a0df31f"
  }
}
```

### since 晚於 until

端點：`GET /v1/runs`

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/runs?since=2026-11-14&until=2026-11-13"
```

回應：HTTP 400

```json
{
  "error": {
    "code": "invalid_argument",
    "message": "since 必須早於 until",
    "hint": "收到 since=2026-11-13T16:00:00Z、until=2026-11-12T16:00:00Z（未給 until 時是現在）",
    "retryable": false,
    "field": "since",
    "request_id": "req_201c0c945ba14c4fc21b690a11b847af"
  }
}
```

### q 超過 4,000 字

端點：`POST /v1/articles/search`

示意，不能直接執行：真正送出的內容沒有放進文件（太長，或是只能用一次的祕密），所以這個範例沒有指令，只有回應。

回應：HTTP 400

```json
{
  "error": {
    "code": "query_too_long",
    "message": "q 超過 4000 字",
    "hint": "把 q 縮短到 4000 字以內；收到 4001 字",
    "retryable": false,
    "field": "q",
    "request_id": "req_3d0894f18bf4e8cd50acab4935b7028f"
  }
}
```

### 時間範圍超過 400 天

端點：`POST /v1/articles/search`

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/articles/search" -H 'Content-Type: application/json' -d '{"q": "颱風", "filters": {"date_from": "2025-10-09"}}'
```

回應：HTTP 400

```json
{
  "error": {
    "code": "date_range_too_wide",
    "message": "時間範圍超過 400 天",
    "hint": "把 date_from 與 date_to 的間隔縮到 400 天以內；收到 401 天",
    "retryable": false,
    "field": "filters.date_from",
    "request_id": "req_e83110157f15271f05a6e80f4d35f8c1"
  }
}
```

### 時間桶超過上限，改用日桶

端點：`POST /v1/stats/articles`

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/stats/articles" -H 'Content-Type: application/json' -d '{"group_by": [{"field": "time", "interval": "hour"}], "filters": {"date_from": "2026-09-01", "date_to": "2026-11-01"}}'
```

回應：HTTP 400

```json
{
  "error": {
    "code": "too_many_buckets",
    "message": "時間桶超過 1,000 或兩層超過 5,000 格",
    "hint": "把 time 的 interval 改為 day（或更粗），再重送",
    "retryable": false,
    "field": "group_by",
    "request_id": "req_3c0f13b113f8a84248d9f3027e224578"
  }
}
```

### cursor 不是上一頁回傳的那一個

端點：`POST /v1/articles/search`

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/articles/search" -H 'Content-Type: application/json' -d '{"q": "颱風", "cursor": "not-a-cursor"}'
```

回應：HTTP 400

```json
{
  "error": {
    "code": "invalid_cursor",
    "message": "cursor 無效：無法解讀",
    "hint": "cursor 只能原樣帶回，而且查詢條件（q、mode、sort、filters）必須與取得它的那次請求相同；要換條件請從第一頁重新查詢",
    "retryable": false,
    "field": "cursor",
    "request_id": "req_08883283cb3a9e336a835f5b21bb1a88"
  }
}
```

### 沒帶 key

端點：`GET /v1/auth/whoami`

```bash
curl -q -sS "$NEWSRADAR_API_URL/v1/auth/whoami"
```

回應：HTTP 401

```json
{
  "error": {
    "code": "unauthenticated",
    "message": "缺少 API key",
    "hint": "以 header `Authorization: Bearer <key>` 帶上這個環境的 key；沒有 key 的話，以配對取得個人 key：執行 `(cd / && npx -y @tvbs-ai/newsradar@0.2.1 auth login)`，再到它印出的網址以公司帳號登入、核對代碼後允許；給服務與 CI 用的 team key 向 TVBS AI 部門申請；說明見 /llms.txt（不需要 key）",
    "retryable": false,
    "field": null,
    "request_id": "req_8e207dd720dde336a4a18953255df6f1"
  }
}
```

### 沒帶 key

端點：`POST /v1/articles/search`

```bash
curl -q -sS "$NEWSRADAR_API_URL/v1/articles/search" -H 'Content-Type: application/json' -d '{"q": "颱風"}'
```

回應：HTTP 401

```json
{
  "error": {
    "code": "unauthenticated",
    "message": "缺少 API key",
    "hint": "以 header `Authorization: Bearer <key>` 帶上這個環境的 key；沒有 key 的話，以配對取得個人 key：執行 `(cd / && npx -y @tvbs-ai/newsradar@0.2.1 auth login)`，再到它印出的網址以公司帳號登入、核對代碼後允許；給服務與 CI 用的 team key 向 TVBS AI 部門申請；說明見 /llms.txt（不需要 key）",
    "retryable": false,
    "field": null,
    "request_id": "req_60a8a0bcb72dce010a3dc202f3df105d"
  }
}
```

### team key 不屬於任何一個人

端點：`GET /v1/auth/keys`

這個請求是用缺少那個 scope 的 key 送的，照著執行得到什麼取決於你的 key（有那個 scope 時通常回 200，沒有時就是這個 403）。

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/auth/keys"
```

回應：HTTP 403

```json
{
  "error": {
    "code": "permission_denied",
    "message": "這個端點只給個人 key",
    "hint": "team key 不屬於任何一個人，沒有自己的 key 可以列出或撤銷；用個人的名義呼叫要先配對：POST /v1/auth/pairings",
    "retryable": false,
    "field": null,
    "request_id": "req_39ff675043d0a85e46642df0c8ff824f"
  }
}
```

### team key 不屬於任何一個人

端點：`DELETE /v1/auth/keys/{key_id}`

這個請求是用缺少那個 scope 的 key 送的，照著執行得到什麼取決於你的 key（有那個 scope 時通常回 200，沒有時就是這個 403）。

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/auth/keys/0000000000000000000000000000000000000000000000000000000000000000" -X DELETE
```

回應：HTTP 403

```json
{
  "error": {
    "code": "permission_denied",
    "message": "這個端點只給個人 key",
    "hint": "team key 不屬於任何一個人，沒有自己的 key 可以列出或撤銷；用個人的名義呼叫要先配對：POST /v1/auth/pairings",
    "retryable": false,
    "field": null,
    "request_id": "req_ab2e91629485a74fb4e53c9b02bbdfe6"
  }
}
```

### key 沒有這個端點要的 scope

端點：`POST /v1/articles/search`

這個請求是用缺少那個 scope 的 key 送的，照著執行得到什麼取決於你的 key（有那個 scope 時通常回 200，沒有時就是這個 403）。

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/articles/search" -H 'Content-Type: application/json' -d '{"q": "颱風"}'
```

回應：HTTP 403

```json
{
  "error": {
    "code": "permission_denied",
    "message": "這把 key 沒有 articles:read 權限",
    "hint": "principal `example-agent` 缺少 scope `articles:read`：改用有這個 scope 的 key；沒有的話，給服務與 CI 用的 team key 向 TVBS AI 部門申請，並說明 principal 與要加的 scope",
    "retryable": false,
    "field": null,
    "request_id": "req_8268279c960276701d80537d4b8955d4"
  }
}
```

### key 沒有來源端點要的 scope

端點：`GET /v1/sources`

這個請求是用缺少那個 scope 的 key 送的，照著執行得到什麼取決於你的 key（有那個 scope 時通常回 200，沒有時就是這個 403）。

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/sources"
```

回應：HTTP 403

```json
{
  "error": {
    "code": "permission_denied",
    "message": "這把 key 沒有 sources:read 權限",
    "hint": "principal `example-bot` 缺少 scope `sources:read`：改用有這個 scope 的 key；沒有的話，給服務與 CI 用的 team key 向 TVBS AI 部門申請，並說明 principal 與要加的 scope",
    "retryable": false,
    "field": null,
    "request_id": "req_44d1d6e300e2475909fcab6c4cbf5c5f"
  }
}
```

### 沒有這把 key，或它不是你的

端點：`DELETE /v1/auth/keys/{key_id}`

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/auth/keys/0000000000000000000000000000000000000000000000000000000000000000" -X DELETE
```

回應：HTTP 404

```json
{
  "error": {
    "code": "not_found",
    "message": "沒有這把 key",
    "hint": "用 GET /v1/auth/keys 列出你的 key，取其中的 key_id",
    "retryable": false,
    "field": null,
    "request_id": "req_7b32a8fa47b8ba4084bddc39c6b3e1a3"
  }
}
```

### 這個網址的這個寫法沒收

端點：`GET /v1/articles`

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/articles?url=https%3A%2F%2Fnews.example.com%2Fnot-collected"
```

回應：HTTP 404

```json
{
  "error": {
    "code": "not_found",
    "message": "查無這篇文章",
    "hint": "這個網址的這個寫法沒有收，不代表這則新聞沒收（比對容許的差異見這個端點的說明）；可用 POST /v1/articles/search 以標題搜尋",
    "retryable": false,
    "field": "url",
    "request_id": "req_bbbbc7441fb5777669861743f77aebaf"
  }
}
```

### 沒有這個 id 的文章

端點：`POST /v1/articles/similar`

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/articles/similar" -H 'Content-Type: application/json' -d '{"id": "c8deZT77ZR0XIkATOWK1wbRmrsI="}'
```

回應：HTTP 404

```json
{
  "error": {
    "code": "not_found",
    "message": "查無這篇文章",
    "hint": "沒有這個 id 的文章；NewsRadar 沒有收的文章改用 text：把這篇的標題或摘要放進 text",
    "retryable": false,
    "field": "id",
    "request_id": "req_fe5dc8ecf8cf1bf9cab6cd98a4f08f79"
  }
}
```

### 沒有這個 id 的來源

端點：`GET /v1/sources/{source_id}`

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/sources/no-such-source"
```

回應：HTTP 404

```json
{
  "error": {
    "code": "not_found",
    "message": "查無來源 no-such-source",
    "hint": "來源 id 見 GET /v1/sources；來源標籤不是 id",
    "retryable": false,
    "field": "source_id",
    "request_id": "req_6e311c84c3f3be1b40d785e6d5bf5cdb"
  }
}
```

### 那篇文章沒有可用的向量

端點：`POST /v1/articles/similar`

指令用到範例虛構的文章或來源，真的資料裡沒有它們，所以回應的內容不同，狀態碼也可能不同。在真的資料上照著執行回 404 `not_found`。

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/articles/similar" -H 'Content-Type: application/json' -d '{"id": "TBs/w7zzDyaXc5TA5O7HXfCM13g="}'
```

回應：HTTP 422

```json
{
  "error": {
    "code": "vector_unavailable",
    "message": "這篇文章沒有可用的向量",
    "hint": "改用 text：把這篇的標題或摘要放進 text",
    "retryable": false,
    "field": "id",
    "request_id": "req_c8ad1e7a3b625feac07af34c940fb753"
  }
}
```

### 超過每分鐘的次數

端點：`POST /v1/articles/search`

這個回應是服務處於那個狀態時取得的（超過每分鐘的次數、服務端或搜尋後端出錯、個人登入沒有開啟），照著執行通常回 200。

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/articles/search" -H 'Content-Type: application/json' -d '{"size": 1}'
```

回應：HTTP 429

```json
{
  "error": {
    "code": "rate_limited",
    "message": "請求太頻繁",
    "hint": "每個 principal 每分鐘約 60 次；1 秒後再試（見 Retry-After）；次數由每個執行個體各自計算，是大約的上限",
    "retryable": true,
    "field": null,
    "request_id": "req_603da15430d5f7a9ac505ccf9961b9f5"
  }
}
```

### 所有呼叫端讀 / 與 /llms.txt 合計超過每分鐘的次數

端點：`GET /llms.txt`

這個回應是服務處於那個狀態時取得的（超過每分鐘的次數、服務端或搜尋後端出錯、個人登入沒有開啟），照著執行通常回 200。

```bash
curl -q -sS "$NEWSRADAR_API_URL/llms.txt"
```

回應：HTTP 429

```json
{
  "error": {
    "code": "rate_limited",
    "message": "請求太頻繁",
    "hint": "所有呼叫端讀 / 與 /llms.txt 合計每分鐘約 600 次；1 秒後再試（見 Retry-After）；次數由每個執行個體各自計算，是大約的上限",
    "retryable": true,
    "field": null,
    "request_id": "req_766339d71f8749442cc94370fe6d07bd"
  }
}
```

### 所有呼叫端讀其他公開文件合計超過每分鐘的次數

端點：`GET /docs/reference/auth.md`

這個回應是服務處於那個狀態時取得的（超過每分鐘的次數、服務端或搜尋後端出錯、個人登入沒有開啟），照著執行通常回 200。

```bash
curl -q -sS "$NEWSRADAR_API_URL/docs/reference/auth.md"
```

回應：HTTP 429

```json
{
  "error": {
    "code": "rate_limited",
    "message": "請求太頻繁",
    "hint": "所有呼叫端讀 /llms.txt 以外的公開文件合計每分鐘約 120 次；1 秒後再試（見 Retry-After）；次數由每個執行個體各自計算，是大約的上限",
    "retryable": true,
    "field": null,
    "request_id": "req_38b357e94fa34dd485043f799af8af6f"
  }
}
```

### 個人登入沒有開啟

端點：`POST /v1/auth/pairings`

這個回應是服務處於那個狀態時取得的（超過每分鐘的次數、服務端或搜尋後端出錯、個人登入沒有開啟），照著執行通常回 200。

```bash
curl -q -sS "$NEWSRADAR_API_URL/v1/auth/pairings" -H 'Content-Type: application/json' -d '{}'
```

回應：HTTP 503

```json
{
  "error": {
    "code": "backend_unavailable",
    "message": "個人 key 暫時無法使用",
    "hint": "稍後重試；持續發生請回報 request_id",
    "retryable": true,
    "field": null,
    "request_id": "req_ede9ee23b2eb865405561b53931198e2"
  }
}
```

### 搜尋後端暫時無法使用

端點：`POST /v1/articles/search`

這個回應是服務處於那個狀態時取得的（超過每分鐘的次數、服務端或搜尋後端出錯、個人登入沒有開啟），照著執行通常回 200。

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/articles/search" -H 'Content-Type: application/json' -d '{"q": "颱風"}'
```

回應：HTTP 503

```json
{
  "error": {
    "code": "backend_unavailable",
    "message": "搜尋後端暫時無法使用",
    "hint": "稍後重試；持續發生請回報 request_id",
    "retryable": true,
    "field": null,
    "request_id": "req_52ea18ef722d022efe7d0301df358d05"
  }
}
```

### 搜尋後端逾時

端點：`POST /v1/articles/search`

這個回應是服務處於那個狀態時取得的（超過每分鐘的次數、服務端或搜尋後端出錯、個人登入沒有開啟），照著執行通常回 200。

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/articles/search" -H 'Content-Type: application/json' -d '{"q": "颱風"}'
```

回應：HTTP 504

```json
{
  "error": {
    "code": "backend_timeout",
    "message": "搜尋後端逾時",
    "hint": "稍後重試；持續發生請回報 request_id",
    "retryable": true,
    "field": null,
    "request_id": "req_5cb03f2b578b08d9d0fc015b2d51e52f"
  }
}
```

### 服務端發生沒有預期到的錯誤

端點：`POST /v1/articles/search`

這個回應是服務處於那個狀態時取得的（超過每分鐘的次數、服務端或搜尋後端出錯、個人登入沒有開啟），照著執行通常回 200。

```bash
printf 'header = "Authorization: Bearer %s"\n' "$NEWSRADAR_API_KEY" | curl -q -sS -K - "$NEWSRADAR_API_URL/v1/articles/search" -H 'Content-Type: application/json' -d '{"q": "颱風"}'
```

回應：HTTP 500

```json
{
  "error": {
    "code": "internal",
    "message": "服務內部錯誤",
    "hint": "這是服務端的問題；請回報 request_id",
    "retryable": false,
    "field": null,
    "request_id": "req_bceebaf9600085b23df018b2fb670783"
  }
}
```

### 使用者拒絕了配對

端點：`POST /v1/auth/pairings/poll`

示意，不能直接執行：真正送出的內容沒有放進文件（太長，或是只能用一次的祕密），所以這個範例沒有指令，只有回應。

回應：HTTP 403

```json
{
  "error": {
    "code": "access_denied",
    "message": "使用者拒絕了這次配對",
    "hint": "不要自動重試：先問使用者要不要再試一次，要的話重新 POST /v1/auth/pairings",
    "retryable": false,
    "field": null,
    "request_id": "req_786bf592c64b270775b68f14a99600c7"
  }
}
```

### device_code 不存在、已過期或已經用過

端點：`POST /v1/auth/pairings/poll`

示意，不能直接執行：真正送出的內容沒有放進文件（太長，或是只能用一次的祕密），所以這個範例沒有指令，只有回應。

回應：HTTP 404

```json
{
  "error": {
    "code": "expired_token",
    "message": "device_code 不存在、已過期或已經用過",
    "hint": "重新 POST /v1/auth/pairings，把新的 user_code 給使用者",
    "retryable": false,
    "field": null,
    "request_id": "req_8cde156663db1e6ce301816e521b4a97"
  }
}
```

### 這個帳號已有 10 把有效的個人 key

端點：`POST /v1/auth/pairings/poll`

示意，不能直接執行：真正送出的內容沒有放進文件（太長，或是只能用一次的祕密），所以這個範例沒有指令，只有回應。

回應：HTTP 409

```json
{
  "error": {
    "code": "key_limit_reached",
    "message": "這個帳號已有 10 把有效的個人 key",
    "hint": "請使用者撤銷用不到的 key（DELETE /v1/auth/keys/{key_id}）；撤銷之後再重新 POST /v1/auth/pairings",
    "retryable": false,
    "field": null,
    "request_id": "req_e221296623f5997dda9bec61fc370fe4"
  }
}
```

### 輪詢得比 interval 快

端點：`POST /v1/auth/pairings/poll`

示意，不能直接執行：真正送出的內容沒有放進文件（太長，或是只能用一次的祕密），所以這個範例沒有指令，只有回應。

這個回應是服務處於那個狀態時取得的（超過每分鐘的次數、服務端或搜尋後端出錯、個人登入沒有開啟），照著執行通常回 200。

回應：HTTP 429

```json
{
  "error": {
    "code": "slow_down",
    "message": "輪詢得比 interval 快",
    "hint": "5 秒後再送（見 Retry-After），之後每次輪詢的間隔加 5 秒",
    "retryable": true,
    "field": null,
    "request_id": "req_66289411ad57809eec18e0c978b24543"
  }
}
```

## meta.warnings

成功的回應也要看 `meta.warnings`：請求照常完成，但結果可能因此與預期不同（例如篩選值不存在時結果是空的）。帶著呼叫端送來的值的 warning，以值前面的部分表示（`<值>` 是那個值）。

| warning | 意思與該怎麼做 |
|---|---|
| `candidates_truncated` | 排行只涵蓋篇數最多的 10,000 個候選；提高 min_count 或縮短時間窗。 |
| `relevance_results_end_at_200` | 依相關度排序的結果只到第 200 筆，這一頁已經到了：next_cursor 是 null，後面可能還有符合的文章但取不到。要全部時改用 mode: keyword，依 published_at 或 importance 排序。 |
| `mode_defaulted_to_keyword_for_sort` | 有 q、沒給 mode，而 sort 是 published_at 或 importance：用的是 keyword（q 的每個詞都要出現），不是 hybrid。 |
| `mode_ignored_without_q` | 給了 mode 但沒有 q（或 q 只有空白）：mode 沒有作用，依 filters 列出文章。 |
| `blank_q_ignored` | q 只有空白，當成沒給：依 filters 列出文章。 |
| `highlight_unavailable_for_semantic` | mode: semantic 沒有命中的片段：include 的 highlight 沒有作用。 |
| `highlight_unavailable_without_q` | 沒有 q 就沒有命中的片段：include 的 highlight 沒有作用。 |
| `facets_count_filters_and_keyword_match_only` | hybrid 與 semantic 的 meta.facets 只算符合 filters、而且符合關鍵字比對（q 的每個詞都出現）的文章，不算只因語意相近而列出的，所以與 data 的文章不完全一致。 |
| `q_truncated_for_keyword_match` | q 超過 300 字：關鍵字比對（hybrid 的關鍵字那一半、highlight、facets）只用前 300 字，語意比對仍用整段 q。 |
| `next_cursor_unavailable_position_too_long` | 還有下一頁，但這一頁最後一篇的網址太長、放不進 cursor，所以 next_cursor 是 null：search：用同一個請求（有 `cursor` 就帶同一個）把 `size` 加大後重送；已經是 100 時改成 99，之後照常翻頁。feed：用同一個請求（有 `cursor` 就帶同一個）把 `size` 加大後重送；已經是 500 時改成 499，之後照常翻頁。 |
| `counts_approximate` | 某一層（source、source_id 或 category）在單一分片達到 500 個不同值，部分桶的篇數可能低估；請縮小 date_from／date_to 範圍，或用 sources／categories 篩選，再重送。 |
| `source_ids_only_match_articles_with_source_id` | filters.source_ids 或 source_id 分組只會包含有 source_id 的文章；早期收錄、沒有 source_id 的文章不會出現。要包含它們改用 sources 篩選或 source 分組。 |
| `latest_article_at_unavailable` | 讀不到資料的新鮮度：meta.latest_article_at 是 null，結果照常。 |
| `exclude_same_source_ignored_for_text` | 給 text 時沒有「同一個來源」可以排除：exclude_same_source 沒有作用。 |
| `exclude_same_source_ignored_source_unknown` | 那篇文章沒有來源標籤：exclude_same_source 沒有作用。 |
| `dimension_values_truncated_at_500` | 值超過 500 個，只列出篇數最多的 500 個：用 min_count 或時間範圍縮小。 |
| `sources_truncated_at_200` | 來源超過 200 個：有些來源的 run 或最新發布時間沒有列出。 |
| `latest_published_at_unavailable` | 讀不到各來源最新一篇的發布時間：latest_published_at 都是 null，run 紀錄照常。 |
| `runs_cursor_unavailable` | 這一頁最後一筆 run 沒有 run_id 或 source_id，排不出下一頁的位置：next_cursor 是 null，但可能還有更舊的 run；用同一個請求（有 `cursor` 就帶同一個）把 `size` 加大後重送；已經是 100 時改成 99，之後照常翻頁。 |
| `unknown_source:<值>` | filters.sources 或 filters.exclude_sources 的這個值沒有任何文章（全部資料，不只這次的時間範圍）：filters.sources 只給這個值時結果是空的，exclude_sources 的這個值什麼都不排除。值見 GET /v1/dimensions/source；來源標籤不是來源 id。 |
| `unknown_category:<值>` | filters.categories 的這個值沒有任何文章（全部資料，不只這次的時間範圍）：只給這個值時結果是空的。值見 GET /v1/dimensions/category。 |
