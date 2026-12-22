# Docker 与 firewall4

锁定 Docker 29.6.1 默认通过 legacy iptables 建立规则，导致 LuCI 提示旧版规则与 nftables 混用。本构建把 Docker 默认后端改为原生 nftables，保留 `iptables=1` 和 `ip6tables` 原有含义；没有通过关闭 Docker 防火墙或隐藏 LuCI 提示绕过问题。

`scripts/customize-docker.py` 在扫描包元数据之前修改锁定 `packages/utils/dockerd`。修改前核对源文件 SHA256 和唯一锚点，重复执行结果一致，上游漂移会停止构建。包版本为 `29.6.1-1.m28c5`，匹配 IPK 与镜像都安装同一套启动脚本、首启策略、存储/防火墙 helper 和 nft include，避免只覆盖镜像而遗漏匹配软件包。

## 默认网络策略

首次启动创建默认 `docker0` 对应的 network/zone（不存在时），随后建立三项 firewall4 策略：

- `m28c_docker_wan_guard`：WAN → Docker 拒绝，作为普通转发规则排列在 fw4 自动 DNAT 放行之前。
- `m28c_docker_to_wan`：Docker → WAN 转发。
- `m28c_docker_lan_published`：在 `forward_lan` 前部仅放行 `oifname docker0` 且 `ct status dnat` 的流量，即 LAN 访问显式发布的容器端口。

全新配置在系统首次启动、firewall 与 dockerd 服务之前生成 UCI 策略，不需要额外重载。保留升级且缺少后端设置时，迁移延后到 dockerd 的 S99 启动、fstab 挂载后，检查真实数据根，再同步运行 `fw4 check` 和 `fw4 reload`，确认策略加载成功后才启动可能自动恢复的容器；失败时保留待处理脚本并拒绝启动 Docker。锁定 OpenClash 同为 S99，排序在 dockerd 之后。正常后续启动不会重复这一迁移重载，也不执行 `nft flush ruleset` 或清空 legacy 表。已存在的同名策略，包括用户禁用或修改后的值，保持原样；已有 Docker zone 的输入策略也不覆盖。若 `network.docker` 指向非默认设备，保留原配置并要求手动设置对应策略。

## 配置兼容

普通 DockerMan/UCI 参数、代理、data-root 和自定义 DNS 都继续使用原配置生成路径。有效的 `alt_config_file` 按原逻辑直接使用，自动默认策略不会覆盖该模式；启动前会读取其中实际的 `data-root` 并进行下述存储检查，未指定时按 Docker 默认的 `/var/lib/docker` 检查，不套用 UCI 的 `/opt/docker`。备用 JSON 无法解析或 `data-root` 类型不合法时拒绝启动。保留升级的 #110 配置若缺少 `firewall_backend`，首启会在默认阻断配置、LAN/WAN zone 和网络满足条件时补为 `nftables`，同时建立策略；显式选择的其他后端保持不变。检测到已有非空 Swarm 数据、非默认设备、未转换的 legacy 限制或缺失 LAN/WAN zone 时不擅自迁移，记录日志，等待用户选择支持的后端和策略。

从 `1.m28c3` 开始，每次生成配置时先把 `/tmp/dockerd` 设置为 `0700`，权限设置失败则拒绝 start/reload，再写入可能包含代理认证信息的 `daemon.json`。这保护运行时生成目录；用户提供的备用 JSON 与 `/etc/config/dockerd` 仍由管理员管理权限，含凭据时应设为 `0600`。仓库不包含设备代理地址或凭据。Daemon 代理使用 UCI 的 `proxies.http_proxy`、`https_proxy`、`no_proxy`，属于 dockerd 拉取镜像的配置，不会自动给所有容器设置代理环境变量。

从 `1.m28c5` 开始，未显式配置 `globals.dns` 时不生成 `dns` 项，由 Docker 原生机制选择 resolver；不再从 `bip`、`docker0` 或 LAN 地址推断 DNS。显式 UCI DNS 列表和备用 JSON 继续保留，防火墙后端不改变 DNS 语义。宿主通过 `127.0.0.1` 的 dnsmasq 解析时，无需把路由器 LAN IP 固定为容器 DNS。

