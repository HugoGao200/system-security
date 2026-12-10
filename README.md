# system-security · 系统安全基线

`system-security` 是一个 Codex Skill，用于设计、实施和审查后台管理、对外业务 API、合作方回调与出站请求的安全控制。它用 `SEC-001` 至 `SEC-031` 标识安全要求，并用测试证据和 P0～P4 风险等级支持发布验收。 [完整基线](SKILL.md)

## 主要内容

| 范围 | 内容 | 文档 |
| --- | --- | --- |
| 登录与敏感操作 | 独立双因子认证。登录、二次认证和其他账号密码校验共用账号失败状态，达到阈值立即封禁。覆盖改密后的会话撤销与审计日志脱敏。 | [认证与日志](references/identity-audit.md) |
| Nginx 与入口防护 | 安全响应头、HSTS、CSP、ACME、隐藏文件与源码映射拦截、敏感文件保护、上传目录禁执行。 | [Nginx 配置](references/nginx.md) |
| 客户端 IP 与可信代理 | 防止伪造来源，覆盖直连、WAF、多级代理和 IPv6。IP 黑白名单、限流与日志共用识别结果。 | [客户端 IP](references/client-ip.md) |
| 对外 API 与渠道隔离 | 请求、响应及回调的签名与加密，防重放，渠道 IP 白名单、归属校验和出站地址限制。 | [API 安全](references/api-security.md) |
| 应用与数据 | 注入防护、字段授权、文件上传与下载、重要资产数据库加密。 | [应用安全](references/application-security.md) · [资产加密](references/asset-encryption.md) |
| 安全审查与上线 | 脱敏错误响应、HTTP 500 与高风险异常告警、依赖漏洞匹配和发布门禁。每次漏洞扫描交付 PDF 报告。 | [错误响应](references/error-responses.md) · [异常告警](references/operations-security.md#http-500-与高风险异常响应) · [AVD 扫描](references/avd-scanning.md) · [发布门禁](references/severity-release.md) · [PDF 报告](references/vulnerability-report.md) |

## 安装与使用

使用已获得仓库访问权限的 GitHub 账号登录 `gh`。首次安装时，将仓库克隆到 Codex 识别的技能目录。

```bash
mkdir -p ~/.agents/skills
gh repo clone HugoGao200/system-security ~/.agents/skills/system-security
```

在 Codex 中打开要审查的项目，显式调用 `$system-security` 并写明范围，例如：

```text
使用 $system-security 审查当前项目的后台登录、敏感操作和 Nginx 配置。
按 SEC 编号列出证据、验证结果和待确认项。
```

项目应明确账号封禁的阈值、统计窗口和解封条件。验证结果按照通过、失败、待验证或不适用记录，并附请求响应或脱敏日志。 [验收清单](references/verification.md)

## 验证 Nginx 模板

在仓库根目录运行，需本机安装 Python 3.9+ 和 Nginx。

```bash
python3 scripts/verify_nginx.py --nginx nginx --output /tmp/system-security-nginx.json
```

脚本启动监听 `127.0.0.1` 的临时 Nginx，检查安全响应头、文件拦截、上传目录、ACME 和正常路由，生成 JSON 报告。上线验收使用实际的完整配置、代理链和 HTTPS 入口。 [测试方法](references/testing-methods.md)

## 维护规范

在 `SKILL.md` 中维护 SEC 编号和适用范围，在 `references/` 中补充详细要求及验收用例。可复用的 Nginx 配置在 `assets/nginx/`，回归脚本在 `scripts/`。提交前核对规范、测试方法与验收清单是否一致。
