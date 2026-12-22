# 09 · CentOS 7.0 x86_64 + 宝塔面板发布（图形界面版）

> 专门针对 **CentOS 7.0 x86_64，已装宝塔 Linux 面板** 的部署教程。  
> 思路：**后端跑在 Docker 容器里**（避开 CentOS 7 没有 Python 3 的麻烦），  
> **网站、反向代理、HTTPS 全部交给宝塔面板** 完成，尽量少敲命令。
>
> 如果你的系统是 CentOS Stream 9 / Rocky 9，或者想纯 Python 部署，看 [08-CentOS部署.md](08-CentOS部署.md)（如尚未生成，看 [07-发布到公网.md](07-发布到公网.md) 的路线 C）。

---

## 0. 部署前先确认两件事

### 0.1 你的 CentOS 7.0 内核太旧，先升级

CentOS 7.0 的内核是 `3.10.0-123`，Docker 要求至少 `3.10.0-514`。宝塔面板的终端里执行：

```bash
cat /etc/redhat-release
uname -r
```

如果显示 `3.10.0-123.el7.x86_64` 这类旧版本，先执行：

```bash
yum update -y
reboot
```

> 重启后宝塔面板会自动恢复（面板服务是开机自启的）。重新登录面板即可。  
> 如果 `yum update` 报 `Cannot find a valid baseurl for repo: base/7/x86_64`，先做第 1 节修源。

### 0.2 不要再用 Caddy

[07-发布到公网.md](07-发布到公网.md) 里推荐的 Caddy 会占用 80/443 端口，而**宝塔的 Nginx 已经占用了这两个端口**。  
所以宝塔环境下请**跳过 Caddy**，用宝塔面板的「网站 → 反向代理 + SSL」来做公网入口。

本文最终结构：

```
访客浏览器
   │  HTTPS (443)
   ▼
宝塔 Nginx（宝塔面板管理，自动续期证书）
   │  http://127.0.0.1:8300
   ▼
Docker 容器：快乐每一天 FastAPI + SQLite
```

---

## 1. 第 0 步：修复 CentOS 7 的 yum 源（必做）

CentOS 7 已于 2024-06-30 停止维护，官方源已经失效，默认会报：

```
Could not resolve host: mirrorlist.centos.org
Cannot find a valid baseurl for repo: base/7/x86_64
```

宝塔终端（或 SSH）里执行一条命令，自动换成阿里云归档源并备份原文件：

```bash
bash deploy/bt/centos7-yum-fix.sh
```

（如果项目文件还没上传，先执行下面这段等效命令，在任意目录都能跑：）

```bash
sudo cp /etc/yum.repos.d/CentOS-Base.repo /etc/yum.repos.d/CentOS-Base.repo.bak
sudo tee /etc/yum.repos.d/CentOS-Base.repo >/dev/null <<'EOF'
[base]
name=CentOS-7 - Base - aliyun vault
baseurl=https://mirrors.aliyun.com/centos-vault/7.9.2009/os/$basearch/
gpgcheck=1
gpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-CentOS-7

[updates]
name=CentOS-7 - Updates - aliyun vault
baseurl=https://mirrors.aliyun.com/centos-vault/7.9.2009/updates/$basearch/
gpgcheck=1
gpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-CentOS-7

[extras]
name=CentOS-7 - Extras - aliyun vault
baseurl=https://mirrors.aliyun.com/centos-vault/7.9.2009/extras/$basearch/
gpgcheck=1
gpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-CentOS-7
EOF
yum clean all && yum makecache
```

看到 `Metadata cache created` 就成功了（这一步下载元数据可能要 1~3 分钟，屏幕静止是正常的；如果超时，脚本会提示改用清华源）。然后回去做 `yum update -y && reboot`。

---

## 2. 路线 A：宝塔 + Docker（推荐）

### 2.1 在宝塔里打开终端

登录宝塔面板 → 左侧菜单 **「终端」**（有的版本叫「SSH 终端」）。  
下面的命令都可以直接粘贴进去执行，不用另外装 SSH 软件。

### 2.2 安装 Docker

**方式一（图形界面）**：软件商店 → 搜索 `Docker` → 安装「Docker 管理器」。

**方式二（命令，更可控，本文实测用的方式）**：

