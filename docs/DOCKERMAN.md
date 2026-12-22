# 恢复刷机前的 DockerMan 界面

固件恢复设备原来使用的 Lua/CBI DockerMan。入口仍是“Docker”，包含配置、概览、容器、镜像、网络、存储卷和事件页；保留原有容器创建、控制台、文件、日志等界面与简体中文翻译。

只替换 `luci-app-dockerman` 和 `luci-lib-docker` 两个包，其他 LuCI 源仍使用项目的锁定版本。Docker Engine、Compose 和已有容器数据不因这项界面恢复而降级或迁移。

## 固定源与许可证

两个包取自 [immortalwrt/luci 的固定提交](https://github.com/immortalwrt/luci/tree/af8a35c38a548a5319349e3ff8ff70820bb0a4b3)：

| 项目目录 | 上游目录 | 固定包版本 |
| --- | --- | --- |
| `package/luci-app-dockerman` | `applications/luci-app-dockerman` | `0.5.13.20241008-r3` |
| `package/luci-lib-docker` | `collections/luci-lib-docker` | `26.005.68630~af8a35c-r2` |

全部 72 个包源文件已随仓库保存，不在构建时追踪上游分支。各包的 `UPSTREAM.json` 记录来源路径与上游 Git blob SHA-1；测试会重新核对每个文件。除下述本地适配外，文件与该提交逐字节一致；修改过的 Lua 文件另记录修改说明与本地 SHA-256。

两个 Makefile 把相对的 `../../luci.mk` 改成当前构建树的 `$(TOPDIR)/feeds/luci/luci.mk`，显式固定包版本及 release，避免本仓库的提交时间改变库版本。应用原有的 `+luci-compat` 依赖保留。应用 r2 另修复 `containers.lua` 对无标签镜像的显示及服务连接失败的处理，详见下节。

包 Makefile 声明 AGPL-3.0，部分文件有 Apache-2.0 的独立声明，均保留原作者信息。各包保留上游仓库根目录的 Apache `LICENSE` 和 `NOTICE`，并附 AGPL-3.0 完整文本 `COPYING`。后者来自 [SPDX license-list-data v3.25.0](https://github.com/spdx/license-list-data/blob/v3.25.0/text/AGPL-3.0-only.txt)，SHA-256 也写在源记录中。

## Docker 29 API 核对

应用 r3 与库 r2 支持 Docker 29 返回的 JSON Lines 事件流。按行解析单条和多条事件，缺少 Actor 或 Attributes 时保留其他信息。Docker 接口上线时清理 LuCI 的菜单索引缓存，避免启动早期只生成配置页入口。

此版本的 Lua 库在 `options.version` 中留下了 `v1.40` 默认值，但 HTTP 请求生成器从未使用它。实际发出的路径是 `/containers/json`、`/info`、`/images/json` 等，没有 `/v1.40` 或 `/v1.41` 前缀。因此没有机械修改这个未使用的字段，也没有改动界面来规避 API 问题。

[Docker 29.1.1 的版本中间件](https://github.com/moby/moby/blob/docker-v29.1.1/daemon/server/middleware/version.go) 明确把未指定版本的请求设为服务器默认 API，再检查服务器支持的版本范围。该行为不会触发“客户端 API 低于 1.44”的拒绝。

镜像构建中间层或未标记镜像可以同时返回空的 `RepoTags` 和 `RepoDigests`；容器列表还可能引用未出现在本次镜像列表中的镜像。原容器页假定无标签时一定存在 `RepoDigests[1]`，会在 `containers.lua:80` 对 nil 调用 `gsub`，导致整个页面 HTTP 500。r2 优先显示有效标签，其次显示 digest 中的仓库名；均不存在时保留容器记录的镜像引用或 ImageID。此修复无需删除镜像、容器或更改网络模式。

Docker 服务停止或正在重启时，原 Lua 客户端的 socket 连接失败对象把错误码 497 放在 `headers.code`，没有顶层 `code`。容器页的三个列表请求原先直接比较 `res.code < 300`，会再产生 nil 比较异常。r2 在容器页加载镜像、网络和容器列表的入口核对响应类型、数值 2xx 状态及表类型正文；异常时返回无操作按钮的服务不可用提示，包含可用的数值错误码，并提示检查服务及连接设置后刷新。无响应、HTTP 失败和缺失或非表类型正文也经过此分支，不会把空错误结果当成容器数据渲染。其他页面和 Lua 客户端的返回约定保持原样。

`tests/test_dockerman.py` 在 Lua 5.1 中执行完整的原始库与控制器，使用内存 socket 模拟 Docker HTTP 响应，检查实际发出的请求和 JSON/流式返回值。覆盖无版本请求、概览所需资源、创建与启动容器、文件下载回调、本地自定义 socket、远程连接配置和旧版导航入口。容器页另执行真实行映射函数，覆盖正常标签、仅 digest、空数组、缺失字段、JSON null、镜像列表缺项和 ImageID 回退。容器页还执行真实客户端的 socket 失败分支，针对三个列表加载入口逐项覆盖 HTTP 错误、缺失或非表类型正文，并覆盖无响应及独立 `errorcode`。另检查全部 Lua 文件可以解析，简体中文目录完整，固定上游源及声明的本地适配未被意外修改。

这些检查证明请求路径和 LuCI 客户端行为，不能代替设备上 Docker 29 的全部功能验收；编译、安装后的实际页面和容器操作仍需在对应设备上验证。

## 构建集成

在 feeds 安装后、项目 `package/*` 复制到 `package/custom/*` 之前，排除原 feed 的同名包链接与对应目录，避免新旧实现产生重复定义。需要排除的是 `package/feeds/luci/luci-app-dockerman`、`package/feeds/luci/luci-lib-docker`，以及锁定 feed 内对应的 `applications/luci-app-dockerman` 和 `collections/luci-lib-docker` 源目录。若该 feed 将库放在 `libs/`，也需排除同名目录。

随后使用现有项目包复制逻辑安装两个目录。保留 `CONFIG_PACKAGE_luci-app-dockerman=y`、`CONFIG_PACKAGE_luci-lib-docker=y` 与 `CONFIG_PACKAGE_luci-i18n-dockerman-zh-cn=y`。翻译仍由当前锁定的 `luci.mk` 从 `po/zh_Hans/dockerman.po` 生成，与旧版 Lua 界面配套。

验证命令（需要项目 CI 已安装的 `lupa==2.8`）：

```sh
python -m unittest discover -s tests -p 'test_dockerman.py' -v
```
