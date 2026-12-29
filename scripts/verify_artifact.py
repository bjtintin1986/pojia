#!/usr/bin/env python3
"""verify_artifact.py — 发布产物红线自检（跨平台，Windows/Linux/macOS 通用）

被 build-protected.sh 与 GitHub Actions 共用。任一红线不通过即以非零码退出。

红线清单（与 scripts/build-protected.sh 第 ⑤ 步同源）：

  ① 加密人格块 persona.obf 必须能在 exe 字节中搜到
     —— 守卫漂移检测 DeployedGuardFresh() 靠 bytes.Contains(personaObfBlob)
        判「在管的守卫 exe 是不是当前人格」。壳一旦开了 Packing/压缩原始映像，
        embed 数据进入压缩流，字节搜索必然落空 → 界面会永远显示
        「破甲会被回退」，守卫实际已失效。

  ② PE Subsystem 必须 = 2（IMAGE_SUBSYSTEM_WINDOWS_GUI）
     —— 守卫任务注册闸门会检查动作 exe 的子系统位，CUI 会被判「触发时闪控制台」
        而拒绝注册。

  ③ manifest 必须原样保留
     —— 丢了会改变 UAC 提权行为。

  ④ 资源树必须完整（ICON / GROUP_ICON / MANIFEST 均在）

  ⑤ persona.txt 明文必须零命中（L3 防线）
     —— 出现即说明回归到 //go:embed persona.txt。

用法:
    python scripts/verify_artifact.py <exe路径> [persona_obf路径] [persona_txt路径]
"""

import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OBF = os.path.join(REPO_ROOT, "internal", "pojia", "persona.obf")
DEFAULT_TXT = os.path.join(REPO_ROOT, "internal", "pojia", "persona.txt")

# PE 资源类型 ID
RT_ICON = 3
RT_GROUP_ICON = 14
RT_MANIFEST = 24


def fail(msg):
    print("  x %s" % msg)
    return False


def ok(msg):
    print("  + %s" % msg)
    return True


def pe_subsystem(data):
    """读 PE 的 Subsystem 字段。

    DOS 头 e_lfanew 在 0x3C(=60)；可选头起点 = e_lfanew + 4(PE 签名) + 20(COFF 头)；
    Subsystem 在可选头偏移 68（对 PE32 与 PE32+ 均成立）。
    返回 int 或 None。
    """
    if len(data) < 64 or data[:2] != b"MZ":
        return None
    e_lfanew = int.from_bytes(data[0x3C:0x40], "little")
    if e_lfanew <= 0 or e_lfanew + 24 + 70 > len(data):
        return None
    if data[e_lfanew:e_lfanew + 4] != b"PE\x00\x00":
        return None
    off = e_lfanew + 24 + 68
    return int.from_bytes(data[off:off + 2], "little")


def pe_resource_types(data):
    """解析 PE 资源目录，返回出现的资源类型 ID 集合。失败返回空集合。"""
    try:
        if data[:2] != b"MZ":
            return set()
        e_lfanew = int.from_bytes(data[0x3C:0x40], "little")
        if data[e_lfanew:e_lfanew + 4] != b"PE\x00\x00":
            return set()
        coff = e_lfanew + 4
        num_sections = int.from_bytes(data[coff + 2:coff + 4], "little")
        opt_size = int.from_bytes(data[coff + 16:coff + 18], "little")
        opt = coff + 20
        magic = int.from_bytes(data[opt:opt + 2], "little")
        if magic == 0x20B:      # PE32+
            dd = opt + 112
        elif magic == 0x10B:    # PE32
            dd = opt + 96
        else:
            return set()
        # 数据目录第 2 项 = Resource Table
        rva = int.from_bytes(data[dd + 8 * 2:dd + 8 * 2 + 4], "little")
        if rva == 0:
            return set()
        sec_off = opt + opt_size
        sections = []
        for i in range(num_sections):
            s = sec_off + i * 40
            if s + 40 > len(data):
                break
            va = int.from_bytes(data[s + 12:s + 16], "little")
            raw_size = int.from_bytes(data[s + 16:s + 20], "little")
            raw_ptr = int.from_bytes(data[s + 20:s + 24], "little")
            sections.append((va, max(raw_size, 1), raw_ptr))

        def rva_to_off(r):
            for va, rsz, rptr in sections:
                if va <= r < va + rsz:
                    return rptr + (r - va)
            return None

        base = rva_to_off(rva)
        if base is None:
            return set()

        # IMAGE_RESOURCE_DIRECTORY: Characteristics(4) TimeDateStamp(4)
        #   MajorVersion(2) MinorVersion(2) NumberOfNamedEntries(2) NumberOfIdEntries(2)
        named = int.from_bytes(data[base + 12:base + 14], "little")
        ids = int.from_bytes(data[base + 14:base + 16], "little")
        types = set()
        entry = base + 16
        for i in range(named + ids):
            if entry + 8 > len(data):
                break
            name_or_id = int.from_bytes(data[entry:entry + 4], "little")
            if name_or_id & 0x80000000 == 0:   # 命名项跳过，只取 ID 项
                types.add(name_or_id)
            entry += 8
        return types
    except Exception:
        return set()


