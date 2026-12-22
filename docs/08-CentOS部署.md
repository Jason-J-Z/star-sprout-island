# 08 · CentOS 通用部署（Stream 9 / Rocky 9 / AlmaLinux 9）

> 如果你是 **CentOS 7 + 宝塔面板**，直接看 [09-CentOS7宝塔面板部署.md](09-CentOS7宝塔面板部署.md)，那份更贴合你的环境。
> 本文面向 CentOS Stream 9 / Rocky Linux 9 / AlmaLinux 9，以及想在 CentOS 上直接跑 Python 的用户。

## 0. 先确认系统版本和 Python 版本

```bash
cat /etc/centos-release || cat /etc/redhat-release
python3 -V
```

| 系统 | 自带 Python | 推荐路线 |
|---|---|---|
| CentOS 7 / 7.0 x86_64 | 无 python3（默认 Python 2.7） | **Docker**，或看宝塔专版 [09](09-CentOS7宝塔面板部署.md) |
| CentOS Stream 8 / Rocky 8 | 3.6 | Docker，或装 Python 3.9+ |
| CentOS Stream 9 / Rocky 9 / AlmaLinux 9 | **3.9** ✅ | 直接 Python（本文主线）；Docker 也可以 |

本项目要求 Python **3.9+**。实测在 CentOS Stream 9 的 Python 3.9.25 上，FastAPI 0.128.8 + uvicorn 0.39.0 安装、建库、启动、接口自检全部通过。

---

## 1. 通用前置设置（所有 CentOS 都做）

### 1.1 时区与时间同步

本项目用 `datetime('now','localtime')` 记打卡日期，系统时间错了会直接影响"每日任务"。

```bash
timedatectl set-timezone Asia/Shanghai
timedatectl set-ntp true
timedatectl status
```

### 1.2 防火墙（firewalld）

```bash
systemctl enable --now firewalld
firewall-cmd --permanent --add-service=ssh
firewall-cmd --permanent --add-service=http
firewall-cmd --permanent --add-service=https
firewall-cmd --permanent --add-port=8300/tcp    # 仅测试用，配好 HTTPS 后删掉
firewall-cmd --reload
firewall-cmd --list-all
```

### 1.3 SELinux

直接跑 Python 服务监听高端口一般不受影响；如果用 Nginx/httpd 反向代理到 8300，执行：

```bash
setsebool -P httpd_can_network_connect 1
```

Docker 路线已在 `docker-compose.yml` 的卷上加了 `:z` 标签，允许容器读写 `./data`。

---

## 2. 直接 Python 部署（Stream 9 / Rocky 9，已实测）

### 2.1 安装依赖

```bash
sudo dnf install -y python3 python3-pip
python3 -V
```

> 最小安装首次执行 dnf 可能报 `SSL certificate problem: unable to get local issuer certificate`。
> 解决：`sudo dnf install -y ca-certificates && sudo update-ca-trust`，再重试。

### 2.2 建虚拟环境

```bash
cd /opt/star-sprout-island          # 换成你的实际目录
python3 -m venv .venv
.venv/bin/pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
.venv/bin/python -c "import fastapi, uvicorn; print(fastapi.__version__, uvicorn.__version__)"
```

> 国内服务器建议用清华镜像源；如果报 `externally-managed-environment`，说明你漏了 `.venv` 前缀，务必用虚拟环境里的 pip。

### 2.3 建库并试跑

```bash
.venv/bin/python scripts/init_db.py
.venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8300
```

另一个终端验证：

```bash
curl http://127.0.0.1:8300/api/health
# {"ok":true,"name":"快乐每一天 · 作业能量站","tables":24,"quizzes":66}
```

看到 24 张表、66 道题就成功了。**此时请立刻去家长端「规则设置」改掉默认密码 `admin123`。**

### 2.4 开机自启（systemd）

项目提供了 `deploy/starsprout.service`，但**里面的 `User=www-data` 是 Debian/Ubuntu 的用户名，CentOS 上要改**：

