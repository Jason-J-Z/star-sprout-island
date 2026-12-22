#!/usr/bin/env bash
# CentOS 7 官方 yum 源已停止维护（2024-06-30），默认源会报
#   Could not resolve host: mirrorlist.centos.org
#   Cannot find a valid baseurl for repo: base/7/x86_64
# 本脚本把系统源换成阿里云的 centos-vault 归档源，保留原文件备份。
#
# 用法：bash deploy/bt/centos7-yum-fix.sh
set -euo pipefail
[ "$(id -u)" = "0" ] || { echo "请用 root 执行：sudo bash $0"; exit 1; }

BAK="/etc/yum.repos.d/bak-$(date +%F-%H%M%S)"
mkdir -p "$BAK"
cp -a /etc/yum.repos.d/*.repo "$BAK/" 2>/dev/null || true
echo "原 repo 文件已备份到：$BAK"

cat > /etc/yum.repos.d/CentOS-Base.repo <<'EOF'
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

yum clean all >/dev/null 2>&1
echo "yum 源已换成阿里云归档源，正在更新缓存（可能需要 1~3 分钟，请耐心等待）..."
if ! timeout 300 yum makecache; then
    echo "⚠ 更新缓存超时，多半是网络问题。可改试清华源："
    echo "   sed -i 's|mirrors.aliyun.com/centos-vault|mirrors.tuna.tsinghua.edu.cn/centos-vault|g' /etc/yum.repos.d/CentOS-Base.repo"
    echo "   yum clean all && yum makecache"
    exit 1
fi
echo "✅ yum 源已修复。现在可以执行：yum update -y && reboot"
