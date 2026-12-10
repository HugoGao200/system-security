# Nginx 文件与扩展名防护

## 配置方式

交付的配置拆为两个包含文件。

- [security-http.conf](../assets/nginx/security-http.conf) 包含 `map`，在 `http` 上下文加载一次。
- [security-server.conf](../assets/nginx/security-server.conf) 包含统一 404 拦截，在每个对外 `server` 中、其他 server 级 rewrite 或 return 之前加载。

```nginx
http {
    include /etc/nginx/security/security-http.conf;

    server {
        # 保留项目自己的 listen、TLS、server_name 与上游设置。
        include /etc/nginx/security/security-server.conf;

        # 在此继续配置现有 location 与业务路由。
    }
}
```

示例路径由部署流程映射到实际文件。公共入口默认阻止隐藏路径与危险扩展名，包含 `.json` 与压缩包。合法 JSON API 和下载需求须逐条审查精确路径、方法、认证、渠道归属与对象权限，再配置有记录的最小例外并追加验证。

签名下载地址仍需对象授权、过期时间与渠道绑定。含私钥、环境配置、数据库备份或其他秘密的文件迁移到 Web 根目录之外，上传区与静态资源区分离，关闭脚本执行与目录索引。

## 修正原有 location 规则

- `composer.json`、`Dockerfile`、`requirements.txt` 等已经是完整文件名，分别按完整名称匹配，避免在分组后再次要求扩展名。
- 隐藏文件规则已覆盖 `.env` 及其后缀、`.git`、`.svn` 和路径中嵌套的隐藏目录。
- `return 404` 统一直接返回，防护位置保留结构化元数据日志并限制采样量，查询参数不进入默认访问日志。
- 正则 location 按出现顺序匹配，精确 location 与 `^~` 等会影响匹配流程。将统一拦截放入 server rewrite 阶段，避免只靠通用 `location /` 前面的排列。
- 检查已有 `error_page`、内部重定向、rewrite、命名 location、`alias`、`try_files`、Ingress 与 CDN，避免拦截结果被重新转给应用或静态目录。内部改写生成的新路径需要额外检查最终资源目标。

样例 `if` 仅执行 `return`。`map` 检查规范化 `$uri`，扩展名规则覆盖文件名后的额外路径。应用、CDN 与 Nginx 的解码次数必须一致，验证百分号编码、双重编码、分号路径、大小写和路径穿越。未知路径的业务 fallback 不得变为任意文件读取。

ACME HTTP-01 会用到 `/.well-known/acme-challenge/`，默认隐藏路径策略会拦截。需要该功能时配置专用受控入口或严格格式的单用途例外，并确认 `.well-known` 下其他文件继续拒绝。

## 上线与验收

可使用 [Nginx 本地回归脚本](../scripts/verify_nginx.py) 验证 Skill 自带规则，运行命令及实际项目测试边界见 [测试方法](testing-methods.md)。

1. 使用完整有效配置运行 `nginx -t`，包含实际 Nginx 版本、模块与全部 include。
2. 在隔离环境验证拒绝路径、正常资源、认证 API、精确 location 和 `^~` location，记录响应状态与正文摘要。
3. 检查日志脱敏、采样和告警，以及业务 `.json` 与合法下载兼容性。
4. 使用项目授权的发布流程加载配置，准备配置回滚。多实例、IPv6、备用域名与源站直连入口一致执行。

最小请求集如下，默认均应为 404 且不返回目标文件正文。

```text
/.env
/.env.production
/.git/config
/nested/.secret
/data.JSON
/backup.sql
/backup.tar.gz
/backup.zip/extra
/keys/private.pem
/keys/server.key
/composer.lock
/package.json
/Dockerfile
/Dockerfile.production
/docker-compose.yml
/requirements.txt
/Gemfile
/phpinfo.php
/info.php
/test.php
/%2eenv
/public/../.env
```

正常资源验证至少包含 `/`、`/health`、`/assets/app.js`、`/assets/app.css`、`/images/logo.png` 与项目实际 API。通过 API 的 JSON Content-Type 不受 URL 扩展名规则影响，URL 本身以 `.json` 结尾则按默认策略拦截。

## 参考依据

- location 的优先级、规范化 URI 与内部路由参考 Nginx 官方说明。[HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- server 级 rewrite 阶段及仅返回状态的使用方式参考官方说明。[HTTP Rewrite Module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html)
