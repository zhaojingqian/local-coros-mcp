# COROS 运动数据分析工作区

这个仓库用于分析 COROS 运动、恢复和睡眠数据。推荐迁移方向是：

- 数据读取优先走 COROS 官方远程 MCP：`npm install -g coros-mcp`
- 分析逻辑、脚本、导出和报告放在自己的服务器上
- 不把长期运动数据、SQLite 缓存、token 或导出结果提交到 git
- 本地 vendored Python MCP 只作为高级/备用路径保留

## 推荐架构

```text
COROS 云端数据
    |
    | OAuth 授权
    v
COROS 官方远程 MCP
    |
    | coros-mcp npm CLI / MCP client
    v
你的远程服务器
    |
    | 分析脚本 / Codex / 报告生成
    v
临时导出、周报、训练建议
```

不要把 `data/cache/cache.db` 当作主数据源迁移。主数据源应是 COROS，服务器只保存必要的登录 token、可复现脚本和临时分析产物。

## 两套 COROS 接入方式

| 方式 | 角色 | 优点 | 限制 |
| --- | --- | --- | --- |
| 官方远程 MCP / npm `coros-mcp` | 默认推荐 | OAuth 登录；能直接取 sleep、sleep HRV、活动、训练负荷、恢复状态；不需要本地 mobile auth | 依赖 COROS 官方远程 MCP；token 存在用户目录 |
| 本地 Python `cygnusb/coros-mcp` | 高级/备用 | 可本地缓存；可自定义补丁；当前仓库对 lap 保留做过调整 | sleep 阶段依赖 mobile API token；会产生本地 SQLite 缓存 |

迁移到远程服务器后，优先使用官方远程 MCP。只有需要本地补丁、离线缓存、或自定义 lap 导出时，再启用 Python 本地 MCP。

实际策略：

- sleep、sleep HRV、恢复、训练负荷：优先官方远程 MCP
- 常规活动列表、活动摘要、跑步 lap 分析：优先官方远程 MCP 的 `querySportRecords` 和 `queryActivityLapData`
- 原始字段级分析、特殊运动类型、需要完整 `lapItemList` / `zoneList` / `trackClimbInfo` / 天气 / 备注 / 原始时间戳：使用本地 Python MCP 复核

## 官方远程 MCP

### 安装

服务器需要 Node.js 18+：

```bash
npm install -g coros-mcp
coros-mcp --help
```

默认 gateway 是：

```text
https://mcp.coros.com
```

它会自动发现并路由到对应地区，例如中国区：

```text
https://mcpcn.coros.com
```

也可以显式指定：

```bash
coros-mcp --issuer https://mcpcn.coros.com list-tools
coros-mcp --issuer https://mcpus.coros.com list-tools
coros-mcp --issuer https://mcpeu.coros.com list-tools
```

### 登录

交互式登录：

```bash
coros-mcp login
```

在远程服务器或 SSH 环境中，推荐拆成两步：

```bash
coros-mcp login-start
```

打开命令输出的 URL，在浏览器里完成 COROS 授权，然后回到服务器执行：

```bash
coros-mcp login-finish
```

检查是否还有未完成的登录会话：

```bash
coros-mcp login-status
```

清除 token：

```bash
coros-mcp logout
```

token 默认保存在：

```text
~/.coros-mcp-skill-gateway-ts/<region>/token.json
```

这个文件是敏感凭据。不要提交，不要放进项目目录，也不要复制给别人。

### 查看可用工具

```bash
coros-mcp list-tools --refresh
```

查看单个工具 schema：

```bash
coros-mcp describe-tool --tool querySleepData
coros-mcp describe-tool --tool querySportRecords
```

### 直接调用 sleep 数据

官方远程 MCP 已验证可以直接取 sleep，不需要本地 Python MCP 的 mobile auth。

最近 7 天睡眠：