按 [Docker 官方 DNS 文档](https://docs.docker.com/engine/network/#dns-services)，未设置全局或容器 DNS override 时，各网络模式行为如下：

- host 模式继承宿主 `/etc/resolv.conf` 的副本，保留 `127.0.0.1`；共享宿主网络命名空间，可以直接查询宿主 dnsmasq。
- 自定义 bridge 使用内置 `127.0.0.11`。Docker 将继承的宿主 DNS 标记为 `HostLoopback`，从宿主网络命名空间转发，因此也能使用宿主 `127.0.0.1`。这适用于具备外部访问能力的网络；仅有 internal 网络或没有网关时不保证上游查询。
- Docker 自带的默认 `bridge` 没有内置 DNS，会过滤继承的 loopback；没有剩余 DNS 时可能使用 Google 公共 DNS fallback。它不能直接沿用仅指向 `127.0.0.1` 的宿主 resolver。

未来需要隔离网络的服务建议采用 [Compose 自建的默认网络](https://docs.docker.com/compose/how-tos/networking/#default-network-and-service-discovery) 或显式自定义 bridge，避免混淆 Compose 的 `<项目>_default` 与 Docker legacy `bridge`。不要把 `127.0.0.1` 显式设为全局 DNS：显式 override 会从容器网络命名空间发出查询，在 bridge 容器中指向容器自身。host 服务确有需要时可以单独配置该地址。自定义 bridge 的 DNS 转发可经宿主直接完成，DNS 查询成功并不代表容器 TCP/HTTPS 出网和端口发布已通过验证；本仓库的自动 fw4 策略仍只覆盖 `docker0`，新增 `br-*` 网络需另行核对防火墙策略。

升级脚本或重新生成 `daemon.json` 不会自动改写既有容器的 DNS。锁定 [Docker 29.6.1 的 reload 实现](https://github.com/moby/moby/blob/docker-v29.6.1/daemon/reload.go#L90) 不更新内存中的 DNS 配置，因此 init reload/SIGHUP 不能应用全局 DNS 的添加或移除，需要重启 daemon 并使用新容器验证。daemon 加载新配置后，对现有 host 模式容器执行普通 `docker restart <容器>` 即可刷新 resolver，无需重新创建容器：普通重启会重新建立网络 sandbox，调用 [setupDNS](https://github.com/moby/moby/blob/docker-v29.6.1/daemon/libnetwork/sandbox_dns_unix.go#L263) 写入 resolver 及其校验文件，现场也已验证可以覆盖此前手工修改并恢复 Docker 管理。已有显式 `HostConfig.DNS` 仍然优先，普通重启不会清除它。仅通过 live restore 保持容器运行不等同于容器重启，不能据此认定 resolver 已刷新；迁移后仍需检查容器内 `/etc/resolv.conf` 和实际解析结果。

旧 `blocked_interfaces` 和 `extra_iptables_args` 是 legacy helper 参数。默认 `docker0` / `wan` 已由 fw4 策略承接；其他阻断接口、设备或附加 iptables 参数不会悄悄忽略，nft 模式会拒绝启动并记录原因。应先将其意图转换为 fw4 策略，再移除对应旧参数。init 的 start/reload 路径会传播配置失败，不会继续启动残留配置。

## `/opt` 启动条件

从 `29.6.1-1.m28c2` 开始，Docker 的 start/reload 均核对实际数据目录。目录位于 `/opt`（包括指向该目录的符号链接）时，`99-expand-data` 必须已经成功完成并移除，且 `/opt` 必须是唯一、可写、完整的独立 ext4 数据分区挂载。检查使用内核 mountinfo 与 sysfs 分区身份，拒绝把根 overlay 当作 `/opt`、复用 `/`/`/rom`/`/overlay` 的设备、把子目录 bind 到 `/opt`、重复或异常挂载记录，以及覆盖实际 data-root 的异盘或错目录挂载。Docker 为 shared propagation 创建的 data-root self-bind，只有同一 ext4 设备、可写且分区内相对路径完全一致时允许；容器在 data-root 下创建的正常 overlay 挂载也不会阻止 reload。

`1.m28c3` 修正 Docker 网络 namespace 的合法 mountinfo 记录：`nsfs` 的 root 可以是 `net:[4026531840]` 一类 namespace 标识，不是以 `/` 开头的路径。只对 `nsfs` 且符合 `^[a-z]+:\[[0-9]+\]$` 的 root 接受这一例外；其他文件系统的相对 root、畸形标识仍被拒绝。namespace 挂载若覆盖 `/opt` 或实际 data-root，仍不满足独立 ext4 分区和 self-bind 条件，不能通过存储守卫。

新刷系统由存储初始化器清空指定系统盘数据分区并挂载 `/opt`，不创建 swap；初始化未完成时 Docker 记录原因并停止，避免再次将容器数据写入根 overlay。Docker 检查本身不格式化、不挂载、不创建目录，也不自动重试或修复。用户设置的 `/opt` 之外数据目录保持可用；独立 ext4 `/opt` 不强制来自系统盘。若 UCI 配置文件不存在，也会检查 Docker 默认 `/etc/docker/daemon.json` 中的数据目录。

## 验证与范围

回归测试执行实际补丁后的 shell 函数，覆盖普通参数/代理、自定义 DNS/bip、未显式配置 DNS 时不注入地址、桥存在/消失及 LAN 变化均不影响 DNS、移除显式 DNS 后不残留生成项、备用 JSON、旧后端、拒绝不支持的旧规则、首启顺序、幂等及保留用户策略；另核对匹配 IPK 安装路径、版本和源文件漂移拒绝。这些测试验证生成配置，不替代 Docker daemon 的实际 resolver 和容器联网验证。start/reload 都验证先收紧运行目录权限再写配置，以及 chmod 失败时不启动或重载；Linux 测试还检查真实 `0700` 模式。存储回归覆盖初始化未完成、缺失/只读/overlay/bind/重复挂载、系统分区复用、非分区设备、data-root 被子挂载覆盖、合法的 Docker self-bind/正常容器子挂载、nsfs namespace 与 self-bind 的不同记录顺序、畸形 namespace 与覆盖数据目录的拒绝、外部自定义目录及备用 JSON 的真实目录。

#110 设备端同类修复已实际验证容器 HTTPS、直接出网、LAN 发布端口和 legacy 有效规则清零；本次构建改动仍须以新构建实际镜像/IPK验收为准，不能将原设备测试当成新镜像验证。Docker 29 的原生 nftables 后端官方仍标为实验性，不支持 Swarm。自动策略仅覆盖默认 Docker bridge，未声称支持所有自定义 bridge、IPv6 容器或任意用户负载。

使用同次构建的 dockerd IPK 会保留本补丁；从公共补充源升级为上游 dockerd 包仍可能替换定制启动脚本。不要用全量升级混用其他构建的软件包。
