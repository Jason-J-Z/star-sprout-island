# 05 · 把快乐每一天发布到 GitHub（小白版）

> 这篇教程假设你**完全没用过 GitHub**。跟着做就行，每一步都写了「你要做什么」和「你应该看到什么」。
>
> 全程约 10 分钟，不需要懂命令行（用图形界面方式）。

---

## 开始前，先弄明白一件事

GitHub 可以理解成「**代码的网盘 + 展示厅**」。

- 现在项目只存在我做测试的沙箱里，**别人拿不到**。
- 发布到 GitHub 后，你的项目会有一个永久网址，任何人都能打开、下载、给你提建议。
- 这就是为什么它叫「开源项目」：公开源码，别人能看、能用、能学。

**你需要准备：**

| 准备项          | 说明                          |
| ------------ | --------------------------- |
| 一台自己的电脑      | Windows / macOS / Linux 都可以 |
| 一个 GitHub 账号 | 免费，用邮箱注册                    |
| 源码包          | 你下载的 `快乐每一天·作业能量站-完整源码包.zip`  |
| 约 10 分钟      | 泡杯茶刚好                       |

---

## 步骤 1：注册 GitHub 账号（已有账号可跳过）

1. 浏览器打开 <https://github.com/signup>
2. 依次填写：邮箱 → 密码 → 用户名
   - 用户名建议用**英文小写 + 数字**，例如 `xiaoming-star`
   - 它会出现在你的项目网址里，例如 `github.com/xiaoming-star/star-sprout-island`
3. 按提示完成拼图验证
4. 去邮箱点开验证邮件
5. 选择 **Free（免费）** 计划

✅ **你应该看到**：登录后右上角有你的头像，页面能正常进入 GitHub 主页。

---

## 步骤 2：安装 GitHub Desktop（图形界面工具）

> 这是个「不用记命令」的 Git 工具，发布仓库只要点几下鼠标。

1. 打开 <https://desktop.github.com>
2. 点 **Download for Windows**（苹果电脑点 **Download for macOS**）
3. 下载后双击安装，一路点「下一步」即可
4. 打开 GitHub Desktop，点 **Sign in to GitHub.com**
5. 它会跳到浏览器，点 **Authorize desktop**（授权）完成登录

✅ **你应该看到**：GitHub Desktop 窗口右上角显示你的头像和用户名。

---

## 步骤 3：解压源码包（有讲究）

1. 找到你下载的 `快乐每一天·作业能量站-完整源码包.zip`
2. 右键 → **全部解压缩**（macOS 直接双击）
3. 得到一个 `star-sprout-island` 文件夹
4. **重要**：把这个文件夹移动到一个**全英文路径**，例如：


   ```
   Windows:  D:\projects\star-sprout-island
   macOS:    /Users/你的英文名/projects/star-sprout-island
   ```
   ⚠️ 不要放在「桌面/新建文件夹/我的项目」这种含中文的路径里，虽然大多数情况没事，但少数工具会报错。
5. 打开文件夹确认里面有：
   ```
   README.md   LICENSE   CREDITS.md   requirements.txt
   app/   web/   docs/   assets/   sql/   scripts/   data/
   ```

✅ **你应该看到**：以上文件和文件夹都在，尤其是 `assets/`（素材）和 `docs/`（教程）。

> 💡 压缩包里**没有** `.git` 隐藏文件夹，所以对你来说是一张白纸，正好按下面的流程创建仓库。

---

## 步骤 4：创建仓库并发布（核心步骤）

1. 打开 GitHub Desktop
2. 顶部菜单点 **File → Add Local Repository**（添加本地仓库）
3. 点 **Choose...**，选中刚才解压的 `star-sprout-island` 文件夹
4. 它可能会弹窗提示 *"not a Git repository"*（这不是 Git 仓库）——**这是正常的**，点 **Create a Repository**（创建仓库）
5. 在弹窗里填写：
   | 字段                                       | 填什么                                |
   | ---------------------------------------- | ---------------------------------- |
   | Name                                     | `star-sprout-island`               |
   | Description                              | `原创、无版权风险的家庭作业激励小游戏：打卡→审批→学能→收集养成` |
   | Initialize this repository with a README | **不要勾选**（我们已经有 README.md 了）        |
   | Git Ignore                               | 选 **None**（我们已经有 .gitignore 了）     |
   | License                                  | 选 **None**（我们已经有 LICENSE 了）        |
6. 点 **Create Repository**
7. 这时窗口左侧会列出所有文件（约 253 个），说明它识别到了项目
8. 点右上角蓝色的 **Publish repository**（发布仓库）
9. 在弹窗中：
   - **Keep this code private** → **不要勾选**（勾选就变成私有了，别人看不到）
   - 确认 Name 是 `star-sprout-island`
10. 点 **Publish repository**

✅ **你应该看到**：按钮变成 "Fetch origin"，并且提示发布成功。等几秒，去浏览器打开：

```
https://github.com/你的用户名/star-sprout-island
```

能看到项目页面就成功了。

> 如果第 4 步它**没有**提示 "not a Git repository"，而是直接列出了文件，说明已被识别为仓库，跳过第 5 步，直接执行第 7 步发布。

---

## 步骤 5：检查发布结果（很重要）

打开你的项目网址，逐项确认：