```bash
coros-mcp call-tool \
  --tool querySleepData \
  --arguments-json '{"startDate":"20260621","endDate":"20260628","days":7,"timezone":"Asia/Shanghai"}'
```

最近 7 天睡眠 HRV：

```bash
coros-mcp call-tool \
  --tool querySleepHrv \
  --arguments-json '{"startDate":"20260621","endDate":"20260627","days":7,"timezone":"Asia/Shanghai"}'
```

常用健康/恢复工具：

- `querySleepData`：睡眠评分、主睡眠、深睡/浅睡/REM/清醒比例、小睡
- `querySleepHrv`：官方睡眠 HRV 评估和原始时间序列
- `queryDailyHealthData`：日常健康总览
- `queryRestingHeartRate`：静息心率
- `queryAvgHeartRate`：平均心率
- `queryStressLevel`：压力水平
- `queryRecoveryStatus`：恢复状态
- `queryTrainingLoadAssessment`：训练负荷评估

### 直接调用运动数据

查询最近跑步记录：

```bash
coros-mcp call-tool \
  --tool querySportRecords \
  --arguments-json '{"startDate":"20260621","endDate":"20260628","sportTypeCodes":[100,101,102,103],"minDistanceKm":null,"maxDistanceKm":null,"minDurationMinutes":null,"maxDurationMinutes":null,"maxAveragePace":null,"locationKeyword":null,"limit":20,"timezone":"Asia/Shanghai"}'
```

获取单次活动详情：

```bash
coros-mcp call-tool \
  --tool getActivityDetail \
  --arguments-json '{"labelId":"478491358349263549","sportType":100}'
```

获取活动 lap/分段：

```bash
coros-mcp call-tool \
  --tool queryActivityLapData \
  --arguments-json '{"labelId":"478491358349263549","sportType":100}'
```

常用运动工具：

- `querySportRecords`：活动列表和筛选
- `getActivityDetail`：单次活动详情
- `queryActivityLapData`：活动 lap/分段
- `queryCustomActivityLapData`：活动内指定时间窗口
- `downloadActivityFitFiles`：下载 FIT 文件
- `queryActivityFitFileDownloadUrls`：获取 FIT 下载链接
- `queryFitnessAssessmentOverview`：VO2max、阈值配速、比赛预测

## 远程服务器迁移步骤

### 1. 准备服务器

```bash
git clone <this-repo-url> sport-analysis
cd sport-analysis
```

安装 Node.js 18+ 和官方 CLI：

```bash
npm install -g coros-mcp
coros-mcp --help
```

如果服务器还需要跑本地 Python MCP 或 lap 导出脚本，再安装 Python 3.11+ 并执行：

```bash
scripts/bootstrap.sh
```

### 2. 完成 COROS OAuth

在服务器执行：

```bash
coros-mcp login-start
```

把输出的 URL 复制到浏览器打开，完成 COROS 授权。

回到服务器：

```bash
coros-mcp login-finish
coros-mcp list-tools --refresh
```

确认至少能看到：

```text
querySleepData
querySleepHrv
querySportRecords
getActivityDetail
queryActivityLapData
```

### 3. 验证 sleep 和训练数据

把下面示例里的日期替换成实际查询范围，格式为 `yyyyMMdd`。

```bash
coros-mcp call-tool \
  --tool querySleepData \
  --arguments-json '{"startDate":"20260621","endDate":"20260628","days":7,"timezone":"Asia/Shanghai"}'
```

```bash
coros-mcp call-tool \
  --tool queryTrainingLoadAssessment \
  --arguments-json '{"days":7}'
```

```bash
coros-mcp call-tool \
  --tool querySportRecords \
  --arguments-json '{"startDate":"20260621","endDate":"20260628","sportTypeCodes":[100,101,102,103],"minDistanceKm":null,"maxDistanceKm":null,"minDurationMinutes":null,"maxDurationMinutes":null,"maxAveragePace":null,"locationKeyword":null,"limit":20,"timezone":"Asia/Shanghai"}'
```