```bash
yum install -y yum-utils device-mapper-persistent-data lvm2
yum-config-manager --add-repo https://mirrors.aliyun.com/docker-ce/linux/centos/docker-ce.repo
yum install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
systemctl enable --now docker
docker --version
docker compose version
```

最后两行能打印版本号就装好了。  
如果 `docker compose version` 提示找不到命令，装独立版本：

```bash
curl -L "https://github.com/docker/compose/releases/download/v2.26.0/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
chmod +x /usr/local/bin/docker-compose
docker-compose version
```

> 后续命令中凡是 `docker compose` 写成 `docker-compose` 即可（中间是横杠）。

### 2.3 上传项目文件

1. 宝塔面板 → **文件** → 进入 `/www/wwwroot/`
2. 点「上传」，把 `快乐每一天·作业能量站-v1.1（含公网部署）-完整源码包.zip` 传上去
3. 找到上传的 zip → 点「解压」
4. 确认解压后的目录是 `/www/wwwroot/star-sprout-island`，里面能看到 `Dockerfile`、`docker-compose.yml`、`app/`、`web/`、`assets/`

> ⚠️ 不要只上传 zip 不解压，也不要把 zip 里的文件夹再套一层。

### 2.4 启动容器

宝塔终端执行：

```bash
cd /www/wwwroot/star-sprout-island
docker compose up -d --build
```

第一次要下载 Python 镜像 + 构建，约 1~3 分钟。完成后验证：

```bash
docker compose ps
curl http://127.0.0.1:8300/api/health
```

看到 `{"ok":true,"name":"快乐每一天 · 作业能量站",...}` 就是成功了。  
数据库放在 `/www/wwwroot/star-sprout-island/data/`，容器第一次启动会自动建库（24 只精灵、66 道题）。

### 2.5 先用 IP 测一下（可选，但建议）

1. 云厂商控制台 → 安全组 → <u>放行 </u>**<u>8300</u>**<u> 端口</u>
2. <u>宝塔面板 → </u>**<u>安全</u>**<u> → 系统防火墙 → 放行 </u>**<u>8300</u>**
3. <u>浏览器打开 `http://服务器IP:8300/?k=你的孩子链接`</u>

<u>能玩就说明后端没问题。</u>**<u>立刻在家长端 →「规则设置」改掉默认密码 `admin123`</u>**<u>。</u>

> <u>这一步只是验证。正式上线后请把 8300 的防火墙规则删掉，只走宝塔的 80/443。</u>

### <u>2.6 宝塔建站 + 反向代理（图形界面，核心）</u>

1. <u>宝塔 → </u>**<u>网站</u>**<u> → </u>**<u>添加站点</u>**
   - <u>域名：`kid.你的域名.com`（没有域名就先填服务器 IP，但</u>**<u>没域名申请不了 HTTPS 证书</u>**<u>）</u>
   - <u>根目录：`/www/wwwroot/kid.你的域名.com`（默认即可）</u>
   - <u>数据库：选 </u>**<u>不创建</u>**
   - <u>PHP 版本：选 </u>**<u>纯静态</u>**
   - <u>提交</u>
2. <u>站点列表 → 点刚建的站点 → </u>**<u>设置</u>**<u> → </u>**<u>反向代理</u>**<u> → </u>**<u>添加反向代理</u>**
   - <u>代理名称：`starsprout`</u>
   - 目标 URL：`http://127.0.0.1:8300`
   - 发送域名：`$host`
   - 提交
3. 浏览器打开 `http://kid.你的域名.com/?k=你的孩子链接`，应该能玩了。

> 如果你更喜欢手写配置：站点 → 设置 → **配置文件**，把 `deploy/bt/nginx-proxy.conf` 里的两段 `location` 放进已有的 `server { }` 块里。  
> 注意：**用面板的反向代理功能生成后，就别再粘贴这份配置了，两者会冲突。**

### 2.7 申请 HTTPS 证书（宝塔自动续期）

1. 域名解析：域名控制台添加 `A` 记录 `kid` → 服务器公网 IP，等 5~10 分钟生效（`ping kid.你的域名.com` 核对）
2. 云安全组放行 **80** 和 **443**（宝塔面板「安全」里也要放行）
3. 宝塔 → 站点 → 设置 → **SSL** → **Let's Encrypt** → 申请
4. 申请成功后打开 **强制 HTTPS**
5. 再用 `https://kid.你的域名.com/?k=你的孩子链接` 访问，地址栏出现小锁 🔒 即完成

