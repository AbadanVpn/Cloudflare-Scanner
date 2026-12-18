# ⚡ Cloudflare 高级扫描器

<p align="center">
  <img src="https://img.shields.io/github/downloads/AbadanVpn/Cloudflare-Scanner/total?style=for-the-badge&color=orange" alt="下载量">
  <img src="https://img.shields.io/github/v/release/AbadanVpn/Cloudflare-Scanner?style=for-the-badge&color=green" alt="最新版本">
  <img src="https://img.shields.io/github/license/AbadanVpn/Cloudflare-Scanner?style=for-the-badge&color=blue" alt="许可证">
</p>

<p align="center">
  <img src="assets/screenshot-en.png" alt="Cloudflare Scanner" width="420">
</p>

一款用于寻找干净 Cloudflare IP 的桌面工具：扫描官方 IPv4 与 IPv6 网段，测量延迟，识别区域（数据中心），并测试下载速度。界面支持波斯语/英语双语切换（RTL/LTR 布局）。注意：程序界面本身没有中文，只有这份中文说明。

---

### ✨ 主要功能

* **官方网段全覆盖：** 扫描 [cloudflare.com/ips](https://www.cloudflare.com/ips/) 的全部 15 个 IPv4 网段与全部 7 个 IPv6 网段，全异步高速扫描。
* **在所选端口上识别区域：** 通过 HTTPS 在你选择的端口上读取每个 IP 的区域（如 FRA、SJC）；无法识别区域但可用的 IP 会保留并标记为“未知”，不会被丢弃。
* **真实可见的测速：** 每张结果卡片都会显示下载速度（MB/s）、延迟与区域；测速失败（速度为 0）的 IP 会从列表中移除。
* **区域（IATA）筛选：** 按三字母数据中心代码，只测试某一区域的 IP。
* **一键导出：** 将最终列表保存为 `.txt` 文件——仅扫描后或测速后均可导出。
* **现代深色界面：** 中性深色主题 + Cloudflare 橙色主色，内置 Vazirmatn 字体、专属图标与可调整的窗口尺寸。

---

### 🚀 从源码运行

需要 **Python 3.10 或更高版本**。

```bash
git clone https://github.com/AbadanVpn/Cloudflare-Scanner.git
cd Cloudflare-Scanner
pip install -r requirements.txt
python main.py
```

运行测试：

```bash
pip install pytest
python -m pytest tests/ -q
```

---

### 📦 下载编译好的版本

在本页的 **Releases** 部分下载最新的 `CloudflareScanner.exe`，无需安装 Python 或其他工具。旁边还附有 `CloudflareScanner.exe.sha256` 校验文件，可用于验证下载完整性。

---

### ⚠️ 限制与技术说明

* 测速为单连接、约 3 秒（含连接与 TLS 时间），数值仅供 IP 之间比较，并非精确带宽测量。
* 探测会直连 IP 并使用 `speed.cloudflare.com` 作为主机名；由于 TLS 证书是签发给域名而非 IP，这类探测会关闭证书验证。区域结果请视为参考，而非确凿证明。
* 结果取决于你的网络与过滤路径；今天干净的 IP 明天可能就不再干净。

---

### 🛠️ 技术栈

- Python 3.10+
- PySide6（Qt for Python）— 图形界面
- asyncio 与 aiohttp — 并行异步扫描
- GitHub Actions — 自动测试与 EXE 构建

---

### 📝 许可证

本项目采用 MIT 许可证；使用、修改与再发布时请注明原作者。内置 Vazirmatn 字体采用 OFL 许可证（`assets/fonts/OFL.txt`）。

### ❕ 注意

本项目是在 AI 的帮助下编写的。