### 4. 不迁移本地缓存

默认不迁移这些文件：

```text
data/cache/cache.db
data/exports/*
~/.config/coros-mcp/auth.enc
```

原因：

- `data/cache/cache.db` 是本地 Python MCP 的缓存，不应作为远程主数据源
- `data/exports/*` 是分析产物，可重新生成
- `auth.enc` 可能和机器环境绑定，跨机器复制不可靠

如果确实需要历史缓存，可以手动复制 `data/cache/cache.db` 到远程服务器。但这只是性能优化，不是数据迁移的核心。

### 5. 服务器上的数据边界

推荐保留：

```text
README.md
scripts/
patches/
分析脚本
报告模板
```

允许服务器本地生成但不提交：

```text
data/cache/cache.db
data/exports/
*.fit
*.csv
*.json
```

必须保密：

```text
~/.coros-mcp-skill-gateway-ts/
.env
COROS token
```

## 本地 Python MCP

本仓库仍保留 [cygnusb/coros-mcp](https://github.com/cygnusb/coros-mcp) 的本地集成，用于需要本地缓存或自定义 lap 行为的情况。

当前固定上游版本：

- upstream: `https://github.com/cygnusb/coros-mcp`
- commit: `9f224cfeb72282f9c18ea5c20f7cc9ebb74c37e1`
- local checkout: `vendor/coros-mcp`
- local venv: `.venv`

### 安装

```bash
scripts/bootstrap.sh
```

如果系统默认 Python 版本低于 3.11：

```bash
PYTHON_BIN=/path/to/python3.12 scripts/bootstrap.sh
```

`bootstrap.sh` 会：

1. clone 或更新 `vendor/coros-mcp` 到固定 commit
2. 应用 `patches/coros-mcp-mobile-auth-mode.patch`
3. 创建 `.venv`
4. 用 editable 模式安装 `coros-mcp[dev]`

### 本地账号配置

仅在使用本地 Python MCP 时需要 `.env`：

```bash
cp .env.example .env
```

示例：

```text
COROS_EMAIL=你的 COROS 邮箱
COROS_PASSWORD=你的 COROS 密码
COROS_REGION=eu
COROS_TIMEZONE=8
COROS_MOBILE_AUTH_MODE=existing
```

`.env` 不应提交。

### 本地认证策略

默认只做 Web API 认证：

```bash
scripts/coros-auth-web
```

检查认证状态：

```bash
scripts/coros auth-status
```

清除本地 token：

```bash
scripts/coros auth-clear
```

### Mobile Auth 保护

本地 Python MCP 的 sleep 阶段数据来自 COROS mobile API。mobile 登录可能导致手机 COROS App 会话失效，所以本仓库加了 `COROS_MOBILE_AUTH_MODE`：

| 模式 | 行为 | 建议 |
| --- | --- | --- |
| `off` | 完全不使用 mobile token | 最保守 |
| `existing` | 只使用已经存在的 mobile token，不刷新、不重新登录 | 本项目默认 |
| `refresh` | 允许 replay 已存 mobile payload，不使用 `.env` 账号密码 fresh login | 谨慎 |
| `auto` | 上游默认行为，可能用 `.env` 账号密码发起 mobile login | 不推荐，可能挤掉手机 App |

迁移到远程服务器后，sleep 推荐走官方远程 MCP 的 `querySleepData` 和 `querySleepHrv`，不要依赖本地 Python MCP 的 mobile auth。

## 接入 MCP Client

### 官方远程 MCP

支持远程 MCP URL 的客户端可以直接添加地区 URL：

```text
https://mcpcn.coros.com/mcp
https://mcpus.coros.com/mcp
https://mcpeu.coros.com/mcp
```

认证方式选择 OAuth。

ChatGPT 等平台按产品界面添加 MCP URL 即可。服务器上使用 npm CLI 时，`coros-mcp login-start/login-finish` 会完成同类 OAuth 授权。

### 本地 Python MCP

如果仍要把本地 Python MCP 接入 Codex：

```bash
/Applications/Codex.app/Contents/Resources/codex mcp add coros -- /Users/zzzgry/Documents/运动分析/scripts/coros-mcp-serve
```

查看：

```bash
/Applications/Codex.app/Contents/Resources/codex mcp get coros
```

删除：

```bash
/Applications/Codex.app/Contents/Resources/codex mcp remove coros
```

Claude Desktop / 其他本地 MCP client：

```json
{
  "mcpServers": {
    "coros": {
      "command": "/absolute/path/to/sport-analysis/scripts/coros-mcp-serve"
    }
  }
}
```

## 目录结构

```text
.
├── README.md
├── .env.example
├── scripts/
│   ├── bootstrap.sh             # 本地 Python MCP 安装/复现
│   ├── coros                    # 本地 Python coros-mcp CLI 包装器
│   ├── coros-auth-web           # 本地 Web-only 认证
│   ├── coros-mcp-serve          # 本地 MCP server 启动命令
│   ├── coros-sync               # 本地缓存同步
│   ├── analyze-activity-laps    # lap 导出包装器，使用项目 .venv
│   └── analyze_activity_laps.py # 单次活动 lap/分段导出实现
├── patches/
│   └── coros-mcp-mobile-auth-mode.patch
├── data/
│   ├── cache/                   # 可选本地 SQLite 缓存，默认不入 git
│   └── exports/                 # 分析导出结果，默认不入 git
└── vendor/
    └── coros-mcp/               # 可选 vendored Python MCP server
```

## Lap / 分段 / 间歇分析

官方远程 MCP 已提供：

- `queryActivityLapData`
- `queryCustomActivityLapData`
- `getActivityDetail`
- `downloadActivityFitFiles`

如果官方返回字段已经足够，优先使用官方远程 MCP。

### Lap 数据实测结论

已用两条跑步活动对比官方远程 MCP 和本地 Python MCP：

| 场景 | 官方远程 `queryActivityLapData` | 本地 Python `get_activity_detail` |
| --- | --- | --- |
| 普通 10K | 保留 `type=2` 1km lap、`type=11` 5km、`type=12` 10km、`type=-1` 总览 | 同样保留，并提供原始 `lapItemList` |
| 带短冲/分段活动 | 保留 `type=10` 分段组、`type=2` 自动/手动混合 lap、`type=11` 汇总、`type=-1` 总览 | 同样保留，并提供更多原始字段 |

结论：

- 远程 `queryActivityLapData` 可以承担大部分跑步 lap 分析。
- 远程 `getActivityDetail` 只返回活动摘要，不适合做 lap 分析。
- 本地 Python MCP 仍然是原始数据复核路径，尤其适合复杂间歇、非跑步运动、或字段级排查。

远程 lap 数据已经包含常用分析字段：

- `distance`
- `time`
- `totalLength`
- `avgPace`
- `avgPower`
- `avgHr`
- `maxHr`
- `groundTime`
- `avgCadence`
- `maxCadence`
- `strideRatio`
- `strideHeight`
- `avgStrideLength`
- `elevGain`
- `totalDescent`
- `adjustedPace`

本地原始数据额外更完整，常见差异包括：

- 每个 lap 的 `startTimestamp` / `endTimestamp`
- `minHr`
- `maxSpeed`
- `calories`
- `totalCadence`
- `rowIndex`
- `mode`
- `avgGrade` / `maxGrade`
- `zoneList`
- `trackClimbInfo`
- `weather`
- `sportFeelInfo`
- 原始 `summary`

因此，迁移到远程服务器后，不需要默认保存本地运动数据库；但建议保留本地 Python MCP 脚本作为“需要原始字段时临时拉取”的备用路径。

本地 Python MCP 的优势是当前仓库做过一个关键调整：

- `get_activity_detail(activity_id, sport_type, preserve_all_laps=True)` 默认保留所有 lap
- 不会默认合并相邻且内容相同的 lap
- 1 km 自动 lap、跑步间歇 work/recovery、骑行分段都能逐段分析

### 导出单次活动 lap 表

使用本地 Python MCP 脚本：

```bash
scripts/analyze-activity-laps \
  --activity-id 469901014965714948 \
  --sport-type 100 \
  --format md
```

可选格式：

```bash
scripts/analyze-activity-laps --activity-id 469901014965714948 --sport-type 100 --format csv
scripts/analyze-activity-laps --activity-id 469901014965714948 --sport-type 100 --format json
```

默认输出到：

```text
data/exports/activity_<activity_id>_laps.<format>
```

导出脚本会：

- 保留每个 lap
- 展开 `lapItemList`
- 生成标准列：距离、时长、配速、速度、平均/最大心率、功率、踏频
- 同时保留原始 `lap.*` 和 `item.*` 字段，方便后续按真实 COROS 字段微调

## 适合问 Codex 的分析问题

拿到 MCP 数据后，可以直接问：

- 最近 4 周 HRV、静息心率、训练负荷是否显示疲劳累积？
- 最近 2 周高强度训练后，第二天 HRV 和静息心率有什么变化？
- 找出本月所有跑步的 1 km lap，比较配速衰减和心率漂移。
- 分析最近一次间歇训练每组 work/recovery 的配速、心率恢复和功率稳定性。
- 骑行活动里每个 lap 的平均功率、NP、心率是否匹配目标区间？
- 结合 sleep、sleep HRV、训练负荷和膝盖备注，安排下一周训练。

## 更新本地 Python 上游

如果要升级 `cygnusb/coros-mcp`：

```bash
git -C vendor/coros-mcp fetch origin
git -C vendor/coros-mcp checkout <new-commit>
git -C vendor/coros-mcp apply ../../patches/coros-mcp-mobile-auth-mode.patch
.venv/bin/python -m pip install -e "vendor/coros-mcp[dev]"
```

然后至少跑：

```bash
PYTHONPATH="$PWD/vendor/coros-mcp" .venv/bin/pytest vendor/coros-mcp/tests/test_mobile_auth_mode.py vendor/coros-mcp/tests/test_compact_activity.py
scripts/coros help
```

如果补丁冲突，优先保留两个项目约束：

1. 默认不 fresh mobile login
2. `get_activity_detail` 默认保留全部 lap

## 故障排查

### `coros-mcp list-tools` 提示没有 token

先登录：

```bash
coros-mcp login-start
coros-mcp login-finish
```

### 远程服务器没有浏览器

使用 `login-start` 输出 URL，在本地浏览器打开。完成授权后，在服务器执行 `login-finish`。

### 官方远程 MCP sleep 查询失败

检查：

- `coros-mcp list-tools --refresh` 是否能看到 `querySleepData`
- token 是否过期，必要时 `coros-mcp logout` 后重新登录
- 日期参数是否是 `yyyyMMdd`
- `timezone` 是否传 `Asia/Shanghai`

### 本地 Python MCP 的 `get_sleep_data` 失败

这是预期风险。默认 `COROS_MOBILE_AUTH_MODE=existing` 不会 fresh mobile login。sleep 优先改用官方远程 MCP：

```bash
coros-mcp call-tool --tool querySleepData --arguments-json '{"startDate":"20260621","endDate":"20260628","days":7,"timezone":"Asia/Shanghai"}'
```

### 活动详情没有 lap

确认 `sportType` 使用的是活动列表返回的数值，例如跑步通常是 `100`。如果 sport type 不匹配，COROS 可能返回空详情或错误。

### 不想在服务器保留分析数据

定期清理：

```bash
rm -f data/cache/cache.db
rm -f data/exports/*
```

不要删除：

```text
~/.coros-mcp-skill-gateway-ts/
```

除非你准备重新登录。