> ⚠️ 国内服务器的 80/443 需要域名完成 **ICP 备案**。未备案就先用 `http://IP:8300` 测试，备案下来再申请证书。

### 2.8 最后的防火墙状态

| 端口       | 用途     | 是否保留                   |
| -------- | ------ | ---------------------- |
| 22       | SSH    | 保留（建议改掉默认 22 或限制来源 IP） |
| 8888     | 宝塔面板   | 保留（建议改默认端口 + 绑定安全入口）   |
| 80 / 443 | 网站、证书  | 保留                     |
| 8300     | 后端直连测试 | **关掉**（云安全组 + 宝塔安全都删）  |

---

## 3. 路线 B：不装 Docker，用宝塔 Supervisor 管理（备选）

适合不想装 Docker 的人。CentOS 7.0 默认**没有 python3**，项目需要 3.9+，所以要先装 Python 3.11。

### 3.1 装 Python 3.11

宝塔终端执行：

```bash
yum install -y https://repo.ius.io/ius-release-el7.rpm
yum install -y python3.11 python3.11-devel python3.11-pip
ln -sf /usr/bin/python3.11 /usr/bin/python3
python3 -V
```

显示 `Python 3.11.x` 即成功。

> 如果 IUS 源也连不上，最省事的做法是**把系统换成 Rocky Linux 9 / AlmaLinux 9**（自带 Python 3.9，宝塔面板同样支持），然后按 [08-CentOS部署.md](08-CentOS部署.md) 的纯 Python 路线走。不要试图用 CentOS 7 自带的 Python 2.7 或 3.6 跑本项目。

### 3.2 建虚拟环境并装依赖

```bash
cd /www/wwwroot/star-sprout-island
python3 -m venv .venv
.venv/bin/pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
.venv/bin/python scripts/init_db.py
curl http://127.0.0.1:8300/api/health    # 先别执行，下一步启动后才有效
```

> 如果 pip 报 `SSL: CERTIFICATE_VERIFY_FAILED`，执行 `yum install -y ca-certificates && update-ca-trust` 后重试。  
> 如果报 `externally-managed-environment`，说明你没用 `.venv`，务必用 `.venv/bin/pip`。

### 3.3 宝塔 Supervisor 添加守护进程

1. 软件商店 → 搜索 `Supervisor` → 安装「Supervisor 管理器」
2. 打开 Supervisor 管理器 → **添加守护进程**
   - 进程名称：`starsprout`
   - 启动命令：`bash /www/wwwroot/star-sprout-island/deploy/bt/run.sh`
   - 运行目录：`/www/wwwroot/star-sprout-island`
   - 进程数量：`1`
   - 用户：`root`
   - 日志路径：`/www/wwwlogs/starsprout.log`（可留空让面板自动生成）
3. 提交后点「启动」，状态显示 **运行中**
4. 终端验证：

```bash
curl http://127.0.0.1:8300/api/health
```

然后按 **2.6 / 2.7** 建站、反代、申请证书即可。

> `deploy/bt/run.sh` 已经帮你设置好环境变量和数据库路径，不用在面板里填环境变量。  
> `deploy/bt/supervisor-starsprout.ini` 是配置留档，需要时可直接放进 `/etc/supervisord.d/`。

---

## 4. 自动备份（宝塔计划任务）

宝塔 → **计划任务** → 添加任务：

| 字段   | 填写                                                              |
| ---- | --------------------------------------------------------------- |
| 任务类型 | Shell 脚本                                                        |
| 任务名称 | 备份快乐每一天数据库                                                        |
| 执行周期 | 每天，凌晨 3:00                                                      |
| 脚本内容 | `bash /www/wwwroot/star-sprout-island/deploy/bt/backup-cron.sh` |

脚本会自动判断你用的是 Docker 还是 Supervisor，调用 `scripts/backup.py` 做**在线安全备份**（SQLite 开启了 WAL，不能直接复制文件）。  
备份文件在 `/www/wwwroot/star-sprout-island/data/backup/`，宝塔文件管理器里能看到、能下载，保留最近 7 份。

