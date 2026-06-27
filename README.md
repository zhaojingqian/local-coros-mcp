# COROS 运动数据分析工作区

这个项目把 [cygnusb/coros-mcp](https://github.com/cygnusb/coros-mcp) 接入到本地 Codex/COROS 分析工作流里，用来读取 COROS Training Hub 的日常指标、活动列表、单次活动详情和训练日历，并重点支持每个 lap/分段/间歇的分析。

当前集成固定的上游版本：

- upstream: `https://github.com/cygnusb/coros-mcp`
- commit: `9f224cfeb72282f9c18ea5c20f7cc9ebb74c37e1`
- local checkout: `vendor/coros-mcp`
- local venv: `.venv`

## 目录结构

```text
.
├── README.md
├── .env.example
├── scripts/
│   ├── bootstrap.sh             # 新设备安装/复现
│   ├── coros                    # coros-mcp CLI 包装器
│   ├── coros-auth-web           # Web-only 认证，默认推荐
│   ├── coros-mcp-serve          # MCP server 启动命令
│   ├── coros-sync               # 本地缓存同步
│   ├── analyze-activity-laps    # lap 导出包装器，使用项目 .venv
│   └── analyze_activity_laps.py # 单次活动 lap/分段导出实现
├── patches/
│   └── coros-mcp-mobile-auth-mode.patch
├── data/
│   ├── cache/                   # 项目本地 SQLite 缓存，默认不入 git
│   └── exports/                 # 导出的 lap/分析结果，默认不入 git
└── vendor/
    └── coros-mcp/               # vendored MCP server
```

## 第一次安装

本机已完成安装。如果换一台设备，从这个仓库根目录执行：

```bash
scripts/bootstrap.sh
```

要求：

- Python 3.11+。如果系统默认 `python3` 版本太低，可以显式指定：

```bash
PYTHON_BIN=/path/to/python3.12 scripts/bootstrap.sh
```

`bootstrap.sh` 会做这些事：

1. clone 或更新 `vendor/coros-mcp` 到固定 commit；
2. 应用 `patches/coros-mcp-mobile-auth-mode.patch`；
3. 创建 `.venv`；
4. 用 editable 模式安装 `coros-mcp[dev]`。

## 配置账号

复制配置示例：

```bash
cp .env.example .env
```

填写：

```text
COROS_EMAIL=你的 COROS 邮箱
COROS_PASSWORD=你的 COROS 密码
COROS_REGION=eu
COROS_TIMEZONE=8
COROS_MOBILE_AUTH_MODE=existing
```

`COROS_REGION` 可选值通常是 `eu`、`us`、`asia`、`cn`。如果登录失败，先确认你的 COROS Training Hub 区域。

`.env` 已被 `.gitignore` 忽略，不要提交。

## 认证策略

默认只做 Web API 认证：

```bash
scripts/coros-auth-web
```

这个命令等价于：

```bash
coros-mcp auth-web
```

它只拿 Training Hub web token，不做 mobile API 登录，因此不会因为本项目认证而把手机上的 COROS App 挤下线。

检查认证状态：

```bash
scripts/coros auth-status
```

清除本机 token：

```bash
scripts/coros auth-clear
```

### Mobile Auth 保护

上游 `coros-mcp` 的睡眠阶段数据来自 COROS mobile API。mobile 登录可能导致手机 COROS App 会话失效，所以本项目加了 `COROS_MOBILE_AUTH_MODE`：

| 模式 | 行为 | 建议 |
| --- | --- | --- |
| `off` | 完全不使用 mobile token | 最保守 |
| `existing` | 只使用已经存在的 mobile token，不刷新、不重新登录 | 本项目默认 |
| `refresh` | 允许 replay 已存 mobile payload，不使用 `.env` 账号密码 fresh login | 谨慎 |
| `auto` | 上游默认行为，可能用 `.env` 账号密码发起 mobile login | 不推荐，可能挤掉手机 App |

因此，默认情况下：

- 可以分析日常训练指标、活动、活动详情、每个 lap；
- `get_sleep_data` 如果没有可用 mobile token，会返回 mobile token 缺失相关错误；
- 不会为了睡眠阶段数据偷偷执行 mobile login。

## 接入 Codex MCP

本机注册命令：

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

`scripts/coros-mcp-serve` 会切到项目根目录，并默认设置：

```text
COROS_MOBILE_AUTH_MODE=existing
COROS_CACHE_DB=data/cache/cache.db
```

所以即使 MCP client 调用 `get_sleep_data`，也不会自动 fresh mobile login，并且缓存默认写到当前项目的 `data/cache/cache.db`。

这些 wrapper 还会显式设置 `PYTHONPATH=vendor/coros-mcp`。这样即使项目路径包含中文，Python editable install 的 `.pth` 没有生效，也能稳定找到 `coros_mcp` 包。

### Claude Desktop / 其他 MCP Client

可以把 command 指到同一个 wrapper：

```json
{
  "mcpServers": {
    "coros": {
      "command": "/Users/zzzgry/Documents/运动分析/scripts/coros-mcp-serve"
    }
  }
}
```

迁移到其他机器时，把路径换成新机器上的项目绝对路径。

## 常用命令

查看 CLI：

```bash
scripts/coros help
```

启动 MCP server：

```bash
scripts/coros-mcp-serve
```

同步缓存：

```bash
scripts/coros-sync --from 20250101
```

查看缓存覆盖：

```bash
scripts/coros cache-status
```

注意：上游 `sync` 会尝试同步 daily、sleep、activities 三类数据。在默认 `COROS_MOBILE_AUTH_MODE=existing` 下，如果没有 mobile token，sleep 部分可能报错，但 daily 和 activities 仍可同步。

## MCP 工具使用重点

常用读数据工具：

- `check_coros_auth`：检查 web/mobile token 状态。
- `get_daily_metrics`：HRV、静息心率、训练负荷、负荷比、VO2max、阈值、体能水平等。
- `list_activities`：按日期列活动摘要。
- `get_activity_detail`：单次活动详情，包含 `lapList`、`lapItemList`、心率区间、功率区间等。
- `get_cache_status`：本地 SQLite 缓存覆盖范围。
- `sync_coros_data`：回填缓存。

训练计划/模板工具也可用，但这些会写入 COROS：

- `save_workout_template`
- `schedule_workout`
- `schedule_strength_workout`
- `schedule_workout_template`
- `remove_scheduled_workout`

写入型工具使用前应明确确认日期、运动类型、强度目标和是否是一锤子训练。

## Lap / 分段 / 间歇分析

本项目对上游 MCP 做了一个关键调整：

- `get_activity_detail(activity_id, sport_type, preserve_all_laps=True)` 默认保留所有 lap；
- 不会默认合并相邻且内容相同的 lap；
- 这样 1 km 自动 lap、跑步间歇的 work/recovery、骑行分段都能逐段分析。

典型工作流：

1. 先列活动，拿到 `activity_id` 和 `sport_type`：

```text
用 coros MCP list_activities 查询 20260601 到 20260627 的跑步/骑行。
```

2. 再取活动详情：

```text
用 coros MCP get_activity_detail，activity_id=上一步的活动 ID，sport_type=上一步的 sport_type，preserve_all_laps=true。
```

3. 做 lap 分析时重点看：

- `lapList`：每个 lap/分段；
- `lapItemList`：lap 内的细分项，间歇训练可能一组里有多个 item；
- 常见字段：`distance`、`duration`、`avgHr`、`maxHr`、`avgPower`、`normalizedPower`、`cadence`、爬升相关字段。

### 导出单次活动 lap 表

用脚本直接导出：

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

- 保留每个 lap；
- 展开 `lapItemList`；
- 生成标准列：距离、时长、配速、速度、平均/最大心率、功率、踏频；
- 同时保留原始 `lap.*` 和 `item.*` 字段，方便后续按真实 COROS 字段微调。

## 适合问 Codex 的分析问题

拿到 MCP 数据后，可以直接问：

- 最近 4 周 HRV、静息心率、训练负荷是否显示疲劳累积？
- 最近 2 周高强度训练后，第二天 HRV 和静息心率有什么变化？
- 找出本月所有跑步的 1 km lap，比较配速衰减和心率漂移。
- 分析最近一次间歇训练每组 work/recovery 的配速、心率恢复和功率稳定性。
- 骑行活动里每个 lap 的平均功率、NP、心率是否匹配目标区间？
- 基于最近训练负荷和恢复状态，安排下一周训练。

## 本地数据位置和迁移

coros-mcp 的 token 不在项目里，缓存默认在项目里：

- token fallback file: `~/.config/coros-mcp/auth.enc`
- SQLite cache: `data/cache/cache.db`
- macOS Keychain：如果可用，也会存一份 token

迁移到新设备有两种方式：

1. 推荐：只迁移本项目，重新运行 `scripts/bootstrap.sh` 和 `scripts/coros-auth-web`，然后重新 sync。
2. 进阶：把 `data/cache/cache.db` 一起迁移作为历史缓存；token 建议重新认证，不建议跨机器复制。

`auth.enc` 是机器绑定加密，复制到另一台机器通常不能直接解密。

## 更新上游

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

1. 默认不 fresh mobile login；
2. `get_activity_detail` 默认保留全部 lap。

## 故障排查

### Python 版本太低

`coros-mcp` 要求 Python 3.11+。macOS 自带 `python3` 可能是 3.9。使用：

```bash
PYTHON_BIN=/path/to/python3.12 scripts/bootstrap.sh
```

### get_sleep_data 失败

默认设计如此。睡眠阶段需要 mobile API，但本项目默认不自动 mobile login，避免挤掉手机 App。日常训练指标和活动 lap 分析不受影响。

### 认证失败

检查：

- `COROS_EMAIL` / `COROS_PASSWORD` 是否正确；
- `COROS_REGION` 是否匹配你的账号；
- 是否可以登录 COROS Training Hub 网页；
- 重新运行 `scripts/coros-auth-web`。

### 活动详情没有 lap

先确认 `get_activity_detail` 的 `sport_type` 使用的是 `list_activities` 返回的 `sport_type`。如果 sport type 不对，COROS API 可能返回空详情或错误。

### Codex 看不到 coros 工具

检查 MCP 注册：

```bash
/Applications/Codex.app/Contents/Resources/codex mcp list
/Applications/Codex.app/Contents/Resources/codex mcp get coros
```

如果没有，重新执行：

```bash
/Applications/Codex.app/Contents/Resources/codex mcp add coros -- /Users/zzzgry/Documents/运动分析/scripts/coros-mcp-serve
```
