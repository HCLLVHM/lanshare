# 参与 LanShare 开发

感谢愿意改进 LanShare！提交代码或文档前请先阅读本文件。

## 基本原则

- 所有测试与示例数据必须是合成的，**不要提交真实文件、账号、密码、证书或内网地址**。
- 保持“单进程 + 标准库优先”的风格；引入新依赖前请先开 Issue 讨论。
- 用户可见文案需要同时维护中文 / English / Tiếng Việt 三套翻译，并运行单元测试中的 i18n 检查。
- 变更请聚焦单一问题，提交信息说明“改了什么、为什么”。

## 开发环境

- Windows 10/11 x64，Python 3.10+（CI 同时覆盖 3.10 与 3.12）
- 安装依赖：`pip install -r requirements.txt`
- 命令行/服务端测试不依赖桌面窗口，可在无桌面环境运行。

## 本地测试

```bash
python -m compileall -q .
python -m pytest -q test_core.py
python smoke_test.py
```

如果修改了前端、桌面窗口或认证逻辑，请补充对应测试并在 PR 中说明手工验证步骤。CI 会运行上述单元测试与无头 smoke test。

## 提交 Pull Request

1. Fork 仓库并从 `main` 创建分支。
2. 确保现有测试通过，并补充新功能/修复对应的测试。
3. 更新 `CHANGELOG.md`（如面向用户的变化）和 README 截图/说明（如界面变化）。
4. 在 PR 描述中写明改动、验证方式，以及是否存在安全影响。

## 安全问题

请**不要**通过公开 Issue 报告安全漏洞，按 [SECURITY.md](SECURITY.md) 中的私密渠道提交。

## 发布流程

维护者手动打包 Windows 单文件 exe，创建 `vX.Y.Z` tag 与 Release，并上传可执行文件及 SHA256 校验值。普通 CI 不会自动打包或发布资产。