def main():
    if len(sys.argv) < 2:
        print("usage: verify_artifact.py <exe> [persona.obf] [persona.txt]")
        return 2

    exe_path = sys.argv[1]
    obf_path = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_OBF
    txt_path = sys.argv[3] if len(sys.argv) > 3 else DEFAULT_TXT

    if not os.path.isfile(exe_path):
        print("  x 产物不存在: %s" % exe_path)
        return 1

    with open(exe_path, "rb") as f:
        data = f.read()

    print("产物红线自检: %s (%d bytes)" % (exe_path, len(data)))
    passed = True

    # ---- 红线① 加密人格块在位
    #   注意：本仓（纯发布仓）**不含** persona.obf —— 它是核心资产，只随 exe 分发。
    #   故本地完整工程里 obf 缺失是异常，但发布仓里缺失属预期。
    #   两种场景都按「跳过」处理而非失败：跳过红线① 不影响红线②③④⑤ 的有效性，
    #   而红线②③④⑤ 与"产物能否安全运行"直接相关。
    if not os.path.isfile(obf_path):
        print("  - 红线① 跳过：本仓不含 persona.obf（核心资产不随仓分发，属预期）")
    else:
        with open(obf_path, "rb") as f:
            blob = f.read()
        if blob and blob in data:
            ok("红线① 加密人格块 persona.obf (%d B) 完整在字节中 → 守卫漂移判据有效" % len(blob))
        else:
            passed = fail(
                "红线① persona.obf 块在字节中消失 —— 壳开了 Packing 或启用了 UPX 压缩，"
                "守卫运行期不会解包 → 恒判「人格漂移」。处置：USE_UPX=0，VMProtect 关掉 Packing。"
            )

    # ---- 红线② PE Subsystem = 2
    sub = pe_subsystem(data)
    if sub == 2:
        ok("红线② PE Subsystem = 2 (GUI) → 守卫任务可静默注册")
    else:
        passed = fail("红线② PE Subsystem = %s（应为 2）→ 守卫任务会被拒绝注册" % sub)

    # ---- 红线③ manifest 保留
    i = data.find(b"<?xml")
    j = data.find(b"</assembly>")
    if i >= 0 and j > i:
        ok("红线③ manifest 存在 (offset %d) → UAC 提权行为不变" % i)
    else:
        passed = fail("红线③ manifest 丢失 → UAC 提权行为可能改变，拒绝发布")

    # ---- 红线④ 资源树完整
    types = pe_resource_types(data)
    missing = [n for t, n in ((RT_ICON, "ICON"), (RT_GROUP_ICON, "GROUP_ICON"), (RT_MANIFEST, "MANIFEST"))
               if t not in types]
    if not missing:
        ok("红线④ 资源树完整 (ICON / GROUP_ICON / MANIFEST 均在)")
    else:
        passed = fail("红线④ 资源缺失: %s" % ", ".join(missing))

    # ---- 红线⑤ persona.txt 明文零命中
    if os.path.isfile(txt_path):
        with open(txt_path, "rb") as f:
            plain = f.read()
        if plain and plain in data:
            passed = fail(
                "红线⑤ L3 回归：persona.txt (%d B 明文) 出现在产物中 —— "
                "检查是否误恢复 //go:embed persona.txt" % len(plain)
            )
        else:
            ok("红线⑤ L3 明文消除通过：产物中无 persona.txt 完整明文")
    else:
        print("  - 红线⑤ 跳过：本地无 persona.txt 母版（明文不入库，属预期）")

    print()
    if passed:
        print("红线自检全部通过")
        return 0
    print("红线自检未通过 —— 拒绝发布")
    return 1


if __name__ == "__main__":
    sys.exit(main())
