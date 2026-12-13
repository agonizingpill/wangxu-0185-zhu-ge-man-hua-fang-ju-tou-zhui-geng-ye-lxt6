# 逐格 · 漫画防剧透追更页接口字段

`POST /login` 接收 role 和 password，取返回的 token 写入 `Authorization: Bearer <token>`。默认会话一小时。`GET /catalog` 列出请求字段。输入不接受多余字段。`list` 是非空字符串的数组，可为空数组。`dict` 是 JSON 对象。时间值由上游提供，示例按同一业务时间基准重放。

`POST /actions/<命令>` 支持可选的 `Idempotency-Key` 与十进制版本头 `If-Match`。同一角色的请求号不可更换内容，重试返回首次提交的回执。读取最新值请查 `GET /records/<表名>?id=<主键>`。省略 id 返回分页结果，支持 limit、after 偏移和 URL 编码的 where 等值过滤 JSON。`GET /history/<表名>?id=<主键>&after=0` 返回版本序列。`GET /changes?after=0` 返回字段差异，后续传入 cursor。viewer 可查当前记录、历史和变更。

### 连载订阅

`POST /actions/subscribe`

请求字段为 sub (str)，reader (str)，series (str)，title (str)，pinned (bool)，following (bool)。首字段 `sub` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `duplicate_subscription`、`pin_unfollowed`。

```json
{
  "sub": "S",
  "reader": "林",
  "series": "H",
  "title": "追风",
  "pinned": true,
  "following": true
}
```

### 话次上下架

`POST /actions/release`

请求字段为 chapter (str)，series (str)，episode (int)，published (int)，spoiler_after (int)，cover (str)，visible (bool)。首字段 `chapter` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注原始字段。

常见拒绝代码包括 `chapter_range`、`episode_collision`。

```json
{
  "chapter": "C1",
  "series": "H",
  "episode": 1,
  "published": 5,
  "spoiler_after": 1,
  "cover": "终场",
  "visible": true
}
```

### 连续阅读水位

`POST /actions/finish`

请求字段为 sub (str)，chapter (str)，tick (int)。首字段 `sub` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注through。

常见拒绝代码包括 `wrong_subscription`、`late_progress`、`reading_gap`、`open_first`。

```json
{
  "sub": "S",
  "chapter": "C1",
  "tick": 12
}
```

### 追更入口混排

`POST /actions/refresh`

请求字段为 shelf (str)，reader (str)，tick (int)。首字段 `shelf` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注entries、labels、locks。

常见拒绝代码包括 `shelf_identity`。

```json
{
  "shelf": "P",
  "reader": "林",
  "tick": 10
}
```

### 续读校验

`POST /actions/resume`

请求字段为 visit (str)，shelf (str)，chapter (str)，opened (int)。首字段 `visit` 是记录标识。响应保留经业务处理的字段，返回版本号 `rev`，结果关注sub、edition、subscription。

常见拒绝代码包括 `entry_gone`、`subscription_changed`、`already_read`、`edition_changed`。

```json
{
  "visit": "V",
  "shelf": "P",
  "chapter": "C1",
  "opened": 11
}
```

## 关联写入

`GET /effects/<表名>?id=<主键>&rev=<版本>` 查询同一命令写入的全部行。`before` 为 0 时代表新记录，`superseded` 表示查询时该版本已被后续业务覆盖。
