# ⚡ Cloudflare Advanced Scanner

<p align="center">
  <img src="https://img.shields.io/github/downloads/AbadanVpn/Cloudflare-Scanner/total?style=for-the-badge&color=orange" alt="Downloads">
  <img src="https://img.shields.io/github/v/release/AbadanVpn/Cloudflare-Scanner?style=for-the-badge&color=green" alt="Release">
  <img src="https://img.shields.io/github/license/AbadanVpn/Cloudflare-Scanner?style=for-the-badge&color=blue" alt="License">
</p>

<p align="center">
  <img src="assets/screenshot-en.png" alt="Cloudflare Scanner" width="420">
</p>

A desktop tool for finding clean Cloudflare IPs: it scans the official IPv4 and IPv6 ranges, measures ping, detects the region (data center), and tests download speed — with a Persian/English interface and RTL/LTR layouts.

---

### ✨ Key Features

* **Official Cloudflare ranges:** all 15 IPv4 and all 7 IPv6 ranges from [cloudflare.com/ips](https://www.cloudflare.com/ips/), scanned fully asynchronously.
* **Region detection on your selected port:** each IP's region (e.g. FRA, SJC) is read over HTTPS on the port you picked; healthy IPs without a region are kept and labelled "Unknown" instead of being dropped.
* **Visible, honest speed test:** download speed (MB/s) is shown on every result card together with ping and region; failed (zero-speed) IPs are removed from the list.
* **Regional (IATA) filter:** speed-test only the IPs of one data center, by its three-letter code.
* **Easy export:** save the final list as a `.txt` file — after a scan alone or after a speed test.
* **Modern dark UI:** neutral theme with a single Cloudflare-orange accent, bundled Vazirmatn font, a real app icon, and a flexible window size.
* **Bilingual Persian/English** with instant language and layout-direction (RTL/LTR) switching. (There is no Chinese UI; only a Chinese README.)

---

### 🚀 Run from source

Requires **Python 3.10 or higher**.

```bash
git clone https://github.com/AbadanVpn/Cloudflare-Scanner.git
cd Cloudflare-Scanner
pip install -r requirements.txt
python main.py
```

Run the tests:

```bash
pip install pytest
python -m pytest tests/ -q
```

---

### 📦 Download the ready-to-use release

Grab the latest `CloudflareScanner.exe` from the **Releases** section of this page; no Python or extra tools needed. A `CloudflareScanner.exe.sha256` checksum is published next to it so you can verify the download.

---

### ⚠️ Limits and technical notes

* The speed test is a single connection lasting about 3 seconds (including connect and TLS time); treat the number as a comparison between IPs, not an exact bandwidth measurement.
* Probes connect directly to an IP while presenting `speed.cloudflare.com`; because the TLS certificate is issued for the hostname rather than the IP, certificate verification is disabled for these probes. Treat the reported region as a hint, not proof.
* Results depend on your network and filtering path; an IP that is clean today may not be tomorrow.

---

### 🛠️ Technologies

- Python 3.10+
- PySide6 (Qt for Python) — GUI
- asyncio & aiohttp — parallel, asynchronous scanning
- GitHub Actions — automated tests and EXE builds

---

### 📝 License

Released under the MIT License; use, modify, and redistribute with credit to the original developer. The bundled Vazirmatn font is under the OFL (`assets/fonts/OFL.txt`).

### ❕ Note

This project was written with the help of AI.
