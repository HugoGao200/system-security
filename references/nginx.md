# Nginx 安全响应头与文件防护

## 配置方式

- [security-http.conf](../assets/nginx/security-http.conf) 在 `http` 里加载一次，基于规范化路径标记隐藏文件、危险扩展名和 ACME Token 路径。
- [security-server.conf](../assets/nginx/security-server.conf) 在对外业务 `server` 中加载，放在其他 server 级 `rewrite` 或 `return` 之前，命中后统一返回 404。
- [security-headers.conf](../assets/nginx/security-headers.conf) 提供基础响应头。按站点 HTTPS 和子域情况启用 [security-hsts.conf](../assets/nginx/security-hsts.conf)。
- [security-uploads.conf](../assets/nginx/security-uploads.conf) 用于允许公开读取的静态上传文件。将 `/uploads/` 与 `root` 对应到实际目录。私有文件通过有对象授权的下载入口提供。

```nginx
http {
    include /etc/nginx/security/security-http.conf;

    server {
        # 在实际业务 vhost 保留项目的 listen、TLS、server_name 和上游设置。
        include /etc/nginx/security/security-headers.conf;
        # HTTPS 及子域验证通过后启用。
        # include /etc/nginx/security/security-hsts.conf;
        include /etc/nginx/security/security-server.conf;

        # 按项目需要配置公开上传目录。
        # include /etc/nginx/security/security-uploads.conf;
    }
}
```

将示例路径映射到项目真实路径。默认拦截隐藏路径、脚本、源码映射、备份、证书密钥及构建元数据，包括 `go.mod` 和 `go.sum`。合法 `.json` URL 和压缩包下载须逐条审查路径、方法、认证、渠道归属和对象权限，再增加最小例外及验证。私钥、配置和备份放在 Web 根目录之外。签名下载地址校验对象权限、有效期和渠道绑定。

## 安全响应头

- 基础模板在 `server` 层使用 `always`，覆盖正常响应和错误页。验证 `nosniff`、`SAMEORIGIN`、`strict-origin-when-cross-origin` 及关闭摄像头、麦克风、定位、支付、USB 的 `Permissions-Policy`。需要嵌入或使用相关浏览器能力的路由按实际需求缩小例外。
- 当前层定义 `add_header` 时，默认只使用当前层的这组指令。在这些 `location`、错误页与内部重定向位置补同一份公共 include。Nginx 1.29.3 及以上可评估 `add_header_inherit merge;`。验证最终响应缺失和同名重复头，以及上游或 CDN 是否也设置。
- HTTPS 重定向由 HTTP 入口负责。HSTS 在已验证的 HTTPS 入口启用。使用一年 `max-age` 和 `includeSubDomains` 前，确认域名及所有子域具备可持续的 HTTPS。仅覆盖当前域名时省略 `includeSubDomains`。
- COOP/CORP 的 `same-origin` 默认保留为注释。先验证跨域资源、弹窗与身份登录流程，再按路由需求启用。CSP 先用 Report-Only，配置受控的报告接收端并验证真实页面依赖，再启用强制策略。将 `default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'self'` 作为起点，按实际资源来源收敛策略。CSP 与 SEC-008 的输出编码和净化一起验收。

## ACME HTTP-01

需要 HTTP-01 时，在公网 80 的重定向站点加载 [security-acme.conf](../assets/nginx/security-acme.conf)，为挑战提供独立 Web 根目录。`^~` 挑选挑战前缀，内部只响应合法 Token 路径上存在的文件，限 GET/HEAD。其他路径在各自 `location` 中拦截或重定向，使挑战请求先完成 location 匹配。

```nginx
server {
    listen 80;
    server_name example.com;
    root /var/lib/acme;

    include /etc/nginx/security/security-headers.conf;
    include /etc/nginx/security/security-acme.conf;

    location / {
        include /etc/nginx/security/security-server.conf;
        return 301 https://example.com$request_uri;
    }
}
```

从公网验证实际挑战文件、无效或不存在的 Token、`.well-known` 下其他路径和常规 HTTPS 跳转。证书工具的 webroot 与 Nginx 配置使用同一路径。

## 修正原有 location 规则

- `composer.json`、`Dockerfile`、`requirements.txt` 等已经是完整文件名，分别按完整名称匹配，避免在分组后再次要求扩展名。
- 隐藏文件规则已覆盖 `.env` 及其后缀、`.git`、`.svn` 和路径中嵌套的隐藏目录。
- `return 404` 统一直接返回，防护位置保留结构化元数据日志并限制采样量，查询参数不进入默认访问日志。
- 正则 location 按出现顺序匹配，精确 location 与 `^~` 等会影响匹配流程。将统一拦截放入 server rewrite 阶段，避免只靠通用 `location /` 前面的排列。
- `/uploads/` 和其他 `^~` 静态目录继续经过 server 级文件拦截。静态上传目录关闭目录索引，静态 location 只读取实际文件，并核对该 location 内的实际内容处理器。
- 检查已有 `error_page`、内部重定向、rewrite、命名 location、`alias`、`try_files`、Ingress 与 CDN，避免拦截结果被重新转给应用或静态目录。内部改写生成的新路径需要额外检查最终资源目标。

样例 `if` 仅执行 `return`。`map` 检查规范化 `$uri`，扩展名规则覆盖文件名后的额外路径。应用、CDN 与 Nginx 的解码次数必须一致，验证百分号编码、双重编码、分号路径、大小写和路径穿越。未知路径的业务 fallback 不得变为任意文件读取。

## 上线与验收

可使用 [Nginx 本地回归脚本](../scripts/verify_nginx.py) 验证 Skill 自带规则，运行命令及实际项目测试边界见 [测试方法](testing-methods.md)。

1. 使用完整有效配置运行 `nginx -t`，包含实际 Nginx 版本、模块与全部 include。
2. 在隔离环境验证拒绝路径、正常资源、认证 API、精确 location 和 `^~` location，记录响应状态与正文摘要。
3. 检查正常、重定向和 4xx/5xx 响应的安全头，核对上传路径、日志、合法 `.json` 与下载兼容性。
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
/assets/app.js.map
/go.mod
/go.sum
/uploads/script.php
/uploads/.env
/uploads/archive.zip
/%2eenv
/public/../.env
```

正常资源验证至少包含 `/`、`/health`、`/assets/app.js`、`/assets/app.css`、`/images/logo.png` 与项目实际 API。通过 API 的 JSON Content-Type 不受 URL 扩展名规则影响，URL 本身以 `.json` 结尾则按默认策略拦截。

## 参考依据

- location 的优先级、规范化 URI 与内部路由参考 Nginx 官方说明。[HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html#location)
- server 级 rewrite 阶段及仅返回状态的使用方式参考官方说明。[HTTP Rewrite Module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html)
- 安全响应头、`always` 与继承行为参考 Nginx 官方说明。[HTTP Headers Module](https://nginx.org/en/docs/http/ngx_http_headers_module.html#add_header)
