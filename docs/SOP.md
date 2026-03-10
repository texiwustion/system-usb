# system-usb SOP: Windows -> Linux + U盘恢复

> 前提：macOS 主机，已安装 system-usb (`pip install -e .`)

---

## Phase A — 制作 Linux 启动盘 & 安装

### A1. 下载 Linux ISO

推荐发行版（桌面图形系统）：

| 发行版 | 适合场景 | ISO 大小 |
|--------|---------|---------|
| **Ubuntu Desktop 24.04 LTS** | 开箱即用，驱动最省心 | ~5.8 GB |
| Fedora Workstation 41 | 较新内核，适合开发 | ~2.2 GB |
| Linux Mint 22 | 最像 Windows 的体验 | ~2.8 GB |

> 决定：**选 Ubuntu Desktop 24.04 LTS**。LTS 稳定、硬件兼容性最好、社区资源最多。

下载后校验：

```bash
sha256sum ~/Downloads/ubuntu-24.04-desktop-amd64.iso
# 对比官网 SHA256
```

### A2. 插入 U 盘，确认盘符

```bash
susb inspect
```

输出示例：

```
disk4: SanDisk Ultra
  device: /dev/disk4
  content: GUID_partition_scheme
  external: True
  volumes:
    - disk4s1: USB [ExFAT]
```

> **记住你的 disk 编号**（本例 `disk4`），后续所有命令都要用它。

### A3. 写入 ISO 到 U 盘

```bash
susb write ~/Downloads/ubuntu-24.04-desktop-amd64.iso --disk disk4
```

工具会显示确认摘要：

```
Target: disk4 — SanDisk Ultra (29.8 GB, external, removable)
Operation: Write ubuntu-24.04-desktop-amd64.iso (5.8 GB)

THIS WILL DESTROY ALL DATA ON disk4.
Continue? [y/N]:
```

输入 `y` 确认。等待写入完成（取决于 U 盘速度，通常 5-15 分钟）。

### A4. 在目标机器上安装 Linux

1. **U 盘插入目标 Windows 机器**
2. **进入 BIOS/UEFI 启动菜单**（开机时反复按对应按键）：

   | 品牌 | 按键 |
   |------|------|
   | 联想 ThinkPad | F12 |
   | 戴尔 | F12 |
   | 惠普 | F9 |
   | 华硕 | F8 / ESC |
   | 通用 | F2 → Boot 页签 |

3. **选择 USB 启动项**（显示为 `UEFI: SanDisk` 或类似名称）
4. 进入 Ubuntu 安装界面，选择 **Install Ubuntu**
5. 安装过程关键选择：
   - 语言：中文（简体）
   - 安装类型：**Erase disk and install Ubuntu**（整盘抹掉 Windows）
   - 如果出现 Secure Boot 提示：设一个简单密码，重启后输入即可
6. 等待安装完成 → **拔掉 U 盘** → 重启进入 Linux

> 全程大约 15-30 分钟。

---

## Phase B — 将 U 盘恢复为通用存储盘

安装完成后，U 盘上还残留着 ISO 镜像数据，需要格式化回来。

### B1. 回到 Mac，插入 U 盘，确认盘符

```bash
susb inspect
```

> 此时 U 盘可能显示 `content: FDisk_partition_scheme` 或无法挂载，这是正常的——ISO 写入后盘上是 Linux 的分区表。

### B2. 格式化为 ExFAT

```bash
susb erase --disk disk4 --format exfat --name USB
```

确认摘要后输入 `y`。

> **为什么选 ExFAT：**
> - Linux 原生支持（内核 5.4+，Ubuntu 20.04+ 开箱即用）
> - macOS 原生支持
> - 无 4 GB 文件大小限制（FAT32 有）
> - 不需要安装任何额外驱动
>
> 这是 Linux + macOS 双用的最佳选择。

### B3. 验证

```bash
susb inspect --disk disk4
```

应显示：

```
disk4: SanDisk Ultra
  device: /dev/disk4
  content: GUID_partition_scheme
  external: True
  volumes:
    - disk4s1: USB [ExFAT]
```

在 Finder 中也能看到名为 `USB` 的盘。到新装的 Linux 机器上插入同样可以直接读写。

---

## 速查卡片

```
# 查看所有外置盘
susb inspect

# 写 ISO 到 U 盘
susb write <iso-path> --disk <diskN>

# 恢复 U 盘为 ExFAT（Linux/macOS 双用）
susb erase --disk <diskN> --format exfat --name USB
```

## 故障排查

| 问题 | 解决 |
|------|------|
| `write` 卡住不动 | 正常，dd 无进度条，等待即可；SSD U盘约 3 分钟，普通 U 盘 10-15 分钟 |
| 写完后 macOS 弹出「无法读取此磁盘」| 点「忽略」或「推出」，这是因为 ISO 分区表 macOS 不认识 |
| 目标机器看不到 USB 启动项 | 进 BIOS 关闭 Secure Boot，或切换 Boot Mode 为 UEFI |
| `erase` 失败提示 unmount 错误 | 先手动 `diskutil unmountDisk /dev/diskN`，再重试 |
| Linux 里 ExFAT U 盘不识别 | `sudo apt install exfatprogs`（极旧内核才需要） |
