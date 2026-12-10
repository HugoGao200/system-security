# SEC-025 Host 注入与请求头信任边界

在边缘网关、Nginx、BFF、应用及邮件和回调生成器中共同实施。将域名路由、外部 URL 生成、缓存、转发头和协议解析纳入同一信任边界。

## 域名与协议校验

- 为每个环境配置精确的域名与允许端口集合，使用标准解析库处理大小写、IDNA、IPv6 与端口，明确尾点及默认端口策略。主机名按完整规范值匹配。
- 在业务路由前拒绝未知 Host、无效 authority、多值、重复或冲突的 Host、非法空白与控制字符，以及 userinfo 等非法主机结构。
- `allowed.example.attacker.test`、`attacker-allowed.example` 等相似名称必须无法通过允许列表。动态租户域名在后台完成所有权验证并绑定租户，变更按敏感配置管理。
- 边缘与应用共同校验 HTTP/1.1 Host、HTTP/2 或 HTTP/3 的 `:authority`，以及存在绝对 URI 的 request-target。具有冲突或歧义的组合直接拒绝。
- 按已配置路由检查 TLS SNI 与外部 authority 的一致性。TLS 在可信边缘终止时，校验经过授权的路由映射和内部转发身份。
- Nginx 为各监听地址、端口和协议配置未知域名拒绝策略，检查默认虚拟主机、IP 直连、备用域名、IPv6 与源站直连。实际 TLS 监听与证书配置一起验收。

## 转发头与来源

- Forwarded、X-Forwarded-Host、X-Forwarded-Proto、X-Original-Host 等仅由明确可信的代理按约定重建，边缘清除外部伪造值。
- 配置有限的可信代理来源和跳数，统一重复头、链顺序及多值处理。源站直接连接时按直连策略校验，外部客户端提供的转发头不能改变域名、scheme、渠道或身份判断。
- 内部上游使用固定的预期 Host，应用需要原始外部域名时使用经过边缘验证的受控元数据，继续验证其环境与租户绑定。
- 按 [SEC-031](client-ip.md) 独立计算真实源 IP。业务 IP 白名单使用该结果，固定出站目标使用受控配置。

## 链接、重定向、缓存与回源

- 密码重置、账号激活、邮件、短信、OAuth 回调、支付返回地址及绝对资源链接，从受控 canonical origin 与允许路径构造。按租户生成时从已验证身份选择对应后台配置。
- 登录后跳转、return_url 等按允许来源及路径校验，检查协议相对 URL、异常编码和嵌套跳转，输出的 Location 使用验证后的值。
- 重置令牌与已验证账号、用途、有效期及一次性状态绑定，页面限制 Referer 泄露，邮件测试通过专用接收桩确认真实目标域名。
- CDN、代理与应用缓存保持域名和租户路由一致，认证及个性化响应按策略私有缓存或关闭共享缓存。检查未纳入缓存键的转发头是否会改变可缓存内容、Location 或资源链接。
- 回源与出站目的地按受控配置选择，Host 与转发头无权提供任意网络目标。命中非法域名时，错误正文、Cookie Domain、重定向与告警内容采用受控输出。
- 明确允许方法和内容类型，使用维护中的 HTTP 解析器，拒绝冲突 Content-Length、异常 Transfer-Encoding 等存在歧义的请求，检查 HTTP/2 到 HTTP/1 转换与各代理的解析一致性。
- 响应头值按字段语法校验，限制 CR/LF 注入。日志以结构化方式记录经脱敏和限长的被拒主机及来源，避免恶意值形成新日志或输出头。

## 验收与分级

具体用例见 [Host 测试方法](testing-methods.md)。修改 DNS、代理或域名配置后重新验证实际入口。仅通过文件扩展名的 Nginx 回归时，此项保持待验证。

确认可盗取重置令牌、接管账号、跨租户读取或污染重要共享缓存时，按影响定为 P1 或更高。单项 Host 校验缺口结合可达路径、现有控制和实测影响按 [分级规则](severity-release.md) 判断。

域名、缓存与密码重置攻击面参考 OWASP WSTG 的 WSTG-INPV-17。[Testing for Host Header Injection](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/07-Input_Validation_Testing/17-Testing_for_Host_Header_Injection/)
