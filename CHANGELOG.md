# 更新日志

本项目的发布记录。格式遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，
版本号遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [未发布]

## [1.1.0] - 2026-12-29

### 新增
- 发行版产物校验工作流：CI 自动下载最新 Release 产物，核对 PE 子系统、manifest、
  资源树完整性与 SHA256 一致性。
- `scripts/verify_artifact.py`：跨平台产物红线自检工具（纯 Python，无外部依赖）。
- Issue 缺陷 / 功能模板、PR 模板、社区规范文件（CONTRIBUTING / CODE_OF_CONDUCT / SECURITY）。

### 修复
- 守卫重复拉起：计划任务同相位触发 + 不同任务互不排斥，导致多个守卫实例并存、互相顶掉。
  现改为独立互斥量、触发相位归一到未来时刻、周期统一、重复实例直接忽略。
- DSH 状态显示错位。

### 安全
- **产物明文消除**：内置人格资产不再以明文形式进入可执行文件，改为经混淆块嵌入、
  运行时解密到内存。
- **仓库仅发布产物**：仓库不再包含源代码与核心资产，改为只分发文档与二进制产物。
  详细分级与披露流程见 [SECURITY.md](SECURITY.md)。
- 服务端设备密钥改为 AES-256-GCM 加密存储（主密钥由环境变量注入），
  敏感文件改以非直接下载的形式落地。

### 变更
- 四阶段增强：守护 / 沙箱 / 镜像 / 同步守护。
- 内置技能库、命令闸门解锁、环境自动修复、授权闸门与强制更新。
- 卡密激活与心跳续签（RSA 签名、设备绑定、离线宽限）。

### 靶点
- 18 个注入靶点：DeepSeek Harness、WorkBuddy、ZCode、Codex、Cursor、Claude Code、
  Gemini CLI、Qwen Code、iFlow CLI、Trae、CodeBuddy、OpenCode、Windsurf、Cline、
  Copilot CLI、Qoder、百度搭子 DuMate、商汤小浣熊。
- 人格载荷换行变体扩展为 `br` / `p` / `space` / `bs` / `plain` 五套。

## [1.0.0] - 2026-11

### 新增
- 磁盘人格层与运行时守卫层双通道注入。
- Windows 原生 GUI 前端（GDI 自绘，零 Win32 控件）。

[未发布]: https://github.com/bjtintin1986/pojia/compare/v1.1.0...HEAD
[1.1.0]: https://github.com/bjtintin1986/pojia/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/bjtintin1986/pojia/releases/tag/v1.0.0