```bash
useradd -r -s /sbin/nologin starapp
chown -R starapp:starapp /opt/star-sprout-island

cp deploy/starsprout.service /etc/systemd/system/
sed -i 's/^User=www-data/User=starapp/' /etc/systemd/system/starsprout.service
systemctl daemon-reload
systemctl enable --now starsprout
systemctl status starsprout
journalctl -u starsprout -f
```

服务文件里默认监听 `127.0.0.1:8300`，配合同机的 Nginx/Caddy 反代。如果要用 `http://服务器IP:8300` 直接访问，把 `ExecStart` 和 `Environment=STARSPROUT_HOST` 里的地址都改成 `0.0.0.0`。

改代码后重启：`systemctl restart starsprout`。

---

## 3. Docker 路线（所有 CentOS 都可用）

CentOS 7 必须先把内核升级到 `3.10.0-514` 以上，且修好 yum 源（见 [09 的第 0、1 节](09-CentOS7宝塔面板部署.md)）。

```bash
sudo yum install -y yum-utils device-mapper-persistent-data lvm2
sudo yum-config-manager --add-repo https://mirrors.aliyun.com/docker-ce/linux/centos/docker-ce.repo
sudo yum install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
sudo systemctl enable --now docker

cd /opt/star-sprout-island
docker compose up -d --build
docker compose ps
curl http://127.0.0.1:8300/api/health
```

> CentOS 8/9 把 `yum` 换成 `dnf` 即可。
> 若 `docker compose version` 不存在，安装独立二进制（见 [09 的 2.2 节](09-CentOS7宝塔面板部署.md)）。

---

## 4. HTTPS 与反向代理

- **宝塔面板环境**：直接用面板的「网站 → 反向代理 + SSL」，不要用 Caddy（会和宝塔 Nginx 抢 80/443）。见 [09 的 2.6、2.7 节](09-CentOS7宝塔面板部署.md)。
- **纯命令行环境**：用 Caddy（自动 HTTPS，配置见 `deploy/Caddyfile`），或 Nginx + certbot（模板见 `deploy/nginx.conf`）。
- 国内服务器使用 80/443 需要域名 **ICP 备案**；未备案前先用 `http://服务器IP:8300` 测试。

---

## 5. 备份与恢复

```bash
# 直接 Python 部署
.venv/bin/python scripts/backup.py --out data/backup --keep 7

# Docker 部署
docker compose exec -T starsprout python scripts/backup.py --keep 7
```

本项目开启了 SQLite WAL 日志，**运行中直接 `cp` 数据库文件可能得到不一致的快照**，请用上面的脚本（基于 SQLite 官方 backup API）。

恢复：停服务 → 用备份文件覆盖 `data/starsprout.sqlite3` → 重新启动。

---

## 6. CentOS 常见问题速查

| 现象 | 原因 | 解决 |
|---|---|---|
| `Cannot find a valid baseurl for repo: base/7/x86_64` | CentOS 7 源已停止维护 | 用 `deploy/bt/centos7-yum-fix.sh` 换阿里云 vault 源 |
| `python3: command not found` | CentOS 7 默认没有 python3 | 走 Docker 路线，或装 Python 3.11（见 09 文档路线 B） |
| `SSL: CERTIFICATE_VERIFY_FAILED` | 缺 CA 证书 | `dnf install -y ca-certificates && update-ca-trust`（CentOS 7 用 yum） |
| `externally-managed-environment` | 用了系统 pip | 用 `.venv/bin/pip` |
| `No module named fastapi` | 用错 Python | 全程用 `.venv/bin/python` |
| 容器写数据库 Permission denied | SELinux | compose 卷已带 `:z`；临时排查 `setenforce 0` |
| 502 Bad Gateway | 后端没起 / 反代端口错 | `curl 127.0.0.1:8300/api/health` 检查 |
| 服务起来了外网访问不了 | firewalld 没放行 | `firewall-cmd --add-port=8300/tcp --permanent && firewall-cmd --reload` |
| 打卡日期不对 | 系统时间错 | `timedatectl set-timezone Asia/Shanghai && timedatectl set-ntp true` |

---

相关文档：[01-小白部署教程](01-小白部署教程.md) · [07-发布到公网](07-发布到公网.md) · [09-CentOS7宝塔面板部署](09-CentOS7宝塔面板部署.md)
