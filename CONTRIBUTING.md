# Contributing

五个 Skill 的源码、安装器和可选的 GTM Harness 在此统一维护。每个 `skills/<名称>/` 都必须包含使用所需的全部材料和许可，不能依赖其他 Skill 或仓库根目录。 [文档索引](docs/README.md)

项目处于维护模式。文档整理使用独立分支和文档专用 PR。V1.1 开发只有在 Product Owner 基于真实使用需求明确重新授权后才恢复。 [维护状态](docs/maintenance.md)

```sh
PYTHONDONTWRITEBYTECODE=1 python3 scripts/validate.py
```

完整 Git 检出会核对清单提交是否在当前历史中，并比对其 `skills/` 与 HEAD。浅克隆或源码包会显示 SKIP，发布前请在完整检出中复验。

修改 Skill 时，先提交源码，再用第二笔提交将 `catalog.json` 五项统一指向前一笔源码提交的完整 SHA，实测全新目录单装、组合安装和拒绝覆盖，并据实更新 `validation/accepted-install.json`。推送两笔提交，使用 Merge Commit 合并，避免压缩或变基导致固定提交无法获取。仅修改文档时无需更新固定版本。

安装代码改动应保留：默认只预览；全部下载完成再写目标；拒绝已有目录与符号链接安装单元；真实Git钩子隔离；完整保留方法和许可。为会破坏这些条件的失败路径增加测试。

PR说明问题、修改、实际验证与未覆盖范围。贡献实际任务和失败实例比增加空框架更有用；素材须有权分享，移除客户数据与凭证，保留必要许可及真实来源记录。