- [ ] 页面下方能看到 README 内容，有「快乐每一天 · 作业能量站」标题和原创角色图片
- [ ] 文件列表里有 `app`、`web`、`docs`、`assets`、`sql`、`scripts` 这几个文件夹
- [ ] 右上角写着 **Public**（公开）
- [ ] 绿色 **Code** 按钮可以点开

⚠️ 如果 README 里的图片不显示，说明 `assets/` 没上传完整。回到 GitHub Desktop，看看左侧文件列表里 `assets` 是否存在；不存在就检查解压是否完整后重新走步骤 4。

---

## 步骤 6：让别人更容易找到（可选，但推荐）

1. 在项目页面右侧 **About** 旁边点齿轮 ⚙️
2. 勾选 **Add a description**，把简介填进去
3. 在 **Topics** 框里输入下面这些标签（每输一个按回车）：
   ```
   education   kids   homework   fastapi   sqlite   game   chinese   kids-game
   ```
4. 点 **Save changes**
5. 把项目网址发给朋友就可以啦

---

## 步骤 7：别人怎么下载你的项目

告诉朋友两种方式：

| 方式   | 操作                                                                      |
| ---- | ----------------------------------------------------------------------- |
| 最简单  | 点绿色 **Code** → **Download ZIP**                                         |
| 稍微专业 | 装了 Git 的话运行 `git clone https://github.com/你的用户名/star-sprout-island.git` |

下载后按 [小白部署教程](01-小白部署教程.md) 部署即可。

---

## ⚠️ 关于数据库的重要说明（必读）

你可能注意到 `.gitignore` 里写了：

```
data/*.sqlite3
```

所以发布到 GitHub 后，仓库里**不会有** `starsprout.sqlite3` 数据库文件。这是**故意设计的**，原因有两个：

1. 数据库里可能有孩子的打卡记录和被改过的密码，不该公开
2. 数据库是「运行后产生的结果」，不是源码，标准做法是让每个人自己生成

别人下载后，只需两条命令就能得到全新的干净数据库：

```bash
python3 -m pip install -r requirements.txt
python3 scripts/init_db.py
```

一条命令就会生成包含 **66 道题、24 只精灵、8 关、8 座建筑** 的数据库。素材（`assets/` 目录）已经随仓库提供，**不需要**再运行 `download_assets.py`。

> 💡 如果你特别想让别人下载后完全不用建库，可以把 `data/starsprout.sqlite3` 也上传，但**不推荐**——默认密码是公开的，别人能登录家长端改规则。

---

## 备选方案 A：不用装软件，网页直接上传

如果你不想装 GitHub Desktop，也可以纯网页操作：

1. 打开 <https://github.com/new>
2. **Repository name**：`star-sprout-island`
3. **Description**：填简介
4. 选 **Public**
5. **不要**勾选 "Add a README file"
6. 点 **Create repository**
7. 在新页面点 **uploading an existing file**（上传已有文件）
8. 把解压文件夹里的内容**拖进去**（可以分几次：先拖 `app`、`web`、`docs`、`assets` 这几个文件夹，再拖剩下的文件）
9. 页面拉到底，点 **Commit changes**

⚠️ 网页方式一次拖拽文件太多可能失败，分批拖更稳。项目有 253 个文件，GitHub Desktop 更省心。

---

## 备选方案 B：命令行方式（想学 Git 再看）

先安装 Git：<https://git-scm.com/download>

然后在项目文件夹里打开终端，依次执行：

```bash
cd star-sprout-island
git init
git add .
git commit -m "首次发布：快乐每一天作业激励小游戏"
git branch -M main
git remote add origin https://github.com/你的用户名/star-sprout-island.git
git push -u origin main
```

推送时 GitHub 不再接受账号密码，需要用 **Personal Access Token**：

1. GitHub 右上角头像 → **Settings → Developer settings → Personal access tokens → Tokens (classic)**
2. **Generate new token (classic)**，勾选 `repo` 权限，生成后复制那串字符
3. 推送时用户名填 GitHub 用户名，密码粘贴这串 token

---

## 常见问题排查

| 现象                                | 原因与解决                                                                              |
| --------------------------------- | ---------------------------------------------------------------------------------- |
| 发布时提示 *Repository already exists* | 你在 GitHub 上已经建过同名仓库。换个名字，或去 GitHub 网页删掉旧的再试                                        |
| README 中文乱码                       | 极少见。用记事本打开 README.md → 另存为 → 编码选 **UTF-8**                                         |
| 文件太多，上传卡住                         | GitHub Desktop 分两次提交：先提交 `app/web/docs/assets`，再提交其余文件                             |
| 不小心传了隐私信息                         | 立刻去仓库 **Settings → Danger Zone → Change repository visibility** 改成 Private，或删掉仓库重来 |
| 忘记改默认密码                           | 部署后登录家长端 → 规则设置 → 立即修改。`13800000000 / admin123` 是公开的默认值                            |
| 想改成私人仓库                           | Settings → Danger Zone → Change visibility → Private                               |

---

## 完成清单

- [ ] GitHub 账号注册并验证邮箱
- [ ] GitHub Desktop 安装并登录
- [ ] zip 解压到全英文路径
- [ ] 仓库发布成功，且为 **Public**
- [ ] 浏览器能打开项目页，看到 README 和文件
- [ ] 添加了简介和 Topics（可选）
- [ ] 把项目网址发给朋友

做到这里，你就拥有了一个真正公开的开源项目 🎉

想继续改代码、加玩法？可以看 [玩法设计与调研](02-玩法设计与调研.md) 和 [数据库说明](03-数据库说明.md)。