**恢复备份**：先停服务（`docker compose down` 或 Supervisor 里点停止）→ 用备份的 `.sqlite3` 覆盖 `data/starsprout.sqlite3` → 重新启动。

---

## 5. 宝塔环境常见问题速查

| 现象                       | 原因                  | 解决                                                                                                                                                                    |
| ------------------------ | ------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `502 Bad Gateway`        | 后端没启动 / 反代端口写错      | 先 `curl http://127.0.0.1:8300/api/health`；反代目标必须是 `127.0.0.1:8300` 不是公网 IP                                                                                            |
| 宝塔里看容器是「已退出」             | 首次构建失败或端口被占         | `docker compose logs --tail 50` 看日志；`ss -ltnp \| grep 8300` 看谁占了端口                                                                                                    |
| Docker 装不上               | 内核太旧 / yum 源失效      | 回到第 0、1 节：`uname -r` 要 ≥ 3.10.0-514，源要换 vault                                                                                                                         |
| SSL 申请失败                 | 域名没解析到本机 / 80 没放行   | `ping 你的域名`；云安全组和宝塔「安全」都放行 80                                                                                                                                         |
| 能打开但图片图标全是裂的             | `assets/` 没上传完整     | 重新上传 `assets/` 目录（尤其 `assets/icons/`、`assets/sprites/`）                                                                                                               |
| 数据库写入报 Permission denied | SELinux 限制          | `docker-compose.yml` 的卷已加 `:z`；临时排查可 `setenforce 0` 试一次                                                                                                               |
| pip 报 SSL 证书错误           | 最小安装缺 CA 证书         | `yum install -y ca-certificates && update-ca-trust`                                                                                                                   |
| 重启后打卡记录没了                | 没挂持久卷               | 检查 compose 里的 `./data:/data:z`，并确认备份任务在跑                                                                                                                              |
| 忘记家长密码                   | 改过又忘了               | Docker：`docker compose exec starsprout python scripts/reset_parent.py --password 新密码`；Supervisor：`cd 项目目录 && .venv/bin/python scripts/reset_parent.py --password 新密码` |
| 宝塔面板自己打不开了               | 8888 被防火墙拦 / 安全入口记错 | 云安全组放行 8888；用绑定邮箱在宝塔官网找回入口                                                                                                                                            |
| 登录家长端提示「通行证无效」           | 换了数据库或清除了链接         | 家长端用 `13800000000` + 密码重新登录，在「设备链接」重新签发                                                                                                                               |

---

## 6. 上线检查清单

- [ ] `uname -r` ≥ `3.10.0-514`，`yum update` 已执行并重启过
- [ ] yum 源已换成 vault，`yum makecache` 成功
- [ ] `docker compose ps` 显示 `Up (healthy)`（或 Supervisor 显示「运行中」）
- [ ] `curl http://127.0.0.1:8300/api/health` 返回 `{"ok":true,...}`
- [ ] 家长默认密码 `admin123` 已改，启动日志不再有 ⚠ 警告
- [ ] 宝塔站点已建、反向代理目标为 `http://127.0.0.1:8300`
- [ ] HTTPS 已启用且强制跳转，浏览器有小锁
- [ ] 手机用流量（关 WiFi）打开网址能玩
- [ ] 8300 端口已从云安全组和宝塔安全里移除
- [ ] 宝塔计划任务已添加，备份目录里有 `.sqlite3` 文件
- [ ] 家长链接只存在你自己的设备上

---

## 7. 以后怎么更新项目

**Docker 路线**：

```bash
cd /www/wwwroot/star-sprout-island
bash /www/wwwroot/star-sprout-island/deploy/bt/backup-cron.sh   # 先备份
# 在宝塔文件管理器里上传新文件覆盖（保留 data/ 目录！）
docker compose up -d --build
```

**Supervisor 路线**：覆盖文件后，在 Supervisor 管理器里点「重启」`starsprout`。

`scripts/init_db.py` 会在启动时自动升级表结构，**不会重置孩子进度、也不会把密码改回默认值**。

---

相关文档：

- 通用公网发布方案 → [07-发布到公网.md](07-发布到公网.md)
- 小白本地部署 → [01-小白部署教程.md](01-小白部署教程.md)
- 数据库表结构 → [03-数据库说明.md](03-数据库说明.md)
- 版权与素材 → [04-素材与版权.md](04-素材与版权.md)
